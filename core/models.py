from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.text import slugify


class User(AbstractUser):
    is_admin_ong = models.BooleanField(default=False)
    is_public_in_ranking = models.BooleanField(default=True)
    nickname = models.CharField(max_length=80, blank=True)

    def __str__(self):
        return self.username or self.email


class Doador(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="doador")
    cpf = models.CharField(max_length=14, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    city = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=2, blank=True)
    cep = models.CharField(max_length=10, blank=True)
    total_doado = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    socio = models.BooleanField(default=False)
    socio_desde = models.DateField(null=True, blank=True)
    desde = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ["-total_doado"]

    def __str__(self):
        return f"Doador<{self.user_id}>"

    @property
    def nome_publico(self):
        return self.user.get_full_name() or self.user.nickname or self.user.username


class Categoria(models.Model):
    nome = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class MetaCampanha(models.Model):
    titulo = models.CharField(max_length=160)
    descricao = models.TextField(blank=True)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name="metas")
    valor_alvo = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    valor_atual = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    prazo = models.DateField(null=True, blank=True)
    ativa = models.BooleanField(default=True)
    imagem = models.ImageField(upload_to="campanhas/", blank=True, null=True)
    regiao = models.CharField(max_length=80, blank=True)
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criada_em"]
        verbose_name = "Meta"
        verbose_name_plural = "Metas"

    def __str__(self):
        return self.titulo

    @property
    def progresso_pct(self):
        if self.valor_alvo and self.valor_alvo > 0:
            return round(float(self.valor_atual / self.valor_alvo) * 100, 2)
        return 0


class Noticia(models.Model):
    TRANSPARENCIA = "transparencia"
    PROJETO = "projeto"
    FORMACAO = "formacao"
    PARCERIA = "parceria"
    EVENTO = "evento"
    CATEGORIA_CHOICES = [
        (TRANSPARENCIA, "Transparência"),
        (PROJETO, "Projeto"),
        (FORMACAO, "Formação"),
        (PARCERIA, "Parceria"),
        (EVENTO, "Evento"),
    ]

    titulo = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    resumo = models.TextField(blank=True)
    conteudo = models.TextField(blank=True)
    categoria = models.CharField(max_length=20, choices=CATEGORIA_CHOICES, default=PROJETO)
    imagem = models.ImageField(upload_to="noticias/", blank=True, null=True)
    meta = models.ForeignKey(
        MetaCampanha, on_delete=models.SET_NULL, null=True, blank=True, related_name="noticias"
    )
    autor = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="noticias"
    )
    destaque = models.BooleanField(default=False)
    publicada = models.BooleanField(default=False)
    publicada_em = models.DateTimeField(null=True, blank=True)
    criada_em = models.DateTimeField(auto_now_add=True)
    atualizada_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-publicada_em", "-criada_em"]
        verbose_name = "Notícia"
        verbose_name_plural = "Notícias"

    def __str__(self):
        return self.titulo

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.titulo)[:180] or "noticia"
            slug = base
            n = 2
            while Noticia.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)


class Doacao(models.Model):
    PENDENTE = "pendente"
    CONFIRMADA = "confirmada"
    FALHA = "falha"
    STATUS_CHOICES = [
        (PENDENTE, "Pendente"),
        (CONFIRMADA, "Confirmada"),
        (FALHA, "Falha"),
    ]

    doador = models.ForeignKey(Doador, on_delete=models.PROTECT, related_name="doacoes")
    meta = models.ForeignKey(
        MetaCampanha, on_delete=models.SET_NULL, null=True, blank=True, related_name="doacoes"
    )
    valor = models.DecimalField(max_digits=10, decimal_places=2)
    metodo = models.CharField(max_length=20, blank=True)
    recorrente = models.BooleanField(default=False)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=PENDENTE)
    gateway_ref = models.CharField(max_length=120, blank=True)
    observacao = models.TextField(blank=True)
    criada_em = models.DateTimeField(auto_now_add=True)
    confirmada_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-criada_em"]
        indexes = [models.Index(fields=["status", "criada_em"])]

    def __str__(self):
        return f"Doacao<{self.id}:{self.status}>"


class Badge(models.Model):
    POR_VALOR = "valor"
    POR_RECORRENCIA = "recorrencia"
    MANUAL = "manual"
    TIPO_CHOICES = [
        (POR_VALOR, "Por valor acumulado"),
        (POR_RECORRENCIA, "Por meses de contribuição"),
        (MANUAL, "Atribuição manual"),
    ]

    nome = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    descricao = models.TextField(blank=True)
    icone = models.CharField(max_length=40, blank=True)
    cor = models.CharField(max_length=20, blank=True)
    tipo = models.CharField(max_length=14, choices=TIPO_CHOICES, default=POR_VALOR)
    criterio_valor = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    criterio_meses = models.PositiveIntegerField(default=0)
    ordem = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["ordem", "criterio_valor", "criterio_meses"]
        verbose_name = "Selo de sócio"
        verbose_name_plural = "Selos de sócio"

    def __str__(self):
        return self.nome


class DoadorBadge(models.Model):
    doador = models.ForeignKey(Doador, on_delete=models.CASCADE, related_name="badges_obtidas")
    badge = models.ForeignKey(Badge, on_delete=models.CASCADE, related_name="doadores")
    obtida_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("doador", "badge")]
        ordering = ["-obtida_em"]


class ImpactoLog(models.Model):
    tipo = models.CharField(max_length=60)
    descricao = models.TextField()
    valor_numerico = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    unidade = models.CharField(max_length=30, blank=True)
    midia_url = models.URLField(blank=True)
    meta = models.ForeignKey(
        MetaCampanha, on_delete=models.SET_NULL, null=True, blank=True, related_name="impactos"
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado_em"]
        verbose_name = "Registro de impacto"
        verbose_name_plural = "Registros de impacto"

    def __str__(self):
        return self.tipo


class Mensagem(models.Model):
    VOLUNTARIADO = "voluntariado"
    PARCERIA = "parceria"
    IMPRENSA = "imprensa"
    DOACOES = "doacoes"
    OUTRO = "outro"
    ASSUNTO_CHOICES = [
        (VOLUNTARIADO, "Quero ser voluntário(a)"),
        (PARCERIA, "Parceria institucional"),
        (IMPRENSA, "Imprensa"),
        (DOACOES, "Dúvidas sobre doações"),
        (OUTRO, "Outro"),
    ]

    nome = models.CharField(max_length=120)
    organizacao = models.CharField(max_length=120, blank=True)
    email = models.EmailField()
    assunto = models.CharField(max_length=20, choices=ASSUNTO_CHOICES, default=OUTRO)
    mensagem = models.TextField()
    lida = models.BooleanField(default=False)
    respondida = models.BooleanField(default=False)
    criada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criada_em"]
        verbose_name = "Mensagem de contato"
        verbose_name_plural = "Mensagens de contato"

    def __str__(self):
        return self.nome
