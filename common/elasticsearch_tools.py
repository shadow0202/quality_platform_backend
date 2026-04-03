import copy
import logging
import os
from elasticsearch import Elasticsearch
from datetime import datetime, timedelta
from common.code_status import es_log_status
from common.log import setup_logger
from quality_platform_backend.settings import BASE_DIR
from trouble_shoot.models import Task, OriginalChangesetManagerLog, OriginalClog, SessionTask

CELERY_LOGPATH = os.path.join(BASE_DIR, 'trouble_shoot', 'celerylogs')


def localToUTC(time="2024-04-19+11:30:31"):
    """
    当前时间转换utc时间 / 指定时间戳转换utc时间，单位秒
    :param time:2024-04-19+11:30:31
    :return: 2022-09-26T11:05:01Z
    """
    if time:
        date_stamp = datetime.strptime(time, "%Y-%m-%d+%H:%M:%S")
        now_time = date_stamp
    else:
        now_time = datetime.now()

    utc_time = now_time - timedelta(hours=8)  # UTC只是比北京时间提前了8个小时

    utc_time = utc_time.strftime("%Y-%m-%dT%H:%M:%SZ")  # 转换成Aliyun要求的传参格式...

    return utc_time


class ESLog:
    def __init__(self, task_id, task_type):
        self.__elasticsearch = Elasticsearch(
            ["http://es-cn-nif1wc9fr00179kpy.elasticsearch.aliyuncs.com:9200"],
            http_auth=('wangbingqi', 'wangbingqi_086')
        )

        if task_type == "changeset":
            self.task = Task.objects.get(id=task_id)

        else:
            self.task = SessionTask.objects.get(id=task_id)

        self.documentId = self.task.documentId

        startTime = self.task.startTime
        endTime = self.task.endTime
        self.start_time = localToUTC(startTime)
        self.end_time = localToUTC(endTime)

        if self.task.env == "0":
            self.index = "logstash-k8s.transfer.master-web.log-prod-*"
        else:
            self.index = "logstash-k8s.transfer.master-web.log-dev-*"

        logpath = os.path.join(CELERY_LOGPATH, "fetch_log")
        loggername = setup_logger(logpath)
        self.logger = logging.getLogger(loggername)
        self.logger.info("begin search ESLog, task_id:%s" % str(task_id))

    def fetch_change_set_manager_log(self, changesetID):
        self.logger.info("进入fetch_change_set_manager_lgo")
        try:
            base_body = {
                "from": 0,
                "query": {
                    "bool": {
                        "must": [
                            {
                                "match": {
                                    "type": {
                                        "query": "ChangesetManager"
                                    }
                                }
                            },
                            {
                                "match_phrase": {
                                    "changesetID": {
                                        "query": changesetID
                                    }

                                }
                            },
                            {
                                "match": {
                                    "documentId": {
                                        "query": self.documentId
                                    }

                                }
                            },
                            {
                                "match_phrase": {
                                    "message": {
                                        "query": "upstream sent"
                                    }
                                }
                            },
                            {
                                "range": {
                                    "createTime": {
                                        "gte": self.start_time,
                                        "lt": self.end_time
                                    }
                                }
                            }
                        ]
                    }
                }
            }
            fetch_log_status = self.get_search_result(body=base_body)
            return fetch_log_status
        except Exception as e:
            content = copy.deepcopy(es_log_status["1"])
            self.logger.exception("获取changeSetManager失败，%s" % str(e))
            return content

    def fetch_c_log(self, sessionId, actionSerialId):
        self.logger.info("fetch_c_log")
        try:
            base_body = {
                "from": 0,
                "query": {
                    "bool": {
                        "must": [
                            {
                                "match": {
                                    "type": {
                                        "query": "C++_LOG"
                                    }
                                }
                            },
                            {
                                "match": {
                                    "source": {
                                        "query": "REPORT"
                                    }

                                }
                            },
                            {
                                "match":
                                    {
                                        "documentId": {
                                            "query": self.documentId
                                        }
                                    }
                            },
                            {
                                "match_phrase": {
                                    "sessionId": {
                                        "query": sessionId
                                    }

                                }
                            },
                            {
                                "intervals": {
                                    "message": {
                                        "match": {
                                            "ordered": True,
                                            "query": "serialID:%s" % actionSerialId
                                        }
                                    }
                                }
                            },
                            {
                                "range": {
                                    "createTime": {
                                        "gte": self.start_time,
                                        "lt": self.end_time
                                    }
                                }
                            }
                        ]
                    }
                }
            }
            fetch_log_status = self.get_search_result(body=base_body)
            return fetch_log_status
        except Exception as e:
            self.logger.exception("获取C++_LOG失败，%s" % str(e))
            content = copy.deepcopy(es_log_status["1"])
            return content

    def fetch_session_data(self, session_param):
        self.logger.info("进入 session 基本信息查询")
        try:
            param = []
            for key, value in session_param.items():
                param.append(
                    {
                        "match": {
                            key: {
                                "query": value
                            }

                        }
                    }
                )

            param.append(
                {
                    "range": {
                        "createTime": {
                            "gte": self.start_time,
                            "lt": self.end_time
                        }
                    }
                }
            )

            base_body = {
                "from": 0,
                "query": {
                    "bool": {
                        "must": param
                    }
                }
            }
            session = self.get_search_result(body=base_body)
            return session
        except Exception as e:
            session = copy.deepcopy(es_log_status["1"])
            session["data"] = "获取session信息失败，%s" % str(e)
            self.logger.exception("获取session信息失败，%s" % str(e))
            return session

    def fetch_performance_data(self, session_id):
        self.logger.info("进入性能数据查询")
        try:
            base_body = {
                "from": 0,
                "query": {
                    "bool": {
                        "must": [
                            {
                                "match": {
                                    "type": {
                                        "query": "performance"
                                    }
                                }
                            },
                            {
                                "match": {
                                    "sessionId": {
                                        "query": session_id
                                    }

                                }
                            }
                        ],
                        "should": [
                            {
                                "match_phrase": {
                                    "message": "canvasLoadCFCP"
                                }
                            },
                            {
                                "match_phrase": {
                                    "message": "canvasLoadInit"
                                }
                            },
                            {
                                "match_phrase": {
                                    "message": "canvasLoadCFMP"
                                }
                            }
                        ],
                        "minimum_should_match": 1
                    }
                }
            }
            performance_log = self.get_search_result(body=base_body)
            return performance_log
        except Exception as e:
            performance_log = copy.deepcopy(es_log_status["1"])
            performance_log["data"] = "获取性能数据失败，%s" % str(e)
            self.logger.exception("获取性能数据失败，%s" % str(e))
            return performance_log

    def fetch_resource_data(self, session_id):
        self.logger.info("进入资源数据查询")
        try:
            base_body = {
                "from": 0,
                "query": {
                    "bool": {
                        "must": [
                            {
                                "match": {
                                    "type": {
                                        "query": "memoryStatistics"
                                    }
                                }
                            },
                            {
                                "match": {
                                    "sessionId": {
                                        "query": session_id
                                    }

                                }
                            }
                        ],
                    }
                }
            }
            resource_log = self.get_search_result(body=base_body)
            return resource_log
        except Exception as e:
            resource_log = copy.deepcopy(es_log_status["1"])
            resource_log["data"] = "获取资源数据失败，%s" % str(e)
            self.logger.exception("获取资源数据失败，%s" % str(e))
            return resource_log

    def fetch_offline_cache_data(self, session_id):
        self.logger.info("进入离线缓存数据查询")
        try:
            base_body = {
                "from": 0,
                "query": {
                    "bool": {
                        "must": [
                            {
                                "match": {
                                    "type": {
                                        "query": "ChangesetManager"
                                    }
                                }
                            },
                            {
                                "match": {
                                    "storeCount": {
                                        "query": "0",
                                        "type": "phrase"
                                    }

                                }
                            }
                        ],
                    }
                }
            }
            offline_cache_data = self.get_search_result(body=base_body)
            return offline_cache_data
        except Exception as e:
            offline_cache_data = copy.deepcopy(es_log_status["1"])
            offline_cache_data["data"] = "获取离线缓存数据失败，%s" % str(e)
            self.logger.exception("获取离线缓存数据失败，%s" % str(e))
            return offline_cache_data

    def fetch_crash_data(self, session_id):
        self.logger.info("进入崩溃数据查询")
        try:
            base_body = {
                "from": 0,
                "query": {
                    "bool": {
                        "must": [
                            {
                                "match": {
                                    "type": {
                                        "query": "ChangesetManager"
                                    }
                                }
                            },
                            {
                                "match": {
                                    "storeCount": {
                                        "query": "0",
                                        "type": "phrase"
                                    }

                                }
                            }
                        ],
                    }
                }
            }
            offline_cache_data = self.get_search_result(body=base_body)
            return offline_cache_data
        except Exception as e:
            offline_cache_data = copy.deepcopy(es_log_status["1"])
            offline_cache_data["data"] = "获取离线缓存数据失败，%s" % str(e)
            self.logger.exception("获取离线缓存数据失败，%s" % str(e))
            return offline_cache_data

    def get_search_result(self, body, scroll='5m', timeout='1m', size=1000):
        """
        获取所有数据 自动忽略form、size字段
        :param scroll:
        :param timeout:
        :param size:
        :param body:
        :return:
        """
        self.logger.info("进入get_search_result")
        try:
            queryData = self.__elasticsearch.search(
                index=self.index,
                scroll=scroll,
                timeout=timeout,
                size=size,
                body=body
            )
            self.logger.info("__elasticsearch.search 首次查询完成")
            mdata = queryData.get("hits").get("hits")
            scroll_id = queryData["_scroll_id"]
            total = queryData["hits"]["total"]['value']
            self.logger.info("总计%s条, 进入轮询查询" % str(total))

            for i in range(int(total / 1000)):
                res = self.__elasticsearch.scroll(scroll_id=scroll_id, scroll='5m')
                mdata = mdata + res["hits"]["hits"]

            content = copy.deepcopy(es_log_status["0"])
            content["data"] = mdata
            self.logger.info("查询es完成")
            return content
        except Exception as e:
            content = copy.deepcopy(es_log_status["1"])
            content["data"] = "获取es失败，%s" % str(e)
            self.logger.exception("查询es失败，%s" % str(e))
            return content
