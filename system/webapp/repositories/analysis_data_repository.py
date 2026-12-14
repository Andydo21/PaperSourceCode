"""Database operations for analysis workflows."""
from webapp.models import Contract
from webapp.models import Contract, RiskRule
from webapp.models import ContractVersion
from webapp.models import User

def get_contract_for_analyze_contract(contract_id):
    return Contract.objects.get(id=contract_id)






