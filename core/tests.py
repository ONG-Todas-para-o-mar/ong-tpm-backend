from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import (
    Badge,
    Categoria,
    Doacao,
    Doador,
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


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def categoria(db):
    return Categoria.objects.create(nome="Surf", slug="surf")


@pytest.fixture
def meta(db, categoria):
    return MetaCampanha.objects.create(
        titulo="Pequenas Surfistas",
        categoria=categoria,
        valor_alvo=Decimal("10000"),
    )


@pytest.fixture
def doador_user(db):
    return User.objects.create_user(username="marina", email="m@x.com", password="senha12345")


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(
        username="admin", email="admin@tpm.local", password="senha12345", is_admin_ong=True
    )


def confirmar(doacao):
    doacao.status = Doacao.CONFIRMADA
    doacao.save()
    doacao.refresh_from_db()
    return doacao


@pytest.mark.django_db
def test_register_creates_doador(api):
    r = api.post(
        "/api/auth/register/",
        {"username": "novo", "email": "n@x.com", "password": "AbcDef1234"},
        format="json",
    )
    assert r.status_code == 201
    assert Doador.objects.filter(user__username="novo").exists()


@pytest.mark.django_db
def test_register_guarda_dados_do_doador(api):
    r = api.post(
        "/api/auth/register/",
        {
            "email": "perfil@x.com",
            "password": "AbcDef1234",
            "first_name": "Maria",
            "cpf": "000.000.000-00",
            "phone": "(81) 90000-0000",
            "city": "Ipojuca",
            "state": "PE",
            "cep": "55590-000",
        },
        format="json",
    )
    assert r.status_code == 201
    doador = Doador.objects.get(user__email="perfil@x.com")
    assert doador.city == "Ipojuca"
    assert doador.state == "PE"
    assert doador.user.username == "perfil@x.com"


@pytest.mark.django_db
def test_register_rejeita_email_duplicado(api, doador_user):
    r = api.post(
        "/api/auth/register/",
        {"email": doador_user.email, "password": "AbcDef1234"},
        format="json",
    )
    assert r.status_code == 400
    assert "email" in r.data


@pytest.mark.django_db
def test_login_returns_jwt(api, doador_user):
    r = api.post(
        "/api/auth/login/",
        {"username": "marina", "password": "senha12345"},
        format="json",
    )
    assert r.status_code == 200
    assert "access" in r.data and "refresh" in r.data


@pytest.mark.django_db
def test_me_requires_auth(api, doador_user):
    assert api.get("/api/me/").status_code == 401
    api.force_authenticate(doador_user)
    assert api.get("/api/me/").status_code == 200


@pytest.mark.django_db
def test_metas_list_public(api, meta):
    r = api.get("/api/metas/")
    assert r.status_code == 200
    assert r.data["count"] == 1


@pytest.mark.django_db
def test_metas_create_requires_admin(api, doador_user, admin_user, categoria):
    payload = {"titulo": "Nova", "categoria_id": categoria.id, "valor_alvo": 100}
    api.force_authenticate(doador_user)
    assert api.post("/api/metas/", payload, format="json").status_code == 403
    api.force_authenticate(admin_user)
    assert api.post("/api/metas/", payload, format="json").status_code == 201


@pytest.mark.django_db
def test_meta_edicao_completa_pelo_admin(api, admin_user, meta, categoria):
    api.force_authenticate(admin_user)
    r = api.patch(
        f"/api/metas/{meta.id}/",
        {"titulo": "Novo título", "valor_alvo": "20000", "regiao": "Maracaípe · PE"},
        format="json",
    )
    assert r.status_code == 200
    meta.refresh_from_db()
    assert meta.titulo == "Novo título"
    assert meta.valor_alvo == Decimal("20000")
    assert meta.regiao == "Maracaípe · PE"


@pytest.mark.django_db
def test_meta_detalhe_traz_impactos(api, meta):
    ImpactoLog.objects.create(
        tipo="Aulas realizadas", descricao="Turmas de sábado", valor_numerico=12, meta=meta
    )
    r = api.get(f"/api/metas/{meta.id}/")
    assert r.status_code == 200
    assert len(r.data["impactos"]) == 1
    assert r.data["impactos"][0]["tipo"] == "Aulas realizadas"


@pytest.mark.django_db
def test_doacao_flow_updates_totals(api, doador_user, meta):
    api.force_authenticate(doador_user)
    r = api.post(
        "/api/doacoes/",
        {"valor": "100.00", "metodo": "pix", "meta": meta.id},
        format="json",
    )
    assert r.status_code == 201

    confirmar(Doacao.objects.get(pk=r.data["id"]))

    doador = Doador.objects.get(user=doador_user)
    assert doador.total_doado == Decimal("100.00")
    meta.refresh_from_db()
    assert meta.valor_atual == Decimal("100.00")


@pytest.mark.django_db
def test_doacao_confirmada_nao_soma_duas_vezes(api, doador_user, meta):
    doador = Doador.objects.get(user=doador_user)
    doacao = Doacao.objects.create(doador=doador, meta=meta, valor=Decimal("100.00"))
    confirmar(doacao)
    doacao.observacao = "conferido no extrato"
    doacao.save()

    doador.refresh_from_db()
    meta.refresh_from_db()
    assert doador.total_doado == Decimal("100.00")
    assert meta.valor_atual == Decimal("100.00")


@pytest.mark.django_db
def test_doador_nao_altera_status_da_propria_doacao(api, doador_user):
    doador = Doador.objects.get(user=doador_user)
    doacao = Doacao.objects.create(doador=doador, valor=Decimal("50.00"))
    api.force_authenticate(doador_user)
    r = api.patch(f"/api/doacoes/{doacao.id}/", {"status": "confirmada"}, format="json")
    assert r.status_code == 403
    doacao.refresh_from_db()
    assert doacao.status == Doacao.PENDENTE


@pytest.mark.django_db
def test_admin_confirma_doacao_pela_action(api, admin_user, doador_user, meta):
    doador = Doador.objects.get(user=doador_user)
    doacao = Doacao.objects.create(doador=doador, meta=meta, valor=Decimal("250.00"))
    api.force_authenticate(admin_user)
    r = api.post(f"/api/doacoes/{doacao.id}/confirmar/")
    assert r.status_code == 200
    assert r.data["status"] == Doacao.CONFIRMADA
    doador.refresh_from_db()
    assert doador.total_doado == Decimal("250.00")


@pytest.mark.django_db
def test_exportar_csv_exige_admin(api, admin_user, doador_user):
    api.force_authenticate(doador_user)
    assert api.get("/api/doacoes/exportar/").status_code == 403

    doador = Doador.objects.get(user=doador_user)
    confirmar(Doacao.objects.create(doador=doador, valor=Decimal("80.00"), metodo="pix"))
    api.force_authenticate(admin_user)
    r = api.get("/api/doacoes/exportar/")
    assert r.status_code == 200
    assert r["Content-Type"].startswith("text/csv")
    corpo = r.content.decode("utf-8")
    assert "80,00" in corpo


@pytest.mark.django_db
def test_badge_unlocks_on_confirmed_donation(api, doador_user):
    Badge.objects.create(nome="Maré", slug="mare", criterio_valor=Decimal("1"))
    doador = Doador.objects.get(user=doador_user)
    confirmar(Doacao.objects.create(doador=doador, valor=Decimal("50.00"), metodo="pix"))
    assert doador.badges_obtidas.filter(badge__slug="mare").exists()


@pytest.mark.django_db
def test_selo_de_socio_por_recorrencia(api, doador_user):
    Badge.objects.create(
        nome="Sócio Maracaípe",
        slug="socio-maracaipe",
        tipo=Badge.POR_RECORRENCIA,
        criterio_meses=3,
    )
    doador = Doador.objects.get(user=doador_user)
    agora = timezone.now()
    for meses_atras in (3, 2, 1):
        doacao = Doacao.objects.create(doador=doador, valor=Decimal("30.00"), recorrente=True)
        Doacao.objects.filter(pk=doacao.pk).update(criada_em=agora - timedelta(days=31 * meses_atras))
        doacao.refresh_from_db()
        confirmar(doacao)

    doador.refresh_from_db()
    assert doador.socio is True
    assert doador.socio_desde is not None
    assert doador.badges_obtidas.filter(badge__slug="socio-maracaipe").exists()


@pytest.mark.django_db
def test_selo_manual_nao_e_atribuido_automaticamente(api, doador_user):
    Badge.objects.create(nome="Parceira", slug="parceira", tipo=Badge.MANUAL)
    doador = Doador.objects.get(user=doador_user)
    confirmar(Doacao.objects.create(doador=doador, valor=Decimal("99999.00")))
    assert not doador.badges_obtidas.filter(badge__slug="parceira").exists()


@pytest.mark.django_db
def test_admin_atribui_selo_manual(api, admin_user, doador_user):
    badge = Badge.objects.create(nome="Parceira", slug="parceira", tipo=Badge.MANUAL)
    doador = Doador.objects.get(user=doador_user)
    api.force_authenticate(admin_user)
    r = api.post(f"/api/badges/{badge.id}/atribuir/", {"doador": doador.id}, format="json")
    assert r.status_code == 200
    assert doador.badges_obtidas.filter(badge=badge).exists()


@pytest.mark.django_db
def test_badges_escrita_exige_admin(api, doador_user, admin_user):
    payload = {"nome": "Novo selo", "tipo": Badge.POR_VALOR, "criterio_valor": 100}
    api.force_authenticate(doador_user)
    assert api.post("/api/badges/", payload, format="json").status_code == 403
    api.force_authenticate(admin_user)
    r = api.post("/api/badges/", payload, format="json")
    assert r.status_code == 201
    assert r.data["slug"] == "novo-selo"


@pytest.mark.django_db
def test_socios_endpoint_publico(api, doador_user):
    Badge.objects.create(nome="Maré", slug="mare", criterio_valor=Decimal("1"))
    doador = Doador.objects.get(user=doador_user)
    confirmar(Doacao.objects.create(doador=doador, valor=Decimal("10.00"), recorrente=True))

    r = api.get("/api/socios/")
    assert r.status_code == 200
    assert r.data["total_socios"] == 1
    nomes = [s["nome"] for selo in r.data["selos"] for s in selo["socios"]]
    assert "marina" in nomes


@pytest.mark.django_db
def test_noticia_rascunho_invisivel_para_publico(api, admin_user):
    Noticia.objects.create(titulo="Rascunho interno", publicada=False)
    r = api.get("/api/noticias/")
    assert r.status_code == 200
    assert r.data["count"] == 0

    api.force_authenticate(admin_user)
    assert api.get("/api/noticias/").data["count"] == 1


@pytest.mark.django_db
def test_noticia_publicar_define_data_e_slug(api, admin_user):
    api.force_authenticate(admin_user)
    r = api.post(
        "/api/noticias/",
        {"titulo": "Mutirão na Baía de Maracaípe", "resumo": "r", "publicada": True},
        format="json",
    )
    assert r.status_code == 201
    assert r.data["slug"] == "mutirao-na-baia-de-maracaipe"
    assert r.data["publicada_em"] is not None
    assert r.data["autor_nome"] == "admin"


@pytest.mark.django_db
def test_noticia_detalhe_por_slug(api):
    Noticia.objects.create(
        titulo="Relatório do quadrimestre",
        publicada=True,
        publicada_em=timezone.now(),
        conteudo="corpo da matéria",
    )
    r = api.get("/api/noticias/relatorio-do-quadrimestre/")
    assert r.status_code == 200
    assert r.data["conteudo"] == "corpo da matéria"


@pytest.mark.django_db
def test_noticia_escrita_exige_admin(api, doador_user):
    api.force_authenticate(doador_user)
    r = api.post("/api/noticias/", {"titulo": "Tentativa"}, format="json")
    assert r.status_code == 403


@pytest.mark.django_db
def test_contato_cria_mensagem_publicamente(api, admin_user):
    r = api.post(
        "/api/mensagens/",
        {
            "nome": "Ana",
            "email": "ana@x.com",
            "assunto": Mensagem.PARCERIA,
            "mensagem": "Gostaria de propor uma parceria institucional.",
        },
        format="json",
    )
    assert r.status_code == 201
    assert Mensagem.objects.count() == 1

    assert api.get("/api/mensagens/").status_code == 401
    api.force_authenticate(admin_user)
    assert api.get("/api/mensagens/").data["count"] == 1


@pytest.mark.django_db
def test_mensagem_marcada_como_lida(api, admin_user):
    msg = Mensagem.objects.create(nome="Ana", email="a@x.com", mensagem="oi")
    api.force_authenticate(admin_user)
    r = api.patch(f"/api/mensagens/{msg.id}/", {"lida": True}, format="json")
    assert r.status_code == 200
    msg.refresh_from_db()
    assert msg.lida is True


@pytest.mark.django_db
def test_ranking_excludes_zero_donors(api, doador_user):
    r = api.get("/api/ranking/")
    assert r.status_code == 200
    assert r.data == []


@pytest.mark.django_db
def test_ranking_respeita_privacidade(api, doador_user):
    doador = Doador.objects.get(user=doador_user)
    confirmar(Doacao.objects.create(doador=doador, valor=Decimal("120.00")))
    assert len(api.get("/api/ranking/").data) == 1

    doador_user.is_public_in_ranking = False
    doador_user.save()
    assert api.get("/api/ranking/").data == []


@pytest.mark.django_db
def test_ranking_filtra_socios(api, doador_user):
    doador = Doador.objects.get(user=doador_user)
    confirmar(Doacao.objects.create(doador=doador, valor=Decimal("120.00")))
    assert api.get("/api/ranking/?socios=true").data == []

    confirmar(Doacao.objects.create(doador=doador, valor=Decimal("30.00"), recorrente=True))
    assert len(api.get("/api/ranking/?socios=true").data) == 1


@pytest.mark.django_db
def test_dashboard_publico_returns_zeros_initially(api):
    r = api.get("/api/dashboard/publico/")
    assert r.status_code == 200
    assert r.data["total_arrecadado"] == 0
    assert len(r.data["serie_14d"]) == 14


@pytest.mark.django_db
def test_dashboard_admin_exige_admin(api, doador_user, admin_user, meta):
    api.force_authenticate(doador_user)
    assert api.get("/api/dashboard/admin/").status_code == 403

    doador = Doador.objects.get(user=doador_user)
    confirmar(Doacao.objects.create(doador=doador, meta=meta, valor=Decimal("300.00"), metodo="pix"))
    api.force_authenticate(admin_user)
    r = api.get("/api/dashboard/admin/")
    assert r.status_code == 200
    assert r.data["total_arrecadado"] == Decimal("300.00")
    assert r.data["por_metodo"][0]["metodo"] == "pix"
    assert r.data["metas_ativas"][0]["titulo"] == meta.titulo
    assert len(r.data["recentes"]) == 1


@pytest.mark.django_db
def test_painel_do_doador(api, doador_user, meta):
    Badge.objects.create(nome="Maré", slug="mare", criterio_valor=Decimal("1"))
    Badge.objects.create(nome="Coral", slug="coral", criterio_valor=Decimal("5000"))
    doador = Doador.objects.get(user=doador_user)
    confirmar(Doacao.objects.create(doador=doador, meta=meta, valor=Decimal("100.00")))

    api.force_authenticate(doador_user)
    r = api.get("/api/doadores/me/")
    assert r.status_code == 200
    assert r.data["total_doado"] == "100.00"
    assert r.data["resumo"]["doacoes_confirmadas"] == 1
    assert r.data["resumo"]["posicao_ranking"] == 1
    assert r.data["resumo"]["proximo_selo"]["slug"] == "coral"
    assert len(r.data["doacoes"]) == 1


@pytest.mark.django_db
def test_doador_atualiza_privacidade(api, doador_user):
    api.force_authenticate(doador_user)
    r = api.patch("/api/me/", {"is_public_in_ranking": False}, format="json")
    assert r.status_code == 200
    doador_user.refresh_from_db()
    assert doador_user.is_public_in_ranking is False


@pytest.mark.django_db
def test_troca_de_senha(api, doador_user):
    api.force_authenticate(doador_user)
    r = api.post(
        "/api/auth/senha/",
        {"senha_atual": "errada", "nova_senha": "OutraSenha123"},
        format="json",
    )
    assert r.status_code == 400

    r = api.post(
        "/api/auth/senha/",
        {"senha_atual": "senha12345", "nova_senha": "OutraSenha123"},
        format="json",
    )
    assert r.status_code == 200
    doador_user.refresh_from_db()
    assert doador_user.check_password("OutraSenha123")


@pytest.mark.django_db
def test_recuperacao_de_senha(api, doador_user):
    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode

    r = api.post("/api/auth/senha/recuperar/", {"email": "naoexiste@x.com"}, format="json")
    assert r.status_code == 200

    r = api.post("/api/auth/senha/recuperar/", {"email": doador_user.email}, format="json")
    assert r.status_code == 200

    uid = urlsafe_base64_encode(force_bytes(doador_user.pk))
    token = default_token_generator.make_token(doador_user)

    r = api.post(
        "/api/auth/senha/redefinir/",
        {"uid": uid, "token": "token-invalido", "password": "SenhaNova123"},
        format="json",
    )
    assert r.status_code == 400

    r = api.post(
        "/api/auth/senha/redefinir/",
        {"uid": uid, "token": token, "password": "SenhaNova123"},
        format="json",
    )
    assert r.status_code == 200
    doador_user.refresh_from_db()
    assert doador_user.check_password("SenhaNova123")


@pytest.mark.django_db
def test_impacto_escrita_exige_admin(api, doador_user, admin_user, meta):
    payload = {"tipo": "Aulas", "descricao": "12 aulas", "valor_numerico": 12, "meta": meta.id}
    api.force_authenticate(doador_user)
    assert api.post("/api/impacto/", payload, format="json").status_code == 403
    api.force_authenticate(admin_user)
    assert api.post("/api/impacto/", payload, format="json").status_code == 201

@pytest.mark.django_db
def test_lista_de_doadores_exige_admin(api, doador_user, admin_user):
    api.force_authenticate(doador_user)
    assert api.get("/api/doadores/").status_code == 403

    api.force_authenticate(admin_user)
    r = api.get("/api/doadores/")
    assert r.status_code == 200
    assert any(d["user"]["username"] == "marina" for d in r.data["results"])


@pytest.mark.django_db
def test_busca_de_doadores_por_email(api, admin_user, doador_user):
    api.force_authenticate(admin_user)
    assert api.get("/api/doadores/?search=m@x.com").data["count"] == 1
    assert api.get("/api/doadores/?search=inexistente").data["count"] == 0


@pytest.mark.django_db
def test_ranking_usa_selo_de_maior_ordem(api, doador_user):
    Badge.objects.create(nome="Maré", slug="mare", criterio_valor=Decimal("1"), ordem=1)
    Badge.objects.create(
        nome="Sócio Maracaípe",
        slug="socio-maracaipe",
        tipo=Badge.POR_RECORRENCIA,
        criterio_meses=1,
        ordem=4,
    )
    doador = Doador.objects.get(user=doador_user)
    confirmar(Doacao.objects.create(doador=doador, valor=Decimal("30.00"), recorrente=True))

    r = api.get("/api/ranking/")
    assert r.data[0]["badge"] == "Sócio Maracaípe"

@pytest.mark.django_db
def test_admin_nao_fica_com_perfil_de_doador_vazio():
    user = User.objects.create_user(username="gestao@tpm.local", password="senha12345")
    assert Doador.objects.filter(user=user).exists()

    user.is_admin_ong = True
    user.save()
    assert not Doador.objects.filter(user=user).exists()


@pytest.mark.django_db
def test_admin_que_doou_mantem_o_perfil_de_doador(doador_user):
    doador = Doador.objects.get(user=doador_user)
    confirmar(Doacao.objects.create(doador=doador, valor=Decimal("40.00")))

    doador_user.is_admin_ong = True
    doador_user.save()

    doador.refresh_from_db()
    assert doador.total_doado == Decimal("40.00")


@pytest.mark.django_db
def test_perfil_de_doador_e_recriado_se_sumir(doador_user):
    Doador.objects.filter(user=doador_user).delete()
    doador_user.save()
    assert Doador.objects.filter(user=doador_user).exists()

@pytest.mark.django_db
def test_health_check_publico(api):
    r = api.get("/api/health/")
    assert r.status_code == 200
    assert r.data == {"status": "ok", "banco": "ok"}


@pytest.mark.django_db
def test_criar_admin_pelo_comando():
    from django.core.management import call_command

    call_command("criar_admin", email="gestao@tpmar.org", senha="SenhaLonga123")
    user = User.objects.get(username="gestao@tpmar.org")
    assert user.is_admin_ong and user.is_staff and user.is_superuser
    assert user.check_password("SenhaLonga123")
    assert not Doador.objects.filter(user=user).exists()


@pytest.mark.django_db
def test_criar_admin_recusa_senha_curta():
    from django.core.management import call_command
    from django.core.management.base import CommandError

    with pytest.raises(CommandError):
        call_command("criar_admin", email="gestao@tpmar.org", senha="curta")


@pytest.mark.django_db
def test_criar_admin_preserva_senha_com_flag():
    from django.core.management import call_command

    call_command("criar_admin", email="gestao@tpmar.org", senha="SenhaLonga123")
    call_command(
        "criar_admin",
        email="gestao@tpmar.org",
        senha="OutraSenha4567",
        sem_sobrescrever=True,
    )
    assert User.objects.get(username="gestao@tpmar.org").check_password("SenhaLonga123")


@pytest.mark.parametrize(
    "entrada,esperado",
    [
        ("https://www.youtube.com/watch?v=bGmBlcmGnMo", "bGmBlcmGnMo"),
        ("https://youtu.be/_L8NeGwfjUw", "_L8NeGwfjUw"),
        ("https://www.youtube.com/embed/-VJQsgFPLAI?rel=0", "-VJQsgFPLAI"),
        ("https://www.youtube.com/shorts/wWdWPHi6MIU", "wWdWPHi6MIU"),
        ("IcK9PPoDD_s", "IcK9PPoDD_s"),
        ("qualquer coisa", ""),
    ],
)
def test_extrai_id_do_youtube(entrada, esperado):
    assert extrair_youtube_id(entrada) == esperado


@pytest.mark.parametrize(
    "entrada,esperado",
    [
        ("https://www.instagram.com/p/Dbajq6KEbFn/", "Dbajq6KEbFn"),
        ("https://www.instagram.com/reel/DbYXA6BRAd1", "DbYXA6BRAd1"),
        ("https://instagram.com/tpmtodasparaomar", ""),
    ],
)
def test_extrai_codigo_do_instagram(entrada, esperado):
    assert extrair_codigo_instagram(entrada) == esperado


@pytest.mark.django_db
def test_video_aceita_url_completa_e_guarda_so_o_id(api, admin_user):
    api.force_authenticate(admin_user)
    r = api.post(
        "/api/videos/",
        {
            "titulo": "Maré Feminina",
            "youtube_id": "https://www.youtube.com/watch?v=bGmBlcmGnMo",
            "veiculo": "Canal OFF",
        },
        format="json",
    )
    assert r.status_code == 201
    assert r.data["youtube_id"] == "bGmBlcmGnMo"
    assert r.data["embed_url"] == "https://www.youtube-nocookie.com/embed/bGmBlcmGnMo"
    assert r.data["thumbnail"].endswith("bGmBlcmGnMo/hqdefault.jpg")


@pytest.mark.django_db
def test_video_recusa_link_invalido(api, admin_user):
    api.force_authenticate(admin_user)
    r = api.post(
        "/api/videos/", {"titulo": "X", "youtube_id": "nao-e-link"}, format="json"
    )
    assert r.status_code == 400
    assert "youtube_id" in r.data


@pytest.mark.django_db
def test_video_despublicado_some_do_publico(api, admin_user):
    Video.objects.create(titulo="Rascunho", youtube_id="bGmBlcmGnMo", publicado=False)
    assert api.get("/api/videos/").data == []

    api.force_authenticate(admin_user)
    assert len(api.get("/api/videos/").data) == 1


@pytest.mark.django_db
def test_video_escrita_exige_admin(api, doador_user):
    api.force_authenticate(doador_user)
    r = api.post(
        "/api/videos/", {"titulo": "X", "youtube_id": "bGmBlcmGnMo"}, format="json"
    )
    assert r.status_code == 403


@pytest.mark.django_db
def test_post_instagram_expoe_codigo_e_embed(api, admin_user):
    api.force_authenticate(admin_user)
    r = api.post(
        "/api/instagram/",
        {"url": "https://www.instagram.com/p/Dbajq6KEbFn/", "legenda": "Turma de sábado"},
        format="json",
    )
    assert r.status_code == 201
    assert r.data["codigo"] == "Dbajq6KEbFn"
    assert r.data["embed_url"] == "https://www.instagram.com/p/Dbajq6KEbFn/embed"


@pytest.mark.django_db
def test_post_instagram_recusa_link_de_perfil(api, admin_user):
    api.force_authenticate(admin_user)
    r = api.post(
        "/api/instagram/",
        {"url": "https://www.instagram.com/tpmtodasparaomar"},
        format="json",
    )
    assert r.status_code == 400
    assert "url" in r.data


@pytest.mark.django_db
def test_post_instagram_despublicado_some_do_publico(api, admin_user):
    PostInstagram.objects.create(
        url="https://www.instagram.com/p/Dbajq6KEbFn/", publicado=False
    )
    assert api.get("/api/instagram/").data == []

    api.force_authenticate(admin_user)
    assert len(api.get("/api/instagram/").data) == 1


def test_django_admin_nao_ocupa_a_rota_do_painel_react():
    """O painel da ONG e o Django admin nao podem disputar /admin/.

    Servindo os dois no mesmo dominio, um proxy em /admin/ mandaria
    /admin/campanhas para o Django e derrubaria o painel inteiro.
    """
    from django.conf import settings
    from django.urls import Resolver404, resolve

    assert settings.DJANGO_ADMIN_URL == "dj-admin/"
    assert resolve("/dj-admin/").app_names == ["admin"]

    for rota in ("/admin/", "/admin/campanhas", "/admin/noticias"):
        with pytest.raises(Resolver404):
            resolve(rota)
