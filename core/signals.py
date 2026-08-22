from django.db.models import F
from django.db.models.functions import TruncMonth
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from .models import Badge, Doacao, Doador, DoadorBadge, MetaCampanha, User


def meses_de_recorrencia(doador):
    return (
        doador.doacoes.filter(status=Doacao.CONFIRMADA, recorrente=True)
        .annotate(mes=TruncMonth("criada_em"))
        .values("mes")
        .distinct()
        .count()
    )


def sincronizar_selos(doador):
    meses = meses_de_recorrencia(doador)
    for badge in Badge.objects.exclude(tipo=Badge.MANUAL):
        if badge.tipo == Badge.POR_VALOR:
            elegivel = doador.total_doado >= badge.criterio_valor
        else:
            elegivel = badge.criterio_meses > 0 and meses >= badge.criterio_meses
        if elegivel:
            DoadorBadge.objects.get_or_create(doador=doador, badge=badge)
    return meses


@receiver(post_save, sender=User)
def ensure_doador(sender, instance, created, **kwargs):
    if not instance.is_admin_ong:
        Doador.objects.get_or_create(user=instance)
        return

    doador = Doador.objects.filter(user=instance, total_doado=0).first()
    if doador and not doador.doacoes.exists() and not doador.badges_obtidas.exists():
        doador.delete()


@receiver(post_save, sender=Doacao)
def on_doacao_saved(sender, instance, created, **kwargs):
    if instance.status != Doacao.CONFIRMADA:
        return

    agora = timezone.now()
    primeira_confirmacao = Doacao.objects.filter(
        pk=instance.pk, confirmada_em__isnull=True
    ).update(confirmada_em=agora)
    if not primeira_confirmacao:
        return
    instance.confirmada_em = agora

    Doador.objects.filter(pk=instance.doador_id).update(
        total_doado=F("total_doado") + instance.valor
    )

    if instance.meta_id:
        MetaCampanha.objects.filter(pk=instance.meta_id).update(
            valor_atual=F("valor_atual") + instance.valor
        )

    doador = Doador.objects.select_related("user").get(pk=instance.doador_id)

    if instance.recorrente and not doador.socio:
        doador.socio = True
        doador.socio_desde = timezone.localdate(instance.confirmada_em)
        doador.save(update_fields=["socio", "socio_desde"])

    sincronizar_selos(doador)
