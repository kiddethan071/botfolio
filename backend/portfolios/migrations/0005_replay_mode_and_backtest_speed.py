from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("portfolios", "0004_backtest_models"),
    ]

    operations = [
        migrations.AddField(
            model_name="botconfig",
            name="replay_mode_enabled",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="backtest",
            name="speed",
            field=models.CharField(
                choices=[("1x", "1x"), ("5x", "5x"), ("10x", "10x"), ("max", "Max")],
                default="max",
                max_length=3,
            ),
        ),
    ]
