from django.urls import path
from django.views.decorators.csrf import csrf_exempt

from trouble_shoot import views

app_name = 'trouble_shoot'
urlpatterns = [
    path('create_search_task/', views.create_search_task, name="create_search_task"),
    path('get_tasks', views.get_tasks, name="get_tasks"),
    path('view_result', views.view_task_result, name="view_result"),
    path('fetch_c_log', views.fetch_c_log, name="fetch_c_log"),
    path('get_full_data', views.get_full_data, name="get_full_data"),
    # path('layer_filter', views.layer_filter, name="layer_filter"),
    path('create_session_task', views.create_session_task, name="create_session_task"),
    path('get_session_tasks', views.get_session_tasks, name="get_session_tasks"),
    path('view_session_info', views.view_session_info, name="view_session_info"),
]
