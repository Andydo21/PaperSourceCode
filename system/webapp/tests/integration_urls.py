from django.urls import path, include
from extraction.views import layout_views
urlpatterns = [
    path('', include('webapp.urls')),
    path('', include('webapp.views.knowledge_urls')),
    path('', include('webapp.views.ledger_urls')),
    path('', include('question_answering.urls')),
    path('api/ai/', include('extraction.urls')),
    path('ai-extract/', layout_views.pipeline_dashboard, name='ai_extract_pipeline'),
    path('ai-extract/contracts/<int:contract_id>/', layout_views.contract_pipeline, name='ai_extract_contract'),
    path('ai-extract/contracts/<int:contract_id>/pages/<int:page_number>/', layout_views.page_inspector, name='ai_extract_page'),
]
