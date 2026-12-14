"""Contract-mode NewIdea routes mounted in the main web, not prototype URLs."""
from django.urls import path
from .views import contract_views
from .views.knowledge_views import evidence_sources, search_jobs, search_knowledge

urlpatterns=[
    path('newidea/',contract_views.workspace,name='newidea_workspace'),
    path('newidea/contracts/<int:contract_id>/',contract_views.workspace,name='newidea_contract'),
    path('api/newidea/ask/',contract_views.ask,name='newidea_ask'),
    path('api/newidea/search/', search_knowledge, name='newidea_knowledge_search'),
    path('api/newidea/jobs/', search_jobs, name='newidea_search_jobs'),
    path('api/newidea/versions/<int:version_id>/sources/', evidence_sources, name='newidea_sources'),
    path('api/newidea/contracts/<int:contract_id>/search/',contract_views.search_contract,name='newidea_search'),
]
