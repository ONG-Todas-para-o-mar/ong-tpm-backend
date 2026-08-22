import os

from django.core.management.base import BaseCommand, CommandError

from core.models import User


class Command(BaseCommand):
    help = (
        "Cria ou atualiza o administrador da ONG a partir de ADMIN_EMAIL e ADMIN_PASSWORD. "
        "Serve para hospedagens onde nao da para abrir um shell interativo."
    )

    def add_arguments(self, parser):
        parser.add_argument("--email", default=os.environ.get("ADMIN_EMAIL", ""))
        parser.add_argument("--senha", default=os.environ.get("ADMIN_PASSWORD", ""))
        parser.add_argument(
            "--sem-sobrescrever",
            action="store_true",
            help="Nao troca a senha se o usuario ja existir.",
        )

    def handle(self, *args, **options):
        email = (options["email"] or "").strip()
        senha = options["senha"] or ""

        if not email or not senha:
            raise CommandError(
                "Informe ADMIN_EMAIL e ADMIN_PASSWORD (ou --email e --senha)."
            )
        if len(senha) < 10:
            raise CommandError("Use uma senha com pelo menos 10 caracteres.")

        user, criado = User.objects.get_or_create(
            username=email, defaults={"email": email}
        )

        if criado or not options["sem_sobrescrever"]:
            user.set_password(senha)

        user.email = email
        user.is_admin_ong = True
        user.is_staff = True
        user.is_superuser = True
        user.save()

        self.stdout.write(
            self.style.SUCCESS(
                f"Administrador {'criado' if criado else 'atualizado'}: {email}"
            )
        )
