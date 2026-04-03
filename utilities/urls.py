from django.urls import path
from django.views.decorators.csrf import csrf_exempt

from utilities import views

app_name = 'utilities'
urlpatterns = [
    path('devicesInfo', views.get_devices, name="devicesInfo"),

    path('getJiraProjectsFromJira', views.get_jira_projects_from_jira_api, name="getJiraProjectsFromJira"),
    path('getJiraProjectsFromDb', views.get_jira_projects_from_db, name="getJiraProjectsFromDb"),

    path('createJiraBugRebot', views.create_jira_bug_rebot, name="createJiraBugRebot"),
    path('deleteJiraBugRebot', views.delete_jira_bug_robot, name="deleteJiraBugRebot"),
    path('getJiraBugRobot', views.get_jira_bug_robot, name="getJiraBugRobot"),

    # 屏蔽直通接口
    # path('createJiraStatuSyncTask', views.createJiraStatusSyncTask, name="createJiraStatuSyncTask"),
    # path('commonProjectDuplicateJira', csrf_exempt(views.CommonProjectDuplicateJira.as_view())),
    # path('mgocProjectDistributeJira', csrf_exempt(views.MgocProjectDistributeJira.as_view())),
    # path('mgocProjectDuplicateJira', csrf_exempt(views.MgocProjectDuplicateJira.as_view())),
    # path('mgocProjectClosedJira', csrf_exempt(views.MgocProjectClosedJira.as_view())),

    path('getJiraStatuSyncTask', views.getJiraStatuSyncTask),
    path('countJiraData', views.count_jira_data_view),
    path('getJiraStatuSyncData/<str:task_id>/<str:mod_type>', views.getJiraStatuSyncData),

    path('create_sync_task', csrf_exempt(views.create_sync_task)),
]
