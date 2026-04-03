import copy
import json
import logging
import math
import os

import requests

from common.code_status import change_set_status
from common.log import setup_logger
from quality_platform_backend.settings import BASE_DIR

CELERY_LOGPATH = os.path.join(BASE_DIR, 'trouble_shoot', 'celerylogs')


class ChangeSet:
    def __init__(self, task_id, env):
        if env == "0":
            self.base_url = "https://toolchain.mastergo.com/query"
        else:
            self.base_url = "https://toolchain-dev.mastergo.com/query"

        logpath = os.path.join(CELERY_LOGPATH, "fetch_changeset")
        loggername = setup_logger(logpath)
        self.logger = logging.getLogger(loggername)
        self.logger.info("begin search ChangeSet, task_id: %s" % str(task_id))

    def get_changeset(self, params):
        self.logger.info("进入单次查询, 参数:%s" % str(params))
        try:
            changeset_res = requests.get(self.base_url, params=params)
            changeset_res = json.loads(changeset_res.content)
            if changeset_res["status"] != 0:
                content = copy.deepcopy(change_set_status["3"])
                if "err" in changeset_res:
                    if changeset_res["err"] == "no this fileKey":
                        content = copy.deepcopy(change_set_status["4"])
                self.logger.exception("单次获取change失败，参数信息：%s, status：%s, err: %s" % (
                    str(params), str(changeset_res["status"]), str(changeset_res["err"])))
                return content
            content = copy.deepcopy(change_set_status["2"])
            content["data"] = changeset_res
            self.logger.info("单次获取change成功")
            return content
        except Exception as e:
            content = copy.deepcopy(change_set_status["3"])
            self.logger.exception("单次获取change失败，参数信息：%s, 报错信息：%s" % (str(params), str(e)))
            return content

    def get_all_changeset(self, params):
        self.logger.info("进入全量查询, 参数:%s" % str(params))
        try:
            fetch_status = self.get_changeset(params)
            if fetch_status["change_set_code"] != 2:
                self.logger.exception("首次获取changeset接口失败，%s" % str(fetch_status))
                return fetch_status
            else:
                self.logger.info("首次获取changeset成功")
                changeset_list = fetch_status["data"]["data"]["list"]
                total = fetch_status["data"]["data"]["total"]  # 总计
                self.logger.info("总计%s条changeset" % str(total))

            # 存储所有change set
            change_set_list = []
            if total != 0:
                if total > len(changeset_list):
                    self.logger.info("开始轮询接口进行全量查询")
                    pNum = math.ceil(total / params["pageSize"])
                    for i in range(1, pNum + 1):
                        params["pageNumber"] = i
                        res = self.get_changeset(params)
                        if res["change_set_code"] != 2:
                            self.logger.exception("轮询changeset接口失败，参数: %s" % str(params))
                            continue
                        else:
                            self.logger.info("轮询changeset接口成功，参数: %s" % str(params))
                            change_set_list.extend(res["data"]["data"]["list"])
                else:
                    change_set_list.extend(changeset_list)

                content = copy.deepcopy(change_set_status["0"])
                content["data"] = change_set_list
                content["total"] = total
                self.logger.info("获取全量change set完成")
                return content
            else:
                content = copy.deepcopy(change_set_status["5"])
                self.logger.info("获取全量change set为空")
                return content
        except Exception as e:
            content = copy.deepcopy(change_set_status["1"])
            self.logger.exception("获取全量change set失败, %s" % str(e))
            return content
