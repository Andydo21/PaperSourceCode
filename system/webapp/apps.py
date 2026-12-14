from django.apps import AppConfig


class ContractsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'webapp'
    label = 'contracts'  # keeps the database tables and migration history of the former contracts app
    verbose_name = 'Contract Risk Analysis'
