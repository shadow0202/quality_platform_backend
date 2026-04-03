from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import TemplateView
from django.contrib.auth.decorators import login_required

from eval_import import views

app_name = 'eval_import'
urlpatterns = [
    path('getPerformanceTask', (views.getPerformanceTask), name="getPerformanceTask"),
    path('getPerformanceData/<str:task_id>', (views.getPerformanceData), name="getPerFormanceData"),
    path('getUploadFailedFiles/<str:task_id>', (views.getUploadFailedFiles), name="getUploadFailedFiles"),
    path('getOpenFailedFiles/<str:task_id>', (views.getOpenFailedFiles), name="getOpenFailedFiles"),
    path('getValidateData/<str:task_id>/<str:error_type>', (views.getValidateData), name="getValidateData"),
    path('getCaseAllResult/<str:eval_layer_id>', (views.getCaseAllResult), name="getCaseAllResult"),
    path('getUploadCostTop50/<str:task_id>', (views.getUploadCostTop50), name="getUploadCostTop50"),
    path('getOpenCostTop50/<str:task_id>', (views.getOpenCostTop50), name="getOpenCostTop50"),
    path('performance_report/<str:task_id>', (views.performance_report), name="performance_report"),
    path('download_validate/<str:validate_id>', (views.download_validate), name="download_validate"),

    path('getEvalTask', (views.getEvalTask), name="getEvalTask"),
    path('getEvalData/<str:task_id>', (views.getEvalData), name="getEvalData"),
    path('getCaseAllResult/<str:eval_layer_id>', (views.getCaseAllResult), name="getCaseAllResult"),
    path('eval_report/<str:task_id>', (views.eval_report), name="eval_report"),
    # path('getNotSimilarityCase', (views.getNotSimilarityCase), name="getNotSimilarityCase")

    path('newTaskPage', (views.newTaskPage), name='newTaskPage'),
    path('newEvalTask', (views.newEvalTask), name='newEvalTask'),
    path('newPerformanceTask', (views.newPerformanceTask), name='newPerformanceTask')
]
