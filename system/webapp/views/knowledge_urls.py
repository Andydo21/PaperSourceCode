from django.urls import path
from . import knowledge_views as intelligence

urlpatterns = [
    path('contract-intelligence/', intelligence.workspace, name='contract_intelligence'),
    path('contracts/<int:contract_id>/intelligence/', intelligence.workspace, name='contract_intelligence_detail'),
    path('api/contracts/<int:contract_id>/intelligence/search/', intelligence.search_api, name='contract_intelligence_search'),
]
