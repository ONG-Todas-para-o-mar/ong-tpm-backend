from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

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


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "is_admin_ong", "is_public_in_ranking", "is_staff")
    fieldsets = UserAdmin.fieldsets + (
        ("TPM", {"fields": ("is_admin_ong", "is_public_in_ranking", "nickname")}),
    )


@admin.register(Doador)
class DoadorAdmin(admin.ModelAdmin):
    list_display = ("user", "total_doado", "socio", "socio_desde", "city", "state", "desde")
    list_filter = ("socio", "state")
    search_fields = ("user__username", "user__email")


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nome", "slug")
    prepopulated_fields = {"slug": ("nome",)}


@admin.register(MetaCampanha)
class MetaAdmin(admin.ModelAdmin):
    list_display = ("titulo", "categoria", "valor_atual", "valor_alvo", "ativa", "prazo")
    list_filter = ("ativa", "categoria")
    search_fields = ("titulo",)


@admin.register(Noticia)
class NoticiaAdmin(admin.ModelAdmin):
    list_display = ("titulo", "categoria", "publicada", "destaque", "publicada_em", "autor")
    list_filter = ("publicada", "destaque", "categoria")
    search_fields = ("titulo", "resumo", "conteudo")
    prepopulated_fields = {"slug": ("titulo",)}


@admin.register(Doacao)
class DoacaoAdmin(admin.ModelAdmin):
    list_display = ("id", "doador", "valor", "metodo", "recorrente", "status", "criada_em")
    list_filter = ("status", "metodo", "recorrente")
    search_fields = ("doador__user__username",)


@admin.register(Badge)
class BadgeAdmin(admin.ModelAdmin):
    list_display = ("nome", "slug", "tipo", "criterio_valor", "criterio_meses", "ordem")
    list_filter = ("tipo",)
    prepopulated_fields = {"slug": ("nome",)}


@admin.register(DoadorBadge)
class DoadorBadgeAdmin(admin.ModelAdmin):
    list_display = ("doador", "badge", "obtida_em")
    list_filter = ("badge",)


@admin.register(ImpactoLog)
class ImpactoLogAdmin(admin.ModelAdmin):
    list_display = ("tipo", "meta", "valor_numerico", "unidade", "criado_em")
    list_filter = ("tipo",)


@admin.register(Mensagem)
class MensagemAdmin(admin.ModelAdmin):
    list_display = ("nome", "email", "assunto", "lida", "respondida", "criada_em")
    list_filter = ("assunto", "lida", "respondida")
    search_fields = ("nome", "email", "mensagem")


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    list_display = ("titulo", "veiculo", "youtube_id", "publicado", "ordem", "publicado_em")
    list_filter = ("publicado", "veiculo")
    search_fields = ("titulo", "veiculo")


@admin.register(PostInstagram)
class PostInstagramAdmin(admin.ModelAdmin):
    list_display = ("codigo", "publicado", "ordem", "publicado_em")
    list_filter = ("publicado",)
    search_fields = ("url", "legenda")
