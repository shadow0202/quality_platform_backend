import json
import logging
from urllib.parse import urljoin

import requests
from django.db.models import Q
from django.http import HttpResponse
from django.utils.formats import date_format
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from common.code_status import code_status
from common.jira_base_info import JIRA_BASE_API, AUTH
from utilities.models import TestDevice, JiraProject, BugCountRobot, BugCountData, JiraStatuSyncTask, JiraStatuSyncData
from utilities.tasks import fetch_common_project_duplicate_issues, mod_common_project_duplicate_issues_close, \
    fetch_MGOC_project_distribute_issues, mod_MGOC_project_issues_close, fetch_MGOC_project_duplicate_issues, \
    fetch_MGOC_project_closed_issues, mod_MGOC_project_closed_issues_reopen, createJiraStatuSyncTask, go_sync_task, count_jira_data

logger = logging.getLogger('mglog')


def get_devices(request):
    if request.method == "GET":
        data = {"testDevices": []}
        try:
            testDevices = TestDevice.objects.all()
            if testDevices:
                for testDevice in testDevices:
                    data["testDevices"].append(
                        {
                            "device": testDevice.device_model,
                            "device_type": testDevice.get_device_type_display(),
                            "os_type": testDevice.get_os_type_display(),
                            "os_version": testDevice.os_version,
                            "android_version": testDevice.android_version,
                            "ios_version": testDevice.ios_version,
                            "harmony_version": testDevice.harmony_version,
                            "memory": testDevice.get_memory_display(),
                            "brand": testDevice.brand,
                            "release_date": date_format(testDevice.release_date),
                            "holder": testDevice.holder,
                        }
                    )
                content = code_status["0"]
                content["data"] = data
                return HttpResponse(json.dumps(content), content_type="application/json")
            else:
                content = code_status["2"]
                content["data"] = ""
                return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


@csrf_exempt
def borrow_device(request):
    if request.method == "POST":
        try:
            devices_id = request.POST.get("devices_id")
            mg_user = request.POST.get("mg_user")
            try:
                td = TestDevice.objects.get(id=devices_id)
            except TestDevice.DoesNotExist:
                content = code_status["2"]
                content["data"] = "传入的devices_id不存在"
                return HttpResponse(json.dumps(content), content_type="application/json")
            td.holder = mg_user
            td.save()

            content = code_status["0"]
            content["data"] = "借用成功"
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


# 从jira api获取project信息，存库
def get_jira_projects_from_jira_api(request):
    if request.method == "GET":
        try:
            path = "project"
            url = urljoin(JIRA_BASE_API, path)
            headers = {
                "Accept": "application/json",
            }
            response = requests.request(
                "GET",
                url,
                headers=headers,
                auth=AUTH
            )
            projects_info = json.loads(response.text)

            for project in projects_info:
                project_id = project["id"]
                project_key = project["key"]
                project_name = project["name"]

                jp = JiraProject()
                jp.project_id = project_id
                jp.project_key = project_key
                jp.project_name = project_name
                jp.save()
            logger.info("project 信息存储完成。")
            content = code_status["0"]
            content["data"] = "存储成功"
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = "存储失败"
        return HttpResponse(json.dumps(content), content_type="application/json")


# 从数据库中读取jira project信息
def get_jira_projects_from_db(request):
    if request.method == "GET":
        try:
            projects = JiraProject.objects.all()
            data = {"projects": []}
            for project in projects:
                project_id = project.project_id
                project_key = project.project_key
                project_name = project.project_name
                data["projects"].append(
                    {
                        "project_id": project_id,
                        "project_key": project_key,
                        "project_name": project_name,
                    }
                )
            content = code_status["0"]
            content["data"] = data
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


@csrf_exempt
def create_jira_bug_rebot(request):
    if request.method == "POST":
        try:
            logger.info("create_jira_bug_rebot: POST")
            data = json.loads(request.body.decode())
            bug_type = data["bug_type"]
            logger.info("bug_type: %s" % bug_type)
            project_id = data["project_id"]
            logger.info("project_id: %s" % project_id)
            project = JiraProject.objects.get(project_id=project_id)
            webhook = data["webhook"]
            logger.info("webhook: %s" % webhook)

            bcr = BugCountRobot()
            bcr.project = project
            bcr.bug_type = bug_type
            bcr.webhook = webhook
            bcr.save()

            content = code_status["0"]
            content["data"] = "新建机器人成功"
            return HttpResponse(json.dumps(content), content_type="application/json")

        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")

    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


@csrf_exempt
def delete_jira_bug_robot(request):
    if request.method == "POST":
        try:
            logger.info("create_jira_bug_rebot: POST")
            data = json.loads(request.body.decode())
            robot_id = data["robot_id"]
            logger.info("robot_id: %s" % robot_id)

            try:
                robot = BugCountRobot.objects.get(id=robot_id)
            except BugCountRobot.DoesNotExist:
                content = code_status["2"]
                content["data"] = "没有找到此机器人"
                return HttpResponse(json.dumps(content), content_type="application/json")

            BugCountData.objects.filter(robot=robot).delete()
            robot.delete()

            content = code_status["0"]
            content["data"] = "删除机器人成功"
            return HttpResponse(json.dumps(content), content_type="application/json")

        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")

    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


# 获取现有的robot数据
def get_jira_bug_robot(request):
    if request.method == "GET":
        try:
            logger.info("get_jira_bug_robot: GET")
            robots = BugCountRobot.objects.all()
            data = {"robots": []}
            for robot in robots:
                project_key = robot.project.project_key
                bug_type = robot.get_bug_type_display()
                webhook = robot.webhook
                data["robots"].append(
                    {
                        "robot_id": robot.id,
                        "project_key": project_key,
                        "bug_type": bug_type,
                        "webhook": webhook,
                    }
                )
            content = code_status["0"]
            content["data"] = data
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


@csrf_exempt
def createJiraStatusSyncTask(request):
    if request.method == "POST":
        try:
            createJiraStatuSyncTask.delay()

            content = code_status["0"]
            content["data"] = "创建中"
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


class CommonProjectDuplicateJira(View):
    """
    jira 状态工具类
    """

    def get(self, request):
        try:
            logger.info("CommonProjectDuplicateJira：GET, fetch_common_project_duplicate_issues")
            fetch_common_project_duplicate_issues.delay()
            content = code_status["0"]
            content["data"] = "CommonProjectDuplicateJira ：GET 执行中"
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = "CommonProjectDuplicateJira ：GET 失败" + str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")

    @csrf_exempt
    def post(self, request):
        try:
            logger.info("CommonProjectDuplicateJira：POST, mod_common_project_duplicate_issues_close")
            mod_common_project_duplicate_issues_close.delay()
            content = code_status["0"]
            content["data"] = "CommonProjectDuplicateJira：POST 执行中"
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = "CommonProjectDuplicateJira：POST 失败" + str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")


class MgocProjectDistributeJira(View):
    """
    jira 状态工具类
    """

    def get(self, request):
        try:
            logger.info("MgocProjectDistributeJira：GET, fetch_MGOC_project_distribute_issues")
            fetch_MGOC_project_distribute_issues.delay()
            content = code_status["0"]
            content["data"] = "MgocProjectDistributeJira：GET 执行中"
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = "MgocProjectDistributeJira：GET 失败" + str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")

    @csrf_exempt
    def post(self, request):
        try:
            logger.info("MgocProjectDistributeJira：POST, mod_MGOC_project_issues_close")
            mod_MGOC_project_issues_close.delay("1")
            content = code_status["0"]
            content["data"] = "MgocProjectDistributeJira：POST 执行中"
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = "MgocProjectDistributeJira：POST 失败" + str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")


class MgocProjectDuplicateJira(View):
    """
    jira 状态工具类
    """

    def get(self, request):
        try:
            logger.info("MgocProjectDuplicateJira：GET, fetch_MGOC_project_duplicate_issues")
            fetch_MGOC_project_duplicate_issues.delay()
            content = code_status["0"]
            content["data"] = "MgocProjectDuplicateJira：GET 执行中"
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = "MgocProjectDuplicateJira：GET 失败" + str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")

    @csrf_exempt
    def post(self, request):
        try:
            logger.info("MgocProjectDuplicateJira：POST, mod_MGOC_project_issues_close")
            mod_MGOC_project_issues_close.delay("2")
            content = code_status["0"]
            content["data"] = "MgocProjectDuplicateJira：POST 执行中"
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = "MgocProjectDuplicateJira：POST 失败" + str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")


class MgocProjectClosedJira(View):
    """
    jira 状态工具类
    """

    def get(self, request):
        try:
            logger.info("MgocProjectClosedJira：GET, fetch_MGOC_project_closed_issues")
            fetch_MGOC_project_closed_issues.delay()
            content = code_status["0"]
            content["data"] = "MgocProjectClosedJira：GET 执行中"
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = "MgocProjectClosedJira：GET 失败" + str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")

    @csrf_exempt
    def post(self, request):
        try:
            logger.info("MgocProjectClosedJira：POST, mod_MGOC_project_closed_issues_reopen")
            mod_MGOC_project_closed_issues_reopen.delay()
            content = code_status["0"]
            content["data"] = "MgocProjectClosedJira：POST 执行中"
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = "MgocProjectClosedJira：POST 失败" + str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")


def getJiraStatuSyncTask(request):
    """
    获取iraStatuSyncTask
    """
    if request.method == "GET":
        try:
            jiraStatuSyncTasks = JiraStatuSyncTask.objects.all().order_by("-id")
            data = {"jiraStatuSyncTasks": []}
            for jiraStatuSyncTask in jiraStatuSyncTasks:
                task_id = jiraStatuSyncTask.id
                task_name = jiraStatuSyncTask.sync_task
                create_time = jiraStatuSyncTask.create_time.strftime("%Y-%m-%d %H:%M:%S")

                fetch_common_duplicated_status = jiraStatuSyncTask.get_fetch_common_duplicated_status_display()
                mod_common_duplicated_to_close_status = jiraStatuSyncTask.get_mod_common_duplicated_to_close_status_display()

                fetch_mgoc_distributed_status = jiraStatuSyncTask.get_fetch_mgoc_distributed_status_display()
                mod_mgoc_distributed_to_close_status = jiraStatuSyncTask.get_mod_mgoc_distributed_to_close_status_display()

                fetch_mgoc_duplicated_status = jiraStatuSyncTask.get_fetch_mgoc_duplicated_status_display()
                mod_mgoc_duplicated_to_close_status = jiraStatuSyncTask.get_mod_mgoc_duplicated_to_close_status_display()

                fetch_mgoc_closed_status = jiraStatuSyncTask.get_fetch_mgoc_closed_status_display()
                mod_mgoc_closed_to_reopen_status = jiraStatuSyncTask.get_mod_mgoc_closed_to_reopen_status_display()

                data["jiraStatuSyncTasks"].append(
                    {
                        "task_id": task_id,
                        "task_name": task_name,
                        "create_time": create_time,
                        "fetch_common_duplicated_status": fetch_common_duplicated_status,
                        "mod_common_duplicated_to_close_status": mod_common_duplicated_to_close_status,
                        "fetch_mgoc_distributed_status": fetch_mgoc_distributed_status,
                        "mod_mgoc_distributed_to_close_status": mod_mgoc_distributed_to_close_status,
                        "fetch_mgoc_duplicated_status": fetch_mgoc_duplicated_status,
                        "mod_mgoc_duplicated_to_close_status": mod_mgoc_duplicated_to_close_status,
                        "fetch_mgoc_closed_status": fetch_mgoc_closed_status,
                        "mod_mgoc_closed_to_reopen_status": mod_mgoc_closed_to_reopen_status,
                    }
                )
            content = code_status["0"]
            content["data"] = data
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


def getJiraStatuSyncData(request, task_id, mod_type):
    """
    获取同步任务的具体数据
    """
    if request.method == "GET":
        try:
            jiraStatuSyncTask = JiraStatuSyncTask.objects.get(id=task_id)
            jiraStatuSyncData = JiraStatuSyncData.objects.filter(
                Q(task=jiraStatuSyncTask) & Q(mod_type=mod_type)).order_by("transition_status")
            data = {"jiraStatuSyncData": []}
            for jiraStatuSyncD in jiraStatuSyncData:
                jirad_id = jiraStatuSyncD.id
                jira_key = jiraStatuSyncD.jira_key
                jira_status = jiraStatuSyncD.jira_status
                jira_url = jiraStatuSyncD.jira_url
                project = jiraStatuSyncD.project.project_key
                transition_status = jiraStatuSyncD.get_transition_status_display()
                link_infos = jiraStatuSyncD.link_issue_infos

                data["jiraStatuSyncData"].append(
                    {
                        "id": jirad_id,
                        "jira_key": jira_key,
                        "jira_status": jira_status,
                        "jira_url": jira_url,
                        "project": project,
                        "transition_status": transition_status,
                        "link_infos": link_infos,
                    }
                )
            content = code_status["0"]
            content["data"] = data
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


@csrf_exempt
def create_sync_task(request):
    if request.method == "POST":
        try:
            logger.info("create_sync_task：POST, 进入")
            go_sync_task.delay()
            content = code_status["0"]
            content["data"] = "go_sync_task：进入异步：success"
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            logger.exception("create_sync_task：POST, 异常")
            content = code_status["1"]
            content["data"] = "go_sync_task: 进入异步：失败" + str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")


@csrf_exempt
def count_jira_data_view(request):
    if request.method == "GET":
        try:
            logger.info("统计jira数据：POST, 进入")
            count_jira_data.delay()
            content = code_status["0"]
            content["data"] = "统计jira数据：进入异步：success"
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            logger.exception("统计jira数据：POST, 异常")
            content = code_status["1"]
            content["data"] = "统计jira数据: 进入异步：失败" + str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
