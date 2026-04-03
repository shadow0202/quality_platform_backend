from django.contrib import admin

# Register your models here.
from utilities.models import TestDevice, JiraProject, BugCountRobot, BugCountData, JiraStatuSyncTask, JiraStatuSyncData, JiraData

admin.site.register(TestDevice)
admin.site.register(JiraProject)
admin.site.register(BugCountRobot)
admin.site.register(BugCountData)
admin.site.register(JiraStatuSyncTask)
admin.site.register(JiraStatuSyncData)
admin.site.register(JiraData)
