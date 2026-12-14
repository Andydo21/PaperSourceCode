"""Database operations for contract operations workflows."""
from webapp.models import Contract
from webapp.models import User

def get_contract_for_contract_detail(contract_id):
    return Contract.objects.get(id=contract_id)
