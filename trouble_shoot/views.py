import copy
import json
import logging

from django.db.models import Q
from django.http import HttpResponse, JsonResponse

# Create your views here.
from django.views.decorators.csrf import csrf_exempt

from common.code_status import code_status
from common.documentId_to_fileKey import DocumentIdToFileKey
from common.elasticsearch_tools import ESLog
from common.meesage_tools import Message
from common.paging import Paging, Scroll
from common.utils import checkout_key_in_dict
from trouble_shoot.assemble_query import assemble_search_result, get_session_update_time
from trouble_shoot.models import Task, JoinedDataResult, SessionTask, SessionData, OriginalChangeset, OriginalMessage
from trouble_shoot.tasks import go_fetch_log_task, get_session

logger = logging.getLogger('mglog')


@csrf_exempt
def create_search_task(request):
    if request.method == "POST":
        logger.info("enter create_search_task: POST")
        try:
            r = Task()
            changeset_param = {
                "pageSize": 1000,
            }

            data = json.loads(request.body.decode())

            # 环境: prod/dev
            env = data['env']
            if env == "" or env is None:
                env = "0"
            r.env = env
            logger.info("env: %s" % env)

            # 开始时间
            startTime = data['startTime']
            if startTime != "" and startTime is not None:
                changeset_param["startTime"] = startTime.strip()
                r.startTime = startTime.strip()
                logger.info("startTime: %s" % startTime)
            else:
                content = copy.deepcopy(code_status["3"])
                content["data"] = "startTime 不能为空"
                logger.exception("startTime 不能为空")
                return JsonResponse(content, safe=False)

            # 非空参数
            endTime = data['endTime']
            if endTime != "" and endTime is not None:
                changeset_param["endTime"] = endTime.strip()
                r.endTime = endTime.strip()
                logger.info("endTime: %s" % endTime)
            else:
                content = copy.deepcopy(code_status["3"])
                content["data"] = "endTime 不能为空"
                logger.exception("endTime 不能为空")
                return JsonResponse(content, safe=False)

            userId = data['userId']
            if userId != "" and userId is not None:
                changeset_param["userId"] = userId.strip()
                r.userId = userId
                logger.info("userId: %s" % userId)

            # 高级查询
            layerId = data['layerId']
            if layerId != "" and layerId is not None:
                changeset_param["layerId"] = layerId.strip()
                r.layerId = layerId.strip()
                logger.info("layerId: %s" % layerId)

            # 非空参数
            file_ident = data['file_ident']
            if file_ident != "" and file_ident is not None:
                if "-" in file_ident:
                    changeset_param["fileKey"] = file_ident.strip()
                    r.fileKey = file_ident.strip()
                    logger.info("fileKey: %s" % file_ident)
                else:
                    r.documentId = file_ident
                    logger.info("documentId: %s" % file_ident)
                    d2f = DocumentIdToFileKey(file_ident, env)
                    response = d2f.dooId_to_fileKey()
                    if response["code"] != 0:
                        r.task_status = "7"
                        r.save()
                        content = copy.deepcopy(code_status["2"])
                        content["data"] = "没有查询到该documentId关联的fileKey，请确认documentId是否正确，或者直接使用fileKey进行查询。"
                        logger.exception(
                            "没有查询到该documentId关联的fileKey，请确认documentId是否正确，或者直接使用fileKey进行查询。documentId: %s" % file_ident)
                        return JsonResponse(content, safe=False)
                    else:
                        fileKey = response["data"]
                        logger.info("fileKey: %s" % fileKey)
                        changeset_param["fileKey"] = fileKey.strip()
                        r.fileKey = fileKey.strip()
            else:
                content = copy.deepcopy(code_status["3"])
                content["data"] = "documentId/fileKey 不能为空"
                logger.exception("documentId/fileKey 不能为空")
                return JsonResponse(content, safe=False)

            r.save()
            go_fetch_log_task.delay(changeset_param, r.id)
            logger.info("enter go_fetch_log_task")
            content = copy.deepcopy(code_status["0"])
            return JsonResponse(content, safe=False)
        except Exception as e:
            content = copy.deepcopy(code_status["1"])
            content["data"] = str(e)
            return JsonResponse(content, safe=False)
    else:
        content = copy.deepcopy(code_status["5"])
        return JsonResponse(content, safe=False)


def get_tasks(request):
    if request.method == "GET":
        logger.info("enter get_tasks: GET")
        try:
            tasks = Task.objects.all().order_by("-id")
            task_list = []
            if tasks:
                for task in tasks:
                    task_list.append(
                        {
                            "id": task.id,
                            "documentId": task.documentId,
                            "fileKey": task.fileKey,
                            "userId": task.userId,
                            "layerId": task.layerId,
                            "startTime": task.startTime,
                            "endTime": task.endTime,
                            "change_set_count": task.change_set_count,
                            "task_status": task.get_task_status_display(),
                            "message_status": task.get_message_status_display(),
                            "fetch_layer_status": task.get_fetch_layer_status_display(),
                            "env": task.get_env_display()
                        }
                    )
            content = copy.deepcopy(code_status["0"])
            content["data"] = task_list
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = copy.deepcopy(code_status["1"])
            content["data"] = "无任务列表返回, %s" % str(e)
            logger.exception("无任务列表返回, %s" % str(e))
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = copy.deepcopy(code_status["5"])
        return HttpResponse(json.dumps(content), content_type="application/json")


def view_task_result(request):
    if request.method == "GET":
        logger.info("enter view_task_result: GET")
        field = request.GET.get("field").strip()
        task_id = request.GET.get("task_id").strip()
        try:
            task = Task.objects.get(id=task_id)
        except Task.DoesNotExist:
            content = copy.deepcopy(code_status["6"])
            content["data"] = "查询的task不存在，task_id:%s" % str(task_id)
            return HttpResponse(json.dumps(content), content_type="application/json")

        if task.task_status == "1":
            changesets = OriginalChangeset.objects.filter(task=task)
        else:
            content = copy.deepcopy(code_status["1"])
            content["data"] = "task_status:%s" % task.get_task_status_display()
            return HttpResponse(json.dumps(content), content_type="application/json")

        # 判断是否可以进行高级筛选
        if field == "" or field is None:
            page = Paging(request)
            count = changesets.count()
            if count < page.start:
                content = copy.deepcopy(code_status["2"])
                content["data"] = "页码超限"
                return HttpResponse(json.dumps(content), content_type="application/json")
            elif page.start <= count < page.end:
                changesets = changesets[page.start:]
            else:
                changesets = changesets[page.start:page.end]

            # 组装结果
            assemble_result = assemble_search_result(task, changesets)
            content = copy.deepcopy(code_status["0"])
            content["data"] = {"result": assemble_result, "count": count}
            return HttpResponse(json.dumps(content), content_type="application/json")
        else:
            if task.message_status == "1":
                q = Q(task=task)
                # 获取message成功的
                q.add(Q(message__contains={"message_code": 0}), q.AND)
                # q.add(Q(message__has_key='layers'), q.AND)
                # 获取message中有这个layerId的
                q.add(Q(message__contains={'data': {'layers': {'id': task.layerId}}}), q.AND)
                hit_message_res = OriginalMessage.objects.filter(q)

                # 装载符合结果的queryset
                hit_changeset_list = []

                # 命中该layerId的结果
                if hit_message_res:
                    for hit_message in hit_message_res:
                        message = hit_message.message
                        layers = message["data"]["layers"]
                        for layer in layers:
                            if layer["id"] == task.layerId:
                                fileds = field.split(".")
                                is_exit = checkout_key_in_dict(layer, fileds)
                                if is_exit != "not_exist":
                                    changeset = OriginalChangeset.objects.get(message=hit_message)
                                    hit_changeset_list.append(changeset)
                if hit_changeset_list:
                    page = Paging(request)
                    count = len(hit_changeset_list)
                    if count < page.start:
                        content = copy.deepcopy(code_status["2"])
                        content["data"] = "页码超限"
                        return HttpResponse(json.dumps(content), content_type="application/json")
                    elif page.start <= count < page.end:
                        hit_joined_res = hit_changeset_list[page.start:]
                    else:
                        hit_joined_res = hit_changeset_list[page.start:page.end]

                    # 组装结果
                    assemble_result = assemble_search_result(task, hit_joined_res)
                    content = copy.deepcopy(code_status["0"])
                    content["data"] = {"result": assemble_result, "count": count}
                    return HttpResponse(json.dumps(content), content_type="application/json")
                else:
                    content = copy.deepcopy(code_status["2"])
                    return HttpResponse(json.dumps(content), content_type="application/json")
            else:
                content = copy.deepcopy(code_status["6"])
                content["data"] = "message 还未运行完成，不可进行高级筛选"
                return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = copy.deepcopy(code_status["5"])
        return HttpResponse(json.dumps(content), content_type="application/json")


def fetch_c_log(request):
    if request.method == "GET":
        logger.info("enter fetch_c_log: GET")
        # changeset id
        changeset_id = request.GET.get("changeset_id")
        # task id
        task_id = request.GET.get("task_id")
        try:
            logger.info("查询changeset, changeset_id: %s" % changeset_id)
            change_set = OriginalChangeset.objects.get(id=changeset_id)
        except OriginalChangeset.DoesNotExist:
            content = copy.deepcopy(code_status["6"])
            content["data"] = "查询的OriginalChangeset不存在，changeset_id:%s" % str(changeset_id)
            logger.exception("查询的OriginalChangeset不存在，changeset_id:%s" % str(changeset_id))
            return HttpResponse(json.dumps(content), content_type="application/json")

        """解析changeset"""
        try:
            # 获取messageId
            messageId = change_set.change_set["messageId"]
            if messageId == "" or messageId is None:
                content = copy.deepcopy(code_status["1"])
                content["err"] = "'messageId'为空, 无法关联 C++_Log。"
                logger.exception("'messageId'为空, 无法关联 C++_Log。")
                return HttpResponse(json.dumps(content), content_type="application/json")
        except KeyError:
            content = copy.deepcopy(code_status["1"])
            content["err"] = "KeyError: 'messageId', 请检查此changeset中是否存在 messageId 字段。或者重试"
            logger.exception("KeyError: 'messageId', 请检查此changeset中是否存在 messageId 字段。或者重试")
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = copy.deepcopy(code_status["1"])
            content[
                "err"] = "获取 'messageId' 时失败, 请检查此changeset中是否存在 messageId 字段。或者重试。报错信息:%s" % str(
                e)
            logger.exception(
                "获取 'messageId' 时失败, 请检查此changeset中是否存在 messageId 字段。或者重试。报错信息:%s" % str(e))
            return HttpResponse(json.dumps(content), content_type="application/json")

        try:
            # 获取actionSerialId
            actionSerialId = change_set.change_set["actionSerialId"]
            if actionSerialId == "" or actionSerialId is None:
                content = copy.deepcopy(code_status["1"])
                content["err"] = "'actionSerialId'为空, 无法关联 C++_Log。"
                logger.exception("'actionSerialId'为空, 无法关联 C++_Log。")
                return HttpResponse(json.dumps(content), content_type="application/json")
        except KeyError:
            content = copy.deepcopy(code_status["1"])
            content["err"] = "KeyError: 'actionSerialId', 请检查此changeset中是否存在 actionSerialId 字段。或者重试"
            logger.exception("KeyError: 'actionSerialId', 请检查此changeset中是否存在 actionSerialId 字段。或者重试")
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = copy.deepcopy(code_status["1"])
            content[
                "err"] = "获取 'actionSerialId' 时失败, 请检查此changeset中是否存在 actionSerialId 字段。或者重试。报错信息:%s" % str(
                e)
            logger.exception(
                "获取 'actionSerialId' 时失败, 请检查此changeset中是否存在 actionSerialId 字段。或者重试。报错信息:%s" % str(
                    e))
            return HttpResponse(json.dumps(content), content_type="application/json")

        # 搜集 changeSetManager log
        esLog = ESLog(task_id, "changeset")
        fetch_change_set_manager_result = esLog.fetch_change_set_manager_log(messageId)
        if fetch_change_set_manager_result["es_log_code"] == 0:
            logs = fetch_change_set_manager_result["data"]
            if not logs:
                content = copy.deepcopy(code_status["2"])
                content["data"] = "没有对应的C++_Log"
                logger.info("没有对应的C++_Log")
                return HttpResponse(json.dumps(content), content_type="application/json")
            for log in logs:
                try:
                    sessionId = log["_source"]["sessionId"]
                except KeyError:
                    content = copy.deepcopy(code_status["1"])
                    content["err"] = "KeyError: 'sessionId', 对应的ChangesetManagerLog中无此字段。或者重试"
                    logger.exception("KeyError: 'sessionId', 对应的ChangesetManagerLog中无此字段。或者重试")
                    return HttpResponse(json.dumps(content), content_type="application/json")
                except Exception as e:
                    content = copy.deepcopy(code_status["1"])
                    content[
                        "err"] = "获取 'sessionId' 时失败, 对应的ChangesetManagerLog中无此字段。或者重试。报错信息:%s" % str(
                        e)
                    logger.exception(
                        "获取 'sessionId' 时失败, 对应的ChangesetManagerLog中无此字段。或者重试。报错信息:%s" % str(e))
                    return HttpResponse(json.dumps(content), content_type="application/json")

                actionSerialIdList = [i.strip() for i in actionSerialId.strip().split(",")]
                c_log_list = []
                for serialId in actionSerialIdList:
                    fetch_c_log_res = esLog.fetch_c_log(sessionId, serialId)
                    if fetch_c_log_res["es_log_code"] == 0:
                        c_logs = fetch_c_log_res["data"]
                        for c_log in c_logs:
                            c_log_list.append(c_log)
                    else:
                        c_log_list.append(
                            {"msg": "存在获取失败的c++_log, serialId: %s。请重试。失败信息: %s。" % (
                                str(serialId), str(fetch_c_log_res))}
                        )
                        logger.exception("存在获取失败的c++_log, serialId: %s。请重试。失败信息: %s。" % (
                        str(serialId), str(fetch_c_log_res)))
                        return HttpResponse(json.dumps(fetch_c_log_res),
                                            content_type="application/json")
                if not c_log_list:
                    content = copy.deepcopy(code_status["2"])
                    content["data"] = "没有对应的C++_Log"
                    logger.info("没有对应的C++_Log")
                    return content
                return HttpResponse(json.dumps(c_log_list),
                                    content_type="application/json")
        else:
            return HttpResponse(json.dumps(fetch_change_set_manager_result), content_type="application/json")
    else:
        content = copy.deepcopy(code_status["5"])
        return HttpResponse(json.dumps(content), content_type="application/json")


def get_full_data(request):
    if request.method == "GET":
        try:
            # task_id
            task_id = request.GET.get("task_id")
            # changeset id
            changeset_id = request.GET.get("id")
            # 获取的数据类型
            data_type = request.GET.get("data_type")
            try:
                logger.info("获取changeset全量信息, changeset_id: %s" % changeset_id)
                change_set = OriginalChangeset.objects.get(id=changeset_id)
            except OriginalChangeset.DoesNotExist:
                content = copy.deepcopy(code_status["6"])
                content["data"] = "查询的OriginalChangeset不存在，changeset_id:%s" % str(changeset_id)
                logger.exception("查询的OriginalChangeset不存在，changeset_id:%s" % str(changeset_id))
                return HttpResponse(json.dumps(content), content_type="application/json")

            if data_type == "message":
                message = change_set.message
                if message:
                    logger.info("获取message: 数据库方式")
                    message_content = message.message
                    if message_content["message_code"] == 0:
                        return HttpResponse(json.dumps(message.message), content_type="application/json")
                    else:
                        message = Message(task_id)
                        message_res = message.get_message_by_changeset(change_set)
                        return HttpResponse(json.dumps(message_res), content_type="application/json")
                else:
                    logger.info("获取message: 请求接口")
                    message = Message(task_id)
                    message_res = message.get_message_by_changeset(change_set)
                    return HttpResponse(json.dumps(message_res), content_type="application/json")

            elif data_type == "change_set":
                return HttpResponse(json.dumps(change_set.change_set), content_type="application/json")
            # elif data_type == "operation":
            #     operation = change_set.change_set["operation"] if "operation" in change_set.change_set[
            #         "operation"] else ""
            #     if operation:
            #         scroll = Scroll(request)
            #         count = len(operation)
            #         if count < scroll.start:
            #             content = copy.deepcopy(code_status["2"])
            #             content["data"] = "页码超限"
            #             return HttpResponse(json.dumps(content), content_type="application/json")
            #         elif page.start <= count < page.end:
            #             changesets = changesets[page.start:]
            #         else:
            #             changesets = changesets[page.start:page.end]
            #
            #     else:
            #         return HttpResponse(json.dumps({"operation": {}}), content_type="application/json")
            else:
                content = copy.deepcopy(code_status["1"])
                content["data"] = "data type 错误"
                return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = copy.deepcopy(code_status["1"])
            content["data"] = "取值失败, %s" % str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = copy.deepcopy(code_status["5"])
        return HttpResponse(json.dumps(content), content_type="application/json")


@csrf_exempt
def create_session_task(request):
    if request.method == "POST":
        try:
            sessionTask = SessionTask()
            session_param = {}
            data = json.loads(request.body.decode())
            userId = data['userId']
            documentId = data['documentId']

            env = data['env']
            if env == "" or env is None:
                env = "0"
            sessionTask.env = env

            if not any([userId, documentId]):
                content = copy.deepcopy(code_status["3"])
                content["data"] = "userId/documentId 不能全为空"
                return JsonResponse(content, safe=False)

            if userId is not None and userId != "":
                session_param["userId"] = userId
                sessionTask.userId = str(userId)
            if documentId is not None and documentId != "":
                session_param["documentId"] = documentId
                sessionTask.documentId = str(documentId)

            # 非空参数
            startTime = data['startTime']
            if startTime != "" and startTime is not None:
                sessionTask.startTime = startTime.strip()
            else:
                content = copy.deepcopy(code_status["3"])
                content["data"] = "startTime 不能为空"
                return JsonResponse(content, safe=False)

            # 非空参数
            endTime = data['endTime']
            if endTime != "" and endTime is not None:
                sessionTask.endTime = endTime.strip()
            else:
                content = copy.deepcopy(code_status["3"])
                content["data"] = "endTime 不能为空"
                return JsonResponse(content, safe=False)

            sessionTask.save()
            get_session.delay(session_param, startTime, endTime, sessionTask.id)
            content = copy.deepcopy(code_status["0"])
            return JsonResponse(content, safe=False)
        except Exception as e:
            content = copy.deepcopy(code_status["1"])
            content["data"] = str(e)
            return JsonResponse(content, safe=False)
    else:
        content = copy.deepcopy(code_status["5"])
        return JsonResponse(content, safe=False)


def get_session_tasks(request):
    if request.method == "GET":
        try:
            tasks = SessionTask.objects.all().order_by("-id")
            task_list = []
            if tasks:
                for task in tasks:
                    task_list.append(
                        {
                            "id": task.id,
                            "documentId": task.documentId,
                            "userId": task.userId,
                            "startTime": task.startTime,
                            "endTime": task.endTime,
                            "session_count": task.session_count,
                            "task_status": task.get_task_status_display(),
                            "env": task.get_env_display()
                        }
                    )
            content = copy.deepcopy(code_status["0"])
            content["data"] = task_list
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = copy.deepcopy(code_status["1"])
            content["data"] = "无任务列表返回, %s" % str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = copy.deepcopy(code_status["5"])
        return HttpResponse(json.dumps(content), content_type="application/json")


def view_session_info(request):
    if request.method == "GET":
        task_id = request.GET.get("task_id").strip()
        try:
            sessionTask = SessionTask.objects.get(id=task_id)
        except SessionTask.DoesNotExist:
            content = copy.deepcopy(code_status["6"])
            content["data"] = "查询的sessionTask不存在，task_id:%s" % str(task_id)
            return HttpResponse(json.dumps(content), content_type="application/json")

        sessionDataList = SessionData.objects.filter(task=sessionTask).values("session_data")
        if not sessionDataList:
            content = copy.deepcopy(code_status["2"])
            return HttpResponse(json.dumps(content), content_type="application/json")

        page = Paging(request)
        count = sessionDataList.count()
        if count < page.start:
            content = copy.deepcopy(code_status["2"])
            content["data"] = "页码超限"
            return HttpResponse(json.dumps(content), content_type="application/json")
        elif page.start <= count < page.end:
            sessionData = sessionDataList[page.start:]
        else:
            sessionData = sessionDataList[page.start:page.end]
        assemble_result = get_session_update_time(sessionData)
        content = copy.deepcopy(code_status["0"])
        content["data"] = {"result": assemble_result, "count": count}
        return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = copy.deepcopy(code_status["5"])
        return JsonResponse(content, safe=False)
