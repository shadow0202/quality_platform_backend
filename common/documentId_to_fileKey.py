import copy
import json
import logging
import os

import requests

from common.code_status import code_status
from common.log import setup_logger
from quality_platform_backend.settings import BASE_DIR

CELERY_LOGPATH = os.path.join(BASE_DIR, 'trouble_shoot', 'celerylogs')


class DocumentIdToFileKey:
    def __init__(self, documentId, env):
        self.documentId = documentId
        if env == "0":
            self.url = "https://toolchain.mastergo.com/filekey/%s" % self.documentId
        else:
            self.url = "https://toolchain-dev.mastergo.com/filekey/%s" % self.documentId
        logpath = os.path.join(CELERY_LOGPATH, "docId_to_fileKey")
        loggername = setup_logger(logpath)
        self.logger = logging.getLogger(loggername)
        self.logger.info("begin search ChangeSet")

    def dooId_to_fileKey(self):
        try:
            res = requests.get(self.url)
            res = json.loads(res.text)
            if res["status"] == 0:
                file_key = res["data"]["fileKey"]
                content = copy.deepcopy(code_status["0"])
                content["data"] = file_key
                self.logger.info("查询fileKey成功，docId：%s, fileKey:%s" % (self.documentId, file_key))
                return content
            else:
                content = copy.deepcopy(code_status["1"])
                content["data"] = ""
                self.logger.exception("查询fileKey失败，docId：%s" % self.documentId)
                return content
        except Exception as e:
            content = copy.deepcopy(code_status["1"])
            content["data"] = ""
            self.logger.exception("查询fileKey失败，docId：%s, %s" % (self.documentId, str(e)))
            return content
