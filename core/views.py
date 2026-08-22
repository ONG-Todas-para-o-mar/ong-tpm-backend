import csv
from datetime import timedelta

from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.conf import settings
from django.db import connection
from django.db.models import Count, Q, Sum
from django.db.utils import OperationalError
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import generics, mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .models import (
    Badge,
    Categoria,
    Doacao,
    Doador,
    DoadorBadge,
    ImpactoLog,
    Mensagem,
    MetaCampanha,
    Noticia,
    PostInstagram,
    User,
    Video,
)
from .permissions import IsAdminOng, IsAdminOngOrReadOnly, IsOwnerOrAdmin
from .serializers import (
    AdminStatsSerializer,
    BadgeSerializer,
    CategoriaSerializer,
    ChangePasswordSerializer,
    DashboardPublicoSerializer,
    DoacaoSerializer,
    DoadorSerializer,
    HealthCheckSerializer,
    ImpactoLogSerializer,
    MensagemSerializer,
    MetaDetalheSerializer,
    MetaSerializer,
    NoticiaListSerializer,
    NoticiaSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetSerializer,
    PostInstagramSerializer,
    RankingEntrySerializer,
    RegisterSerializer,
    SociosSerializer,
    UserSerializer,
    VideoSerializer,
)


def _is_admin(request):
    return bool(request.user and request.user.is_authenticated and request.user.is_admin_ong)


class HealthCheckView(generics.GenericAPIView):
    """Usada por monitores de uptime e pelo health check da hospedagem."""

    permission_classes = [AllowAny]
    serializer_class = HealthCheckSerializer

    def get(self, request):
        try:
            connection.ensure_connection()
            banco = "ok"
        except OperationalError:
            banco = "indisponivel"

        payload = {"status": "ok" if banco == "ok" else "degradado", "banco": banco}
        return Response(payload, status=200 if banco == "ok" else 503)


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class ChangePasswordView(generics.GenericAPIView):
    serializer_class = ChangePasswordSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["senha_atual"]):
            return Response({"senha_atual": ["Senha atual incorreta."]}, status=400)
        request.user.set_password(serializer.validated_data["nova_senha"])
        request.user.save(update_fields=["password"])
        return Response({"detail": "Senha alterada."})


class PasswordResetView(generics.GenericAPIView):
    serializer_class = PasswordResetSerializer
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        user = User.objects.filter(email__iexact=email).first()
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            link = f"{settings.FRONTEND_URL}/redefinir-senha?uid={uid}&token={token}"
            send_mail(
                "Redefinição de senha · TPM",
                f"Recebemos um pedido para redefinir sua senha.\n\nAbra o link abaixo:\n{link}\n\n"
                "Se não foi você, ignore este e-mail.",
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=True,
            )
        return Response(
            {"detail": "Se o e-mail estiver cadastrado, enviamos um link de redefinição."}
        )


class PasswordResetConfirmView(generics.GenericAPIView):
    serializer_class = PasswordResetConfirmSerializer
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            uid = force_str(urlsafe_base64_decode(data["uid"]))
            user = User.objects.get(pk=uid)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            return Response({"detail": "Link inválido."}, status=400)

        if not default_token_generator.check_token(user, data["token"]):
            return Response({"detail": "Link inválido ou expirado."}, status=400)

        user.set_password(data["password"])
        user.save(update_fields=["password"])
        return Response({"detail": "Senha redefinida."})


class DoadorMeView(generics.RetrieveUpdateAPIView):
    serializer_class = DoadorSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        doador, _ = Doador.objects.get_or_create(user=self.request.user)
        return doador

    def retrieve(self, request, *args, **kwargs):
        doador = self.get_object()
        data = self.get_serializer(doador).data
        confirmadas = doador.doacoes.filter(status=Doacao.CONFIRMADA)
        posicao = None
        if doador.total_doado > 0 and request.user.is_public_in_ranking:
            posicao = (
                Doador.objects.filter(
                    user__is_public_in_ranking=True, total_doado__gt=doador.total_doado
                ).count()
                + 1
            )
        data["resumo"] = {
            "doacoes_confirmadas": confirmadas.count(),
            "doacoes_pendentes": doador.doacoes.filter(status=Doacao.PENDENTE).count(),
            "posicao_ranking": posicao,
            "proximo_selo": self._proximo_selo(doador),
        }
        data["doacoes"] = DoacaoSerializer(
            doador.doacoes.select_related("meta")[:50], many=True, context={"request": request}
        ).data
        return Response(data)

    def _proximo_selo(self, doador):
        obtidos = doador.badges_obtidas.values_list("badge_id", flat=True)
        proximo = (
            Badge.objects.filter(tipo=Badge.POR_VALOR, criterio_valor__gt=doador.total_doado)
            .exclude(id__in=obtidos)
            .order_by("criterio_valor")
            .first()
        )
        if not proximo:
            return None
        return {
            "nome": proximo.nome,
            "slug": proximo.slug,
            "criterio_valor": proximo.criterio_valor,
            "falta": proximo.criterio_valor - doador.total_doado,
        }


class CategoriaViewSet(viewsets.ModelViewSet):
    queryset = Categoria.objects.all()
    serializer_class = CategoriaSerializer
    permission_classes = [IsAdminOngOrReadOnly]
    pagination_class = None


class MetaViewSet(viewsets.ModelViewSet):
    serializer_class = MetaSerializer
    permission_classes = [IsAdminOngOrReadOnly]
    filterset_fields = ["ativa", "categoria"]
    search_fields = ["titulo", "descricao"]
    ordering_fields = ["criada_em", "valor_alvo", "valor_atual", "prazo"]

    def get_queryset(self):
        return (
            MetaCampanha.objects.select_related("categoria")
            .prefetch_related("impactos")
            .annotate(
                doacoes_confirmadas=Count(
                    "doacoes", filter=Q(doacoes__status=Doacao.CONFIRMADA), distinct=True
                )
            )
            .order_by("-criada_em")
        )

    def get_serializer_class(self):
        if self.action == "retrieve":
            return MetaDetalheSerializer
        return MetaSerializer

    @action(detail=True, methods=["get"], permission_classes=[AllowAny])
    def progresso(self, request, pk=None):
        meta = self.get_object()
        return Response(
            {
                "meta": meta.id,
                "valor_atual": meta.valor_atual,
                "valor_alvo": meta.valor_alvo,
                "progresso_pct": meta.progresso_pct,
            }
        )


class NoticiaViewSet(viewsets.ModelViewSet):
    serializer_class = NoticiaSerializer
    permission_classes = [IsAdminOngOrReadOnly]
    lookup_field = "slug"
    filterset_fields = ["categoria", "publicada", "destaque", "meta"]
    search_fields = ["titulo", "resumo", "conteudo"]
    ordering_fields = ["publicada_em", "criada_em", "titulo"]

    def get_queryset(self):
        qs = Noticia.objects.select_related("autor", "meta")
        if not _is_admin(self.request):
            qs = qs.filter(publicada=True, publicada_em__lte=timezone.now())
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return NoticiaListSerializer
        return NoticiaSerializer

    def perform_create(self, serializer):
        publicada = serializer.validated_data.get("publicada", False)
        serializer.save(
            autor=self.request.user,
            publicada_em=timezone.now() if publicada else None,
        )

    def perform_update(self, serializer):
        instancia = serializer.instance
        publicada = serializer.validated_data.get("publicada", instancia.publicada)
        if publicada and instancia.publicada_em is None:
            serializer.save(publicada_em=timezone.now())
        elif not publicada:
            serializer.save(publicada_em=None)
        else:
            serializer.save()


class VideoViewSet(viewsets.ModelViewSet):
    serializer_class = VideoSerializer
    permission_classes = [IsAdminOngOrReadOnly]
    pagination_class = None
    filterset_fields = ["publicado", "veiculo"]
    search_fields = ["titulo", "veiculo", "descricao"]

    def get_queryset(self):
        qs = Video.objects.all()
        if not _is_admin(self.request):
            qs = qs.filter(publicado=True)
        return qs


class PostInstagramViewSet(viewsets.ModelViewSet):
    serializer_class = PostInstagramSerializer
    permission_classes = [IsAdminOngOrReadOnly]
    pagination_class = None
    filterset_fields = ["publicado"]

    def get_queryset(self):
        qs = PostInstagram.objects.all()
        if not _is_admin(self.request):
            qs = qs.filter(publicado=True)
        return qs


class DoacaoViewSet(viewsets.ModelViewSet):
    serializer_class = DoacaoSerializer
    permission_classes = [IsAuthenticated, IsOwnerOrAdmin]
    filterset_fields = ["status", "metodo", "recorrente", "meta"]
    ordering_fields = ["criada_em", "valor"]
    search_fields = ["doador__user__username", "doador__user__email", "doador__user__first_name"]

    def get_queryset(self):
        qs = Doacao.objects.select_related("doador__user", "meta")
        if getattr(self, "swagger_fake_view", False) or not self.request.user.is_authenticated:
            return qs.none()
        if _is_admin(self.request):
            return qs
        return qs.filter(doador__user=self.request.user)

    def perform_create(self, serializer):
        doador, _ = Doador.objects.get_or_create(user=self.request.user)
        serializer.save(doador=doador)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminOng])
    def confirmar(self, request, pk=None):
        doacao = self.get_object()
        if doacao.status == Doacao.CONFIRMADA:
            return Response(self.get_serializer(doacao).data)
        doacao.status = Doacao.CONFIRMADA
        doacao.save()
        doacao.refresh_from_db()
        return Response(self.get_serializer(doacao).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminOng])
    def falhar(self, request, pk=None):
        doacao = self.get_object()
        if doacao.status == Doacao.CONFIRMADA:
            return Response(
                {"detail": "Doação já confirmada não pode ser marcada como falha."}, status=400
            )
        doacao.status = Doacao.FALHA
        doacao.observacao = request.data.get("observacao", doacao.observacao)
        doacao.save()
        return Response(self.get_serializer(doacao).data)

    @action(detail=False, methods=["get"], permission_classes=[IsAdminOng], url_path="exportar")
    def exportar(self, request):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        stamp = timezone.localtime().strftime("%Y%m%d-%H%M")
        response["Content-Disposition"] = f'attachment; filename="doacoes-{stamp}.csv"'
        response.write("﻿")

        writer = csv.writer(response, delimiter=";")
        writer.writerow(
            [
                "id",
                "doador",
                "email",
                "campanha",
                "valor",
                "metodo",
                "recorrente",
                "status",
                "criada_em",
                "confirmada_em",
            ]
        )
        for d in self.filter_queryset(self.get_queryset()):
            writer.writerow(
                [
                    d.id,
                    d.doador.nome_publico,
                    d.doador.user.email,
                    d.meta.titulo if d.meta else "",
                    f"{d.valor:.2f}".replace(".", ","),
                    d.metodo,
                    "sim" if d.recorrente else "nao",
                    d.get_status_display(),
                    timezone.localtime(d.criada_em).strftime("%d/%m/%Y %H:%M"),
                    timezone.localtime(d.confirmada_em).strftime("%d/%m/%Y %H:%M")
                    if d.confirmada_em
                    else "",
                ]
            )
        return response


class BadgeViewSet(viewsets.ModelViewSet):
    serializer_class = BadgeSerializer
    permission_classes = [IsAdminOngOrReadOnly]
    pagination_class = None

    def get_queryset(self):
        return Badge.objects.annotate(total_socios=Count("doadores", distinct=True))

    @action(detail=True, methods=["post"], permission_classes=[IsAdminOng], url_path="atribuir")
    def atribuir(self, request, pk=None):
        badge = self.get_object()
        doador_id = request.data.get("doador")
        doador = Doador.objects.filter(pk=doador_id).first()
        if not doador:
            return Response({"doador": ["Doador não encontrado."]}, status=400)
        DoadorBadge.objects.get_or_create(doador=doador, badge=badge)
        return Response({"detail": f"Selo {badge.nome} atribuído a {doador.nome_publico}."})

    @action(detail=True, methods=["post"], permission_classes=[IsAdminOng], url_path="remover")
    def remover(self, request, pk=None):
        badge = self.get_object()
        DoadorBadge.objects.filter(badge=badge, doador_id=request.data.get("doador")).delete()
        return Response({"detail": "Selo removido."})


class DoadorViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DoadorSerializer
    permission_classes = [IsAdminOng]
    filterset_fields = ["socio", "state"]
    search_fields = [
        "user__username",
        "user__email",
        "user__first_name",
        "user__last_name",
        "user__nickname",
    ]
    ordering_fields = ["total_doado", "desde"]

    def get_queryset(self):
        return (
            Doador.objects.select_related("user")
            .prefetch_related("badges_obtidas__badge")
            .order_by("-total_doado")
        )


class SociosView(generics.GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = SociosSerializer

    def get(self, request):
        selos = []
        for badge in Badge.objects.annotate(total_socios=Count("doadores", distinct=True)):
            portadores = (
                DoadorBadge.objects.filter(
                    badge=badge, doador__user__is_public_in_ranking=True
                )
                .select_related("doador__user")
                .order_by("-doador__total_doado")[:24]
            )
            selos.append(
                {
                    **BadgeSerializer(badge).data,
                    "socios": [
                        {
                            "doador_id": db.doador_id,
                            "nome": db.doador.nome_publico,
                            "desde": db.obtida_em.date(),
                            "socio": db.doador.socio,
                        }
                        for db in portadores
                    ],
                }
            )
        return Response(
            {
                "total_socios": Doador.objects.filter(socio=True).count(),
                "total_com_selo": DoadorBadge.objects.values("doador").distinct().count(),
                "selos": selos,
            }
        )


class ImpactoLogViewSet(viewsets.ModelViewSet):
    queryset = ImpactoLog.objects.select_related("meta").all()
    serializer_class = ImpactoLogSerializer
    permission_classes = [IsAdminOngOrReadOnly]
    filterset_fields = ["tipo", "meta"]
    ordering_fields = ["criado_em", "valor_numerico"]


class MensagemViewSet(
    viewsets.GenericViewSet,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
):
    queryset = Mensagem.objects.all()
    serializer_class = MensagemSerializer
    filterset_fields = ["assunto", "lida", "respondida"]
    search_fields = ["nome", "email", "mensagem"]

    def get_permissions(self):
        if self.action == "create":
            return [AllowAny()]
        return [IsAdminOng()]

    def perform_create(self, serializer):
        serializer.save(lida=False, respondida=False)


class RankingView(generics.ListAPIView):
    serializer_class = RankingEntrySerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        qs = Doador.objects.filter(
            user__is_public_in_ranking=True, total_doado__gt=0
        ).select_related("user")
        if self.request.query_params.get("socios") == "true":
            qs = qs.filter(socio=True)
        return qs.order_by("-total_doado")[:100]

    def list(self, request, *args, **kwargs):
        rows = []
        for idx, d in enumerate(self.get_queryset(), start=1):
            top_badge = (
                d.badges_obtidas.select_related("badge")
                .order_by("-badge__ordem", "-badge__criterio_valor", "-badge__criterio_meses")
                .first()
            )
            rows.append(
                {
                    "rank": idx,
                    "doador_id": d.id,
                    "name": d.nome_publico,
                    "total": d.total_doado,
                    "donations_count": d.doacoes.filter(status=Doacao.CONFIRMADA).count(),
                    "since": d.desde,
                    "socio": d.socio,
                    "badge": top_badge.badge.nome if top_badge else "",
                    "badge_slug": top_badge.badge.slug if top_badge else "",
                }
            )
        return Response(self.get_serializer(rows, many=True).data)


def _serie_diaria(queryset, dias):
    inicio = timezone.now() - timedelta(days=dias)
    agrupado = (
        queryset.filter(criada_em__gte=inicio)
        .annotate(dia=TruncDate("criada_em"))
        .values("dia")
        .annotate(total=Sum("valor"), count=Count("id"))
        .order_by("dia")
    )
    por_dia = {linha["dia"]: linha for linha in agrupado}
    hoje = timezone.localdate()
    serie = []
    for i in range(dias - 1, -1, -1):
        dia = hoje - timedelta(days=i)
        linha = por_dia.get(dia)
        serie.append(
            {
                "dia": dia.isoformat(),
                "label": dia.strftime("%d/%m"),
                "total": float(linha["total"]) if linha else 0.0,
                "count": linha["count"] if linha else 0,
            }
        )
    return serie


class DashboardPublicoView(generics.GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = DashboardPublicoSerializer

    def get(self, request):
        confirmadas = Doacao.objects.filter(status=Doacao.CONFIRMADA)
        total = confirmadas.aggregate(s=Sum("valor"))["s"] or 0
        doadores = Doador.objects.filter(total_doado__gt=0).count()
        quantidade = confirmadas.count()

        return Response(
            {
                "total_arrecadado": total,
                "doadores_ativos": doadores,
                "doacoes_confirmadas": quantidade,
                "socios": Doador.objects.filter(socio=True).count(),
                "ticket_medio": float(total / quantidade) if quantidade else 0,
                "campanhas_ativas": MetaCampanha.objects.filter(ativa=True).count(),
                "projetos_total": MetaCampanha.objects.count(),
                "noticias_publicadas": Noticia.objects.filter(publicada=True).count(),
                "serie_14d": _serie_diaria(confirmadas, 14),
            }
        )


class AdminStatsView(generics.GenericAPIView):
    permission_classes = [IsAdminOng]
    serializer_class = AdminStatsSerializer

    def get(self, request):
        dias = int(request.query_params.get("dias", 14))
        dias = max(7, min(dias, 365))

        confirmadas = Doacao.objects.filter(status=Doacao.CONFIRMADA)
        total = confirmadas.aggregate(s=Sum("valor"))["s"] or 0
        quantidade = confirmadas.count()
        doadores = Doador.objects.filter(total_doado__gt=0).count()
        recorrentes = confirmadas.filter(recorrente=True).count()

        por_metodo = [
            {
                "metodo": linha["metodo"] or "não informado",
                "total": float(linha["total"] or 0),
                "count": linha["count"],
            }
            for linha in confirmadas.values("metodo")
            .annotate(total=Sum("valor"), count=Count("id"))
            .order_by("-total")
        ]

        metas = (
            MetaCampanha.objects.filter(ativa=True)
            .select_related("categoria")
            .order_by("-valor_atual")[:6]
        )

        return Response(
            {
                "total_arrecadado": total,
                "doacoes_confirmadas": quantidade,
                "doacoes_pendentes": Doacao.objects.filter(status=Doacao.PENDENTE).count(),
                "doadores_ativos": doadores,
                "socios": Doador.objects.filter(socio=True).count(),
                "ticket_medio": float(total / quantidade) if quantidade else 0,
                "recorrencia_pct": round(recorrentes / quantidade * 100, 1) if quantidade else 0,
                "mensagens_nao_lidas": Mensagem.objects.filter(lida=False).count(),
                "campanhas_ativas": MetaCampanha.objects.filter(ativa=True).count(),
                "campanhas_arquivadas": MetaCampanha.objects.filter(ativa=False).count(),
                "noticias_rascunho": Noticia.objects.filter(publicada=False).count(),
                "por_metodo": por_metodo,
                "serie": _serie_diaria(confirmadas, dias),
                "metas_ativas": [
                    {
                        "id": m.id,
                        "titulo": m.titulo,
                        "valor_atual": m.valor_atual,
                        "valor_alvo": m.valor_alvo,
                        "progresso_pct": m.progresso_pct,
                        "prazo": m.prazo,
                    }
                    for m in metas
                ],
                "recentes": DoacaoSerializer(
                    Doacao.objects.select_related("doador__user", "meta")[:8],
                    many=True,
                    context={"request": request},
                ).data,
            }
        )
