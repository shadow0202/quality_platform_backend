import copy
import logging
import os
import time

from celery import shared_task, chain, group

from common.changeset_tools import ChangeSet
from common.code_status import code_status
from common.elasticsearch_tools import ESLog
from common.log import setup_logger
from common.meesage_tools import Message
from common.mg_file_tools import MGFIleTools
from quality_platform_backend.settings import BASE_DIR
from trouble_shoot.models import Task, SessionTask, SessionData, OriginalChangeset, OriginalChangesetManagerLog, \
    OriginalClog

CELERY_LOGPATH = os.path.join(BASE_DIR, 'trouble_shoot', 'celerylogs')


@shared_task
def go_fetch_log_task(change_set_params, task_id):
    # 串并行结合
    chain(
        fetch_changeset.s(change_set_params, task_id),
        group(
            [
                fetch_message.s(),
                fetch_layer_data.s()
                # chain(
                #     fetch_log.s(),
                #     join_data.s()
                # ),
            ]
        )
    ).apply_async()

    # 串行方式
    # chain = fetch_changeset_log.s(change_set_params, task_id) | join_data.s() | fetch_layer_data.s() | fetch_message.s()
    # chain()


@shared_task
def fetch_changeset(change_set_params, task_id):
    """
    返回数据：{"code",0,"msg":"",}
    action: 获取changeset
    """

    logpath = os.path.join(CELERY_LOGPATH, "fetch_changeset")
    loggername = setup_logger(logpath)
    logger = logging.getLogger(loggername)

    logger.info("enter fetch_changeset, task_id: %s" % str(task_id))

    try:
        task = Task.objects.get(id=task_id)
    except Task.DoesNotExist:
        content = copy.deepcopy(code_status["6"])
        content["data"] = "查询的task不存在，task_id:%s" % str(task_id)
        return content

    try:
        cs = ChangeSet(task_id, task.env)
        fetch_changeset_status = cs.get_all_changeset(change_set_params)

        if fetch_changeset_status["change_set_code"] == 4:
            task.task_status = "3"
            task.save()
            content = copy.deepcopy(code_status["6"])
            content["data"] = "no such fileKey，task_id:%s" % str(task_id)
            content["task_id"] = task_id
            logger.exception("no such fileKey，task_id:%s" % str(task_id))
            return content

        if fetch_changeset_status["change_set_code"] == 5:
            task.task_status = "4"
            task.save()
            content = copy.deepcopy(code_status["2"])
            content["data"] = "changeset 为空, task_id: %s" % str(task_id)
            content["task_id"] = task_id
            logger.exception("changeset 为空, task_id: %s" % str(task_id))
            return content

        if fetch_changeset_status["change_set_code"] != 0:
            task.task_status = "2"
            task.save()
            content = copy.deepcopy(code_status["1"])
            content["data"] = "fetch_changeset failed, task_id: %s" % str(task_id)
            content["task_id"] = task_id
            logger.exception("fetch_changeset failed, task_id: %s" % str(task_id))
            return content

        if fetch_changeset_status["change_set_code"] == 0:
            # 更新task
            task.task_status = "1"
            task.change_set_count = fetch_changeset_status["total"]
            task.documentId = fetch_changeset_status["data"][0]["documentId"]
            task.save()

            # 更新OriginalChangeset
            change_set_list = fetch_changeset_status["data"]
            change_sets = []
            for change_set in change_set_list:
                change_sets.append(
                    OriginalChangeset(
                        change_set=change_set,
                        task=task
                    )
                )
            OriginalChangeset.objects.bulk_create(change_sets)

            content = copy.deepcopy(code_status["0"])
            content["data"] = "fetch_changeset done, task_id: %s" % str(task_id)
            content["task_id"] = task_id
            logger.info("fetch_changeset done, task_id: %s" % str(task_id))
            return content

    except Exception as e:
        task.task_status = "2"
        task.save()
        content = copy.deepcopy(code_status["1"])
        content["data"] = "fetch_changeset failed, task_id: %s, %s" % (str(task_id), str(e))
        content["task_id"] = task_id
        logger.exception("fetch_changeset failed, task_id: %s, %s" % (str(task_id), str(e)))
        return content


# @shared_task
# def fetch_log(fetch_changeset_status):
#     logpath = os.path.join(CELERY_LOGPATH, "fetch_log")
#     loggername = setup_logger(logpath)
#     logger = logging.getLogger(loggername)
#
#     task_id = fetch_changeset_status["task_id"]
#     logger.info("enter fetch_log, task_id: %s" % str(task_id))
#
#     if fetch_changeset_status["code"] != 0:
#         content = copy.deepcopy(code_status["1"])
#         content["data"] = "获取changeset失败, 不必进行log获取，task_id: %s" % str(task_id)
#         content["task_id"] = task_id
#         return content
#
#     try:
#         # 获取Clog结果
#         es = ESLog(task_id, "changeset")
#         fetch_c_log_status = es.fetch_c_log()
#         if fetch_c_log_status["es_log_code"] != 0:
#             content = copy.deepcopy(code_status["1"])
#             content["data"] = "获取 C++_Log 失败"
#             content["task_id"] = task_id
#             logger.exception("获取 C++_Log 失败")
#             return content
#
#         logger.info("开始查询changSetManager_LOG")
#         fetch_changeset_manager_log_status = es.fetch_change_set_manager_log()
#         if fetch_changeset_manager_log_status["es_log_code"] != 0:
#             content = copy.deepcopy(code_status["1"])
#             content["data"] = "获取 ChangesetManagerLog 失败"
#             content["task_id"] = task_id
#             return content
#
#         logger.info("fetch_log done, task_id: %s" % str(task_id))
#         content = copy.deepcopy(code_status["0"])
#         content["data"] = "fetch_log done, task_id: %s" % str(task_id)
#         content["task_id"] = task_id
#         return content
#     except Exception as e:
#         content = copy.deepcopy(code_status["1"])
#         content["data"] = "fetch_log failed, task_id: %s" % str(task_id)
#         content["task_id"] = task_id
#         logger.exception("fetch_log failed, task_id: %s, %s" % (str(task_id), str(e)))
#         return content


# @shared_task
# def join_data(fetch_data_status):
#     logpath = os.path.join(CELERY_LOGPATH, "join_data")
#     loggername = setup_logger(logpath)
#     logger = logging.getLogger(loggername)
#
#     task_id = fetch_data_status["task_id"]
#     logger.info("enter join_data, task_id: %s" % str(task_id))
#
#     if fetch_data_status["code"] != 0:
#         content = copy.deepcopy(code_status["1"])
#         content["data"] = "获取所有数据异常，不必进行数据拼接"
#         content["task_id"] = task_id
#         logger.exception("获取所有数据异常，不必进行数据拼接")
#         return content
#
#     try:
#         # 查询任务
#         task = Task.objects.get(id=task_id)
#     except Task.DoesNotExist:
#         content = copy.deepcopy(code_status["6"])
#         content["data"] = "查询的task不存在，task_id:%s" % str(task_id)
#         content["task_id"] = task_id
#         logger.exception("查询的task不存在，task_id:%s" % str(task_id))
#         return content
#
#     task.task_status = "4"
#     task.save()
#
#     try:
#         # change set
#         change_set_list = OriginalChangeset.objects.filter(task=task)
#
#         # change_set_manager_log
#         change_set_manager_log_res = OriginalChangesetManagerLog.objects.filter(task=task)
#
#         # c++_log
#         c_log_res = OriginalClog.objects.filter(task=task)
#
#         # 遍历changeset
#         for change_set in change_set_list:
#             messageId = change_set.change_set["messageId"]
#             actionSerialId = change_set.change_set["actionSerialId"]
#             # 搜集 changeSetManager log
#             sessionId_list = []
#             for change_set_manager_log in change_set_manager_log_res:
#                 changesetID = change_set_manager_log["_source"]["changesetID"]
#                 if messageId.strip() == changesetID.strip():
#                     change_set.cmog.add(change_set_manager_log)
#                     sessionId = change_set_manager_log["_source"]["sessionId"]
#                     # 遍历clog
#                     for c_log in c_log_res:
#                         c_sessionId = c_log["_source"]["sessionId"]
#                         if c_sessionId.strip() == sessionId.strip():
#                             sessionId_list.append(sessionId)
#                             message = c_log["_source"]["message"]
#                             if "serialID:" in message:
#                                 serialId = message.split("serialID:")[-1].strip()
#                                 actionSerialIdList = actionSerialId.strip().split(",")
#                                 actionSerialIdList = [i.strip() for i in actionSerialIdList]
#                                 if serialId in actionSerialIdList:
#                                     change_set_manager_log.clog.add(c_log)
#
#         task.task_status = "6"
#         task.save()
#         content = copy.deepcopy(code_status["0"])
#         content["data"] = "join_data done, task_id: %s" % str(task_id)
#         content["task_id"] = task_id
#         logger.info("join_data done, task_id: %s" % str(task_id))
#         return content
#     except Exception as e:
#         task.task_status = "5"
#         task.save()
#         content = copy.deepcopy(code_status["1"])
#         content["data"] = "join_data failed, task_id: %s, %s" % (str(task_id), str(e))
#         content["task_id"] = task_id
#         logger.exception("join_data failed, task_id: %s, %s" % (str(task_id), str(e)))
#         return content

@shared_task()
def fetch_message(fetch_changeset_status):
    # 获取message
    logpath = os.path.join(CELERY_LOGPATH, "fetch_message")
    loggername = setup_logger(logpath)
    logger = logging.getLogger(loggername)

    task_id = fetch_changeset_status["task_id"]
    logger.info("enter fetch_message, task_id: %s" % str(task_id))

    if fetch_changeset_status["code"] != 0:
        content = copy.deepcopy(code_status["1"])
        content["data"] = "获取changeset失败, 不必进行message获取，task_id: %s" % str(task_id)
        content["task_id"] = task_id
        return content

    try:
        # 查询任务
        task = Task.objects.get(id=task_id)
    except Task.DoesNotExist:
        content = copy.deepcopy(code_status["6"])
        content["data"] = "查询的task不存在，task_id:%s" % str(task_id)
        content["task_id"] = task_id
        logger.exception("查询的task不存在，task_id:%s" % str(task_id))
        return content

    try:
        message_tool = Message(task_id)
        fetch_message_status = message_tool.get_message()
        if fetch_message_status["message_code"] == 0:
            content = copy.deepcopy(code_status["0"])
            content["data"] = "获取全量message成功，task_id:%s" % str(task_id)
            content["task_id"] = task_id
            logger.info("获取全量message成功，task_id:%s" % str(task_id))
            return content
        else:
            content = copy.deepcopy(code_status["1"])
            content["data"] = "获取全量message失败，task_id:%s" % str(task_id)
            content["task_id"] = task_id
            logger.exception("获取全量message失败，task_id:%s" % str(task_id))
            return content
    except Exception as e:
        task.message_status = "2"
        task.save(update_fields=["message_status"])
        content = copy.deepcopy(code_status["1"])
        content["data"] = "获取全量message异常，task_id:%s, %s" % (str(task_id), str(e))
        content["task_id"] = task_id
        logger.exception("获取全量message异常，task_id:%s, %s" % (str(task_id), str(e)))
        return content


@shared_task()
def fetch_layer_data(fetch_changeset_status):
    logpath = os.path.join(CELERY_LOGPATH, "fetch_layer_data")
    loggername = setup_logger(logpath)
    logger = logging.getLogger(loggername)

    task_id = fetch_changeset_status["task_id"]
    logger.info("enter fetch_layer_data, task_id: %s" % str(task_id))

    if fetch_changeset_status["code"] != 0:
        content = copy.deepcopy(code_status["1"])
        content["data"] = "获取changeset失败, 不必进行layer获取，task_id: %s" % str(task_id)
        content["task_id"] = task_id
        return content

    try:
        # 查询任务
        task = Task.objects.get(id=task_id)
    except Task.DoesNotExist:
        content = copy.deepcopy(code_status["6"])
        content["data"] = "查询的task不存在，task_id:%s" % str(task_id)
        content["task_id"] = task_id
        logger.exception("查询的task不存在，task_id:%s" % str(task_id))
        return content

    layerId = task.layerId
    if layerId is None or layerId.strip() == "":
        task.fetch_layer_status = "9"
        task.save(update_fields=["fetch_layer_status"])
        content = copy.deepcopy(code_status["6"])
        content["data"] = "该task不用查询layerId，task_id:%s" % str(task_id)
        logger.info("该task不用查询layerId，task_id:%s" % str(task_id))
        return content

    fileKey = task.fileKey
    try:
        mg_file_tools = MGFIleTools(fileKey, task_id)
        layer_content = mg_file_tools.fetch_layer_info()
        if layer_content["mg_file_transform_code"] != 6:
            content = copy.deepcopy(code_status["1"])
            content["data"] = "获取layerData数据失败，fileKey: %s" % fileKey
            content["task_id"] = task_id
            logger.exception("获取layerData数据失败，fileKey: %s" % fileKey)
            return content
        else:
            content = copy.deepcopy(code_status["0"])
            content["data"] = "获取layerData数据成功，fileKey: %s" % fileKey
            logger.info("获取layerData数据成功，fileKey: %s" % fileKey)
            return content
    except Exception as e:
        task.fetch_layer_status = "10"
        task.save(update_fields=["fetch_layer_status"])
        content = copy.deepcopy(code_status["1"])
        content["data"] = "获取layerData异常，task_id:%s, fileKey:%s, %s" % (str(task_id), str(fileKey), str(e))
        content["task_id"] = task_id
        logger.exception("获取layerData异常，task_id:%s, fileKey:%s, %s" % (str(task_id), str(fileKey), str(e)))
        return content


@shared_task()
def get_session(session_param, task_id):
    logpath = os.path.join(CELERY_LOGPATH, "get_session")
    loggername = setup_logger(logpath)
    logger = logging.getLogger(loggername)

    try:
        # 查询任务
        sessionTask = SessionTask.objects.get(id=task_id)
    except SessionTask.DoesNotExist:
        content = copy.deepcopy(code_status["6"])
        content["data"] = "查询的sessionTask不存在，task_id:%s" % str(task_id)
        logger.exception("查询的sessionTask不存在，task_id:%s" % str(task_id))
        return content

    try:
        es = ESLog(task_id, "session")
        logger.info("开始查询session信息")
        session_result = es.fetch_session_data(session_param)
        if session_result["es_log_code"] != 0:
            content = copy.deepcopy(code_status["1"])
            content["data"] = "获取session信息失败"
            sessionTask.task_status = "2"
            sessionTask.save()
            logger.exception("获取session信息失败")
            return content
        else:
            session_data = session_result["data"]
            if len(session_data) == 0:
                content = copy.deepcopy(code_status["2"])
                content["data"] = "获取session为空"
                sessionTask.task_tatus = "3"
                sessionTask.save()
                logger.info("获取session为空")
                return content
            sessionTask.session_count = len(session_data)
            session_data_list = []
            for session in session_data:
                sessionData = SessionData()
                sessionData.session_data = session
                sessionData.task = sessionTask
                session_data_list.append(sessionData)
            SessionData.objects.bulk_create(session_data_list)
        sessionTask.task_status = 1
        sessionTask.save()
        content = copy.deepcopy(code_status["0"])
        content["data"] = task_id
        logger.info("获取session完成")
        return content
    except Exception as e:
        sessionTask.task_status = 2
        sessionTask.save()
        content = copy.deepcopy(code_status["1"])
        content["data"] = "获取session异常，task_id:%s, %s" % (str(task_id), str(e))
        logger.exception("获取session异常，task_id:%s, %s" % (str(task_id), str(e)))
        return content
