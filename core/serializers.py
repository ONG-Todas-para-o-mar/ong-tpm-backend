from django.contrib.auth.password_validation import validate_password
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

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
    extrair_codigo_instagram,
    extrair_youtube_id,
)


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    cpf = serializers.CharField(write_only=True, required=False, allow_blank=True)
    phone = serializers.CharField(write_only=True, required=False, allow_blank=True)
    city = serializers.CharField(write_only=True, required=False, allow_blank=True)
    state = serializers.CharField(write_only=True, required=False, allow_blank=True)
    cep = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "password",
            "nickname",
            "is_public_in_ranking",
            "cpf",
            "phone",
            "city",
            "state",
            "cep",
        ]
        extra_kwargs = {
            "email": {"required": True},
            "username": {"required": False, "allow_blank": True},
        }

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Já existe uma conta com este e-mail.")
        return value

    def create(self, validated_data):
        perfil = {
            campo: validated_data.pop(campo, "")
            for campo in ("cpf", "phone", "city", "state", "cep")
        }
        password = validated_data.pop("password")
        if not validated_data.get("username"):
            validated_data["username"] = validated_data["email"]
        user = User(**validated_data)
        user.set_password(password)
        user.save()

        doador, _ = Doador.objects.get_or_create(user=user)
        for campo, valor in perfil.items():
            setattr(doador, campo, valor)
        doador.save()
        return user


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "is_admin_ong",
            "is_public_in_ranking",
            "nickname",
        ]
        read_only_fields = ["is_admin_ong", "username"]


class BadgeSerializer(serializers.ModelSerializer):
    tipo_display = serializers.CharField(source="get_tipo_display", read_only=True)
    total_socios = serializers.IntegerField(read_only=True)

    class Meta:
        model = Badge
        fields = [
            "id",
            "nome",
            "slug",
            "descricao",
            "icone",
            "cor",
            "tipo",
            "tipo_display",
            "criterio_valor",
            "criterio_meses",
            "ordem",
            "total_socios",
        ]
        extra_kwargs = {"slug": {"required": False}}

    def validate(self, attrs):
        tipo = attrs.get("tipo", getattr(self.instance, "tipo", Badge.POR_VALOR))
        if tipo == Badge.POR_RECORRENCIA:
            meses = attrs.get("criterio_meses", getattr(self.instance, "criterio_meses", 0))
            if not meses:
                raise serializers.ValidationError(
                    {"criterio_meses": "Informe quantos meses de contribuição o selo exige."}
                )
        return attrs

    def create(self, validated_data):
        if not validated_data.get("slug"):
            from django.utils.text import slugify

            validated_data["slug"] = slugify(validated_data["nome"])[:80]
        return super().create(validated_data)


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ["id", "nome", "slug"]


class ImpactoLogSerializer(serializers.ModelSerializer):
    meta_titulo = serializers.CharField(source="meta.titulo", read_only=True)

    class Meta:
        model = ImpactoLog
        fields = [
            "id",
            "tipo",
            "descricao",
            "valor_numerico",
            "unidade",
            "midia_url",
            "meta",
            "meta_titulo",
            "criado_em",
        ]
        read_only_fields = ["criado_em"]


class MetaSerializer(serializers.ModelSerializer):
    categoria = CategoriaSerializer(read_only=True)
    categoria_id = serializers.PrimaryKeyRelatedField(
        source="categoria", queryset=Categoria.objects.all(), write_only=True
    )
    progresso_pct = serializers.FloatField(read_only=True)
    total_doacoes = serializers.SerializerMethodField()

    class Meta:
        model = MetaCampanha
        fields = [
            "id",
            "titulo",
            "descricao",
            "categoria",
            "categoria_id",
            "valor_alvo",
            "valor_atual",
            "progresso_pct",
            "prazo",
            "ativa",
            "imagem",
            "regiao",
            "total_doacoes",
            "criada_em",
        ]
        read_only_fields = ["valor_atual", "criada_em"]

    @extend_schema_field(serializers.IntegerField())
    def get_total_doacoes(self, obj):
        return getattr(obj, "doacoes_confirmadas", None) or obj.doacoes.filter(
            status=Doacao.CONFIRMADA
        ).count()


class MetaDetalheSerializer(MetaSerializer):
    impactos = ImpactoLogSerializer(many=True, read_only=True)

    class Meta(MetaSerializer.Meta):
        fields = MetaSerializer.Meta.fields + ["impactos"]


class NoticiaListSerializer(serializers.ModelSerializer):
    categoria_display = serializers.CharField(source="get_categoria_display", read_only=True)
    autor_nome = serializers.SerializerMethodField()

    class Meta:
        model = Noticia
        fields = [
            "id",
            "titulo",
            "slug",
            "resumo",
            "categoria",
            "categoria_display",
            "imagem",
            "meta",
            "autor_nome",
            "destaque",
            "publicada",
            "publicada_em",
            "criada_em",
        ]

    @extend_schema_field(serializers.CharField())
    def get_autor_nome(self, obj):
        if not obj.autor:
            return ""
        return obj.autor.get_full_name() or obj.autor.nickname or obj.autor.username


class NoticiaSerializer(NoticiaListSerializer):
    meta_titulo = serializers.CharField(source="meta.titulo", read_only=True)

    class Meta(NoticiaListSerializer.Meta):
        fields = NoticiaListSerializer.Meta.fields + ["conteudo", "meta_titulo", "atualizada_em"]
        read_only_fields = ["slug", "criada_em", "atualizada_em"]


class DoadorBadgeSerializer(serializers.ModelSerializer):
    badge = BadgeSerializer(read_only=True)

    class Meta:
        model = DoadorBadge
        fields = ["id", "badge", "obtida_em"]


class DoadorSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    badges = serializers.SerializerMethodField()

    class Meta:
        model = Doador
        fields = [
            "id",
            "user",
            "cpf",
            "phone",
            "city",
            "state",
            "cep",
            "total_doado",
            "socio",
            "socio_desde",
            "desde",
            "badges",
        ]
        read_only_fields = ["total_doado", "socio", "socio_desde", "desde"]

    @extend_schema_field(BadgeSerializer(many=True))
    def get_badges(self, obj):
        return BadgeSerializer(
            [db.badge for db in obj.badges_obtidas.select_related("badge").all()],
            many=True,
        ).data


class DoacaoSerializer(serializers.ModelSerializer):
    doador_nome = serializers.SerializerMethodField()
    meta_titulo = serializers.CharField(source="meta.titulo", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Doacao
        fields = [
            "id",
            "doador",
            "doador_nome",
            "meta",
            "meta_titulo",
            "valor",
            "metodo",
            "recorrente",
            "status",
            "status_display",
            "gateway_ref",
            "observacao",
            "criada_em",
            "confirmada_em",
        ]
        read_only_fields = ["doador", "gateway_ref", "criada_em", "confirmada_em"]

    @extend_schema_field(serializers.CharField())
    def get_doador_nome(self, obj):
        return obj.doador.nome_publico

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        if not (request and request.user.is_authenticated and request.user.is_admin_ong):
            fields["status"].read_only = True
            fields["observacao"].read_only = True
        return fields

    def validate_valor(self, value):
        if value <= 0:
            raise serializers.ValidationError("O valor da doação precisa ser maior que zero.")
        return value


class MensagemSerializer(serializers.ModelSerializer):
    assunto_display = serializers.CharField(source="get_assunto_display", read_only=True)

    class Meta:
        model = Mensagem
        fields = [
            "id",
            "nome",
            "organizacao",
            "email",
            "assunto",
            "assunto_display",
            "mensagem",
            "lida",
            "respondida",
            "criada_em",
        ]
        read_only_fields = ["criada_em"]
        extra_kwargs = {
            "lida": {"required": False},
            "respondida": {"required": False},
        }


class RankingEntrySerializer(serializers.Serializer):
    rank = serializers.IntegerField()
    doador_id = serializers.IntegerField()
    name = serializers.CharField()
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    donations_count = serializers.IntegerField()
    since = serializers.DateField()
    socio = serializers.BooleanField()
    badge = serializers.CharField(allow_blank=True)
    badge_slug = serializers.CharField(allow_blank=True)


class PasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    password = serializers.CharField(validators=[validate_password])


class ChangePasswordSerializer(serializers.Serializer):
    senha_atual = serializers.CharField()
    nova_senha = serializers.CharField(validators=[validate_password])


class SerieDiariaSerializer(serializers.Serializer):
    dia = serializers.DateField()
    label = serializers.CharField()
    total = serializers.FloatField()
    count = serializers.IntegerField()


class DashboardPublicoSerializer(serializers.Serializer):
    total_arrecadado = serializers.DecimalField(max_digits=12, decimal_places=2)
    doadores_ativos = serializers.IntegerField()
    doacoes_confirmadas = serializers.IntegerField()
    socios = serializers.IntegerField()
    ticket_medio = serializers.FloatField()
    campanhas_ativas = serializers.IntegerField()
    projetos_total = serializers.IntegerField()
    noticias_publicadas = serializers.IntegerField()
    serie_14d = SerieDiariaSerializer(many=True)


class MetodoResumoSerializer(serializers.Serializer):
    metodo = serializers.CharField()
    total = serializers.FloatField()
    count = serializers.IntegerField()


class MetaResumoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    titulo = serializers.CharField()
    valor_atual = serializers.DecimalField(max_digits=12, decimal_places=2)
    valor_alvo = serializers.DecimalField(max_digits=12, decimal_places=2)
    progresso_pct = serializers.FloatField()
    prazo = serializers.DateField(allow_null=True)


class AdminStatsSerializer(serializers.Serializer):
    total_arrecadado = serializers.DecimalField(max_digits=12, decimal_places=2)
    doacoes_confirmadas = serializers.IntegerField()
    doacoes_pendentes = serializers.IntegerField()
    doadores_ativos = serializers.IntegerField()
    socios = serializers.IntegerField()
    ticket_medio = serializers.FloatField()
    recorrencia_pct = serializers.FloatField()
    mensagens_nao_lidas = serializers.IntegerField()
    campanhas_ativas = serializers.IntegerField()
    campanhas_arquivadas = serializers.IntegerField()
    noticias_rascunho = serializers.IntegerField()
    por_metodo = MetodoResumoSerializer(many=True)
    serie = SerieDiariaSerializer(many=True)
    metas_ativas = MetaResumoSerializer(many=True)
    recentes = DoacaoSerializer(many=True)


class SocioResumoSerializer(serializers.Serializer):
    doador_id = serializers.IntegerField()
    nome = serializers.CharField()
    desde = serializers.DateField()
    socio = serializers.BooleanField()


class SeloComSociosSerializer(BadgeSerializer):
    socios = SocioResumoSerializer(many=True, read_only=True)

    class Meta(BadgeSerializer.Meta):
        fields = BadgeSerializer.Meta.fields + ["socios"]


class SociosSerializer(serializers.Serializer):
    total_socios = serializers.IntegerField()
    total_com_selo = serializers.IntegerField()
    selos = SeloComSociosSerializer(many=True)


class VideoSerializer(serializers.ModelSerializer):
    # Aceita a URL inteira colada do YouTube; validate_youtube_id reduz ao id de
    # 11 caracteres antes de salvar. Sem isso, o max_length do modelo barraria a URL.
    youtube_id = serializers.CharField(max_length=300)
    url = serializers.CharField(read_only=True)
    embed_url = serializers.CharField(read_only=True)
    thumbnail = serializers.CharField(read_only=True)

    class Meta:
        model = Video
        fields = [
            "id",
            "titulo",
            "youtube_id",
            "veiculo",
            "descricao",
            "publicado_em",
            "ordem",
            "publicado",
            "url",
            "embed_url",
            "thumbnail",
        ]

    def validate_youtube_id(self, value):
        codigo = extrair_youtube_id(value)
        if not codigo:
            raise serializers.ValidationError(
                "Cole o link do vídeo do YouTube ou o id de 11 caracteres."
            )
        return codigo


class PostInstagramSerializer(serializers.ModelSerializer):
    codigo = serializers.CharField(read_only=True)
    embed_url = serializers.CharField(read_only=True)

    class Meta:
        model = PostInstagram
        fields = [
            "id",
            "url",
            "codigo",
            "embed_url",
            "legenda",
            "publicado_em",
            "ordem",
            "publicado",
        ]

    def validate_url(self, value):
        if not extrair_codigo_instagram(value):
            raise serializers.ValidationError(
                "Use o link de um post, reel ou IGTV (instagram.com/p/...)."
            )
        return value


class HealthCheckSerializer(serializers.Serializer):
    status = serializers.CharField()
    banco = serializers.CharField()
