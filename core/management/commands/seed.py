from django.core.management.base import BaseCommand
from django.utils import timezone
from django.utils.text import slugify

from core.models import Badge, Categoria, MetaCampanha, Noticia, PostInstagram, Video

CATEGORIAS = [
    "Educação",
    "Surf",
    "Saúde",
    "Empreendedorismo",
    "Cultura",
    "Ambiental",
]

SELOS = [
    {
        "nome": "Maré",
        "descricao": "Primeira doação confirmada. O começo de toda maré.",
        "icone": "wave",
        "cor": "#7fb8d6",
        "tipo": Badge.POR_VALOR,
        "criterio_valor": 1,
        "ordem": 1,
    },
    {
        "nome": "Coral",
        "descricao": "R$ 5.000 doados acumulados.",
        "icone": "shell",
        "cor": "#e0876a",
        "tipo": Badge.POR_VALOR,
        "criterio_valor": 5000,
        "ordem": 2,
    },
    {
        "nome": "Albatroz",
        "descricao": "R$ 15.000 doados acumulados.",
        "icone": "wing",
        "cor": "#c9a227",
        "tipo": Badge.POR_VALOR,
        "criterio_valor": 15000,
        "ordem": 3,
    },
    {
        "nome": "Sócio Maracaípe",
        "descricao": "Três meses seguidos de contribuição recorrente.",
        "icone": "medal",
        "cor": "#4f9d69",
        "tipo": Badge.POR_RECORRENCIA,
        "criterio_meses": 3,
        "ordem": 4,
    },
    {
        "nome": "Sócio Fundador",
        "descricao": "Doze meses de contribuição recorrente ininterrupta.",
        "icone": "trophy",
        "cor": "#b3453c",
        "tipo": Badge.POR_RECORRENCIA,
        "criterio_meses": 12,
        "ordem": 5,
    },
    {
        "nome": "Parceira Institucional",
        "descricao": "Selo atribuído manualmente a empresas e instituições parceiras.",
        "icone": "users",
        "cor": "#5b6b8c",
        "tipo": Badge.MANUAL,
        "ordem": 6,
    },
]

PROJETOS = [
    (
        "Surf na Baía",
        "Aulas gratuitas de surf para crianças e adolescentes da comunidade.",
        "Surf",
        "Maracaípe · PE",
    ),
    (
        "Mulheres do Mar",
        "Empreendedorismo e geração de renda para mulheres negras.",
        "Empreendedorismo",
        "Porto de Galinhas · PE",
    ),
    (
        "Onda Antirracista",
        "Formação cultural e socioeducativa antirracista.",
        "Cultura",
        "Maracaípe · PE",
    ),
    (
        "Mães da Maré",
        "Apoio integral a mães chefes de família.",
        "Saúde",
        "Ipojuca · PE",
    ),
    (
        "Pequenas Surfistas",
        "Núcleo dedicado a meninas iniciantes no surf.",
        "Surf",
        "Maracaípe · PE",
    ),
    (
        "Bem-Viver Costeiro",
        "Saúde, bem-estar e educação ambiental para a comunidade.",
        "Saúde",
        "Litoral Sul · PE",
    ),
]

NOTICIAS = [
    {
        "titulo": "Relatório financeiro do primeiro quadrimestre",
        "categoria": Noticia.TRANSPARENCIA,
        "destaque": True,
        "resumo": "Detalhamento da aplicação dos recursos captados, com auditoria independente.",
        "conteudo": (
            "A TPM publica a cada quadrimestre o detalhamento completo dos recursos captados e "
            "da destinação de cada real.\n\n"
            "O relatório traz a abertura por projeto, os custos operacionais da organização e o "
            "parecer da auditoria independente. Doadoras e doadores cadastrados acompanham a "
            "mesma informação em tempo real pelo painel pessoal.\n\n"
            "A publicação segue o compromisso de transparência ativa assumido no estatuto: nenhum "
            "recurso é aplicado sem registro público de destino."
        ),
    },
    {
        "titulo": "Surf na Baía retoma as turmas de sábado",
        "categoria": Noticia.PROJETO,
        "resumo": "Programa de Maracaípe atende crianças e adolescentes em aulas gratuitas semanais.",
        "conteudo": (
            "As turmas de sábado do Surf na Baía voltaram a funcionar na Baía de Maracaípe.\n\n"
            "O programa oferece prancha, lycra, acompanhamento pedagógico e lanche para crianças e "
            "adolescentes da comunidade. A prioridade de vaga é de filhas e filhos de mulheres "
            "atendidas pelos demais projetos da organização.\n\n"
            "Quem quiser apoiar diretamente a manutenção dos equipamentos pode direcionar a doação "
            "para a campanha do projeto."
        ),
    },
    {
        "titulo": "Turma de empreendedorismo certifica mulheres em Porto de Galinhas",
        "categoria": Noticia.FORMACAO,
        "resumo": "Formação capacita marisqueiras e artesãs em gestão financeira e marketing digital.",
        "conteudo": (
            "A formação do Mulheres do Mar concluiu mais um ciclo em Porto de Galinhas.\n\n"
            "O currículo cobre precificação, controle de caixa, formalização como MEI e divulgação "
            "em redes sociais. Cada participante sai com um plano de negócio próprio e acesso ao "
            "grupo de acompanhamento da organização.\n\n"
            "A certificação é gratuita e as vagas são divulgadas nos canais oficiais da TPM."
        ),
    },
    {
        "titulo": "Nova parceria amplia rede de cuidados no Litoral Sul",
        "categoria": Noticia.PARCERIA,
        "resumo": "Aliança garante atendimento psicossocial e jurídico para mulheres da Baía de Maracaípe.",
        "conteudo": (
            "A TPM firmou parceria para ampliar a rede de cuidados oferecida às mulheres atendidas "
            "pelos projetos.\n\n"
            "O acordo garante atendimento psicossocial e orientação jurídica gratuitos, com "
            "encaminhamento feito pela própria equipe da organização.\n\n"
            "A ação integra o eixo de bem-viver e responde a uma demanda levantada nas rodas de "
            "escuta realizadas ao longo do último ano."
        ),
    },
]


# Vídeos e posts que já estavam no site atual da ONG (tpmtodasparaomar.com).
VIDEOS = [
    {
        "youtube_id": "bGmBlcmGnMo",
        "titulo": "A coragem é um substantivo feminino e elas podem provar! | Maré Feminina",
        "veiculo": "Canal OFF",
        "ordem": 1,
    },
    {
        "youtube_id": "_L8NeGwfjUw",
        "titulo": "Ativista, resiliente e empoderada: Nuala Costa | Janaínas: Deusas do Mar",
        "veiculo": "Canal OFF",
        "ordem": 2,
    },
    {
        "youtube_id": "-VJQsgFPLAI",
        "titulo": "O surfe e a comunidade LGBTQIA+ | Entrevista com Nuala Costa",
        "veiculo": "Canal OFF",
        "ordem": 3,
    },
    {
        "youtube_id": "wWdWPHi6MIU",
        "titulo": "Recife: Sororidade no surfe feminino | Maré das Marias",
        "veiculo": "Canal OFF",
        "ordem": 4,
    },
    {
        "youtube_id": "_-OJixeW06g",
        "titulo": "Paraíso natural nos arredores de Pernambuco! | Verão de Boa",
        "veiculo": "Canal OFF",
        "ordem": 5,
    },
    {
        "youtube_id": "IcK9PPoDD_s",
        "titulo": "Todas Para o Mar — projeto de inclusão pelo surfe em Maracaípe",
        "veiculo": "Marco Zero Conteúdo",
        "ordem": 6,
    },
]

POSTS_INSTAGRAM = [
    "Dbajq6KEbFn",
    "DbYXA6BRAd1",
    "DbBeZd3o_ca",
    "DbAmWOJoG3_",
    "DaRNmOGgAzK",
    "DaLqkb1owG_",
    "DaG6fupgC0K",
    "DaG2OKLR-cB",
]


class Command(BaseCommand):
    help = "Seed inicial: categorias, selos de sócio, projetos base e notícias."

    def add_arguments(self, parser):
        parser.add_argument(
            "--sem-noticias",
            action="store_true",
            help="Não criar as notícias de exemplo.",
        )

    def handle(self, *args, **options):
        for nome in CATEGORIAS:
            Categoria.objects.get_or_create(nome=nome, defaults={"slug": slugify(nome)})

        for selo in SELOS:
            Badge.objects.update_or_create(
                nome=selo["nome"],
                defaults={
                    "slug": slugify(selo["nome"]),
                    "descricao": selo.get("descricao", ""),
                    "icone": selo.get("icone", ""),
                    "cor": selo.get("cor", ""),
                    "tipo": selo.get("tipo", Badge.POR_VALOR),
                    "criterio_valor": selo.get("criterio_valor", 0),
                    "criterio_meses": selo.get("criterio_meses", 0),
                    "ordem": selo.get("ordem", 0),
                },
            )

        for titulo, descricao, cat_nome, regiao in PROJETOS:
            cat = Categoria.objects.get(nome=cat_nome)
            meta, criada = MetaCampanha.objects.get_or_create(
                titulo=titulo,
                defaults={
                    "descricao": descricao,
                    "categoria": cat,
                    "valor_alvo": 0,
                    "ativa": True,
                    "regiao": regiao,
                },
            )
            if not criada and not meta.regiao:
                meta.regiao = regiao
                meta.save(update_fields=["regiao"])

        for video in VIDEOS:
            Video.objects.update_or_create(
                youtube_id=video["youtube_id"],
                defaults={
                    "titulo": video["titulo"],
                    "veiculo": video["veiculo"],
                    "ordem": video["ordem"],
                    "publicado": True,
                },
            )

        for posicao, codigo in enumerate(POSTS_INSTAGRAM, start=1):
            PostInstagram.objects.get_or_create(
                url=f"https://www.instagram.com/p/{codigo}/",
                defaults={"ordem": posicao, "publicado": True},
            )

        if not options["sem_noticias"]:
            agora = timezone.now()
            for noticia in NOTICIAS:
                Noticia.objects.get_or_create(
                    slug=slugify(noticia["titulo"])[:180],
                    defaults={
                        **noticia,
                        "publicada": True,
                        "publicada_em": agora,
                    },
                )

        self.stdout.write(self.style.SUCCESS("Seed concluído."))
