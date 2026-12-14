from webapp.models import Contract, ContractVersion, ContractFile, RiskRule, AIAnalysis, RiskFinding, Review, AuditLog
from extraction.models import Clause
import os


class UserRepository:
    @staticmethod
    def get_all_users_with_roles():
        from webapp.models import User
        return User.objects.all().select_related('role')
