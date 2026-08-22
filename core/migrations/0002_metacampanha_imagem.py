from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="metacampanha",
            name="imagem",
            field=models.ImageField(blank=True, null=True, upload_to="campanhas/"),
        ),
    ]
