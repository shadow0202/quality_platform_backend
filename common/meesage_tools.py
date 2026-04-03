import copy
import json
import logging
import os
from json import JSONDecodeError

import requests

from common.code_status import message_status
from common.log import setup_logger
from quality_platform_backend.settings import BASE_DIR
from trouble_shoot.models import Task, OriginalChangeset, OriginalMessage

CELERY_LOGPATH = os.path.join(BASE_DIR, 'trouble_shoot', 'celerylogs')


class Message:
    def __init__(self, task_id):
        self.task = Task.objects.get(id=task_id)
        if self.task.env == "0":
            self.base_url = "https://toolchain.mastergo.com/changeset/detail"
        else:
            self.base_url = "https://toolchain-dev.mastergo.com/changeset/detail"
        logpath = os.path.join(CELERY_LOGPATH, "fetch_message")
        loggername = setup_logger(logpath)
        self.logger = logging.getLogger(loggername)
        self.logger.info("begin search message, task_id:%s" % str(task_id))

    def get_message(self):
        try:
            message_list = []
            change_set_list = OriginalChangeset.objects.filter(task=self.task)
            for change_set in change_set_list:
                fileKey = change_set.change_set["fileKey"]
                index = change_set.change_set["idx"]
                params = {
                    "fileKey": fileKey,
                    "index": index
                }
                FETCH_STATUS = False
                for i in range(2):
                    self.logger.info("第%s次获取message, fileKey:%s, idx:%s" % (str(i), str(fileKey), str(index)))
                    try:
                        message_res = requests.get(self.base_url, params=params)
                        message_res = json.loads(message_res.content)
                        if message_res["status"] == 0:
                            self.logger.info("请求message接口成功")
                            content = copy.deepcopy(message_status["0"])
                            message_content = message_res["data"]["content"].replace('\\\\""', '\\""')
                            try:
                                content["data"] = json.loads(message_content, strict=False)
                            except Exception:
                                content["data"] = message_content
                            originalMessage = OriginalMessage(
                                message=content,
                                task=self.task
                            )
                            originalMessage.save()
                            # message_list.append(originalMessage)
                            change_set.message = originalMessage
                            change_set.save()
                            FETCH_STATUS = True
                            break
                        else:
                            self.logger.exception(
                                "获取message接口失败，fileKey:%s, idx:%s" % (str(fileKey), str(index)))
                    except Exception as e:
                        self.logger.exception(
                            "获取message接口失败，fileKey:%s, idx:%s, 报错信息：%s" % (str(fileKey), str(index), str(e)))
                if not FETCH_STATUS:
                    originalMessage = OriginalMessage(
                        message=message_status["1"],
                        task=self.task
                    )
                    originalMessage.save()
                    # message_list.append(originalMessage)
                    change_set.message = originalMessage
                    change_set.save()
            # OriginalMessage.objects.bulk_create(message_list)
            # OriginalChangeset.objects.bulk_update(change_set_list, fields=["message"])
            self.task.message_status = "1"
            self.task.save(update_fields=["message_status"])
            content = copy.deepcopy(message_status["0"])
            self.logger.info("message获取/保存成功，task_id: %s" % str(self.task.id))
            return content
        except Exception as e:
            self.task.message_status = "2"
            self.task.save(update_fields=["message_status"])
            content = copy.deepcopy(message_status["1"])
            self.logger.exception("message获取/保存失败，task_id: %s，%s" % (str(self.task.id), str(e)))
            return content

    def get_message_by_changeset(self, change_set):
        fileKey = change_set.change_set["fileKey"]
        index = change_set.change_set["idx"]
        params = {
            "fileKey": fileKey,
            "index": index
        }
        FETCH_STATUS = False
        for i in range(2):
            self.logger.info("第%s次获取message, fileKey:%s, idx:%s" % (str(i), str(fileKey), str(index)))
            try:
                message_res = requests.get(self.base_url, params=params)
                message_res = json.loads(message_res.content)
                if message_res["status"] == 0:
                    self.logger.info("请求message接口成功")
                    content = copy.deepcopy(message_status["0"])
                    message_content = message_res["data"]["content"].replace('\\\\""', '\\""')
                    try:
                        content["data"] = json.loads(message_content, strict=False)
                    except Exception:
                        content["data"] = message_content

                    FETCH_STATUS = True
                    return content
                else:
                    self.logger.exception(
                        "获取message接口失败，fileKey:%s, idx:%s" % (str(fileKey), str(index)))
            except Exception as e:
                self.logger.exception(
                    "获取message接口失败，fileKey:%s, idx:%s, 报错信息：%s" % (str(fileKey), str(index), str(e)))
        if not FETCH_STATUS:
            return message_status["1"]
