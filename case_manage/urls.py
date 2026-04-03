from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import TemplateView
from django.contrib.auth.decorators import login_required

from case_manage import views

app_name = 'case_manage'
urlpatterns = [
    path('caseSetOverview', (views.caseSetOverview), name="caseSetOverview"),
    path('fileOverview/<str:case_set_id>', (views.fileOverview), name="fileOverview"),
    path('download_file/<str:file_name>', (views.download_file), name="download_file"),
]
