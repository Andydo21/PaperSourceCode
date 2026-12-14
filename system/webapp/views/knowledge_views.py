from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_http_methods
from question_answering.services import contract_search_service
from question_answering.views.knowledge_views import knowledge_api as knowledge_http_api, json_body


@login_required
def workspace(request, contract_id=None, *, newidea=True):
    if contract_id:
        return redirect('newidea_contract', contract_id=contract_id)
    return redirect('newidea_workspace')


@require_http_methods(['POST'])
@knowledge_http_api
def search_api(request, contract_id):
    return JsonResponse(contract_search_service.search_contract(request.user, contract_id, json_body(request), existing_receipt=getattr(request, '_knowledge_search_receipt', None)))
