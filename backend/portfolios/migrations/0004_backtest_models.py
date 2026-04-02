from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('portfolios', '0003_add_botconfig_allocated_capital'),
    ]

    operations = [
        migrations.CreateModel(
            name='Backtest',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('start_date', models.DateField()),
                ('end_date', models.DateField()),
                ('simulated_date', models.DateField()),
                ('status', models.CharField(
                    choices=[('running', 'Running'), ('paused', 'Paused'), ('completed', 'Completed'), ('stopped', 'Stopped')],
                    default='running',
                    max_length=10,
                )),
                ('starting_capital', models.DecimalField(decimal_places=2, max_digits=12)),
                ('current_cash', models.DecimalField(decimal_places=2, max_digits=12)),
                ('total_value', models.DecimalField(decimal_places=2, max_digits=12)),
                ('strategy_snapshot', models.CharField(max_length=20)),
                ('watchlist_snapshot', models.JSONField(default=list)),
                ('risk_level_snapshot', models.CharField(max_length=20)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('portfolio', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='backtests',
                    to='portfolios.portfolio',
                )),
            ],
            options={'db_table': 'portfolios_backtest', 'ordering': ['-created_at']},
        ),
        migrations.CreateModel(
            name='BacktestTrade',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ticker', models.CharField(max_length=10)),
                ('action', models.CharField(choices=[('buy', 'Buy'), ('sell', 'Sell')], max_length=4)),
                ('quantity', models.DecimalField(decimal_places=4, max_digits=12)),
                ('price_at_execution', models.DecimalField(decimal_places=4, max_digits=12)),
                ('simulated_date', models.DateField()),
                ('confidence', models.CharField(max_length=6)),
                ('reasoning', models.TextField()),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('backtest', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='trades',
                    to='portfolios.backtest',
                )),
            ],
            options={'db_table': 'portfolios_backtesttrade', 'ordering': ['simulated_date']},
        ),
        migrations.CreateModel(
            name='BacktestPortfolioSnapshot',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('date', models.DateField()),
                ('portfolio_value', models.DecimalField(decimal_places=2, max_digits=12)),
                ('cash', models.DecimalField(decimal_places=2, max_digits=12)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('backtest', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='snapshots',
                    to='portfolios.backtest',
                )),
            ],
            options={'db_table': 'portfolios_backtestportfoliosnapshot', 'ordering': ['date']},
        ),
    ]
