import atexit
import fcntl
import json
import logging
import time
import datetime as dt
from urllib.parse import urljoin

import requests
from django.db import connection

from common.jira_base_info import JIRA_BASE_API, HEADERS, AUTH, JIRA_BASE_SEARCH_URL
from common.jira_status import OPEN_STATUS, PROCESSED_STATUS, PENDING_STATUS
from apscheduler.schedulers.background import BackgroundScheduler
from django.http import HttpResponse
from django_apscheduler.jobstores import DjangoJobStore, register_job, register_events

import html
from datetime import datetime
from utilities.models import BugCountRobot, BugCountData, FeishuMembers

logger = logging.getLogger('mglog')


# 文件锁
def initscheduler(scheduler):
    f = open("scheduler.lock", "wb")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)

        register_events(scheduler)
        scheduler.start()
    except:
        pass

    def unlock():
        fcntl.flock(f, fcntl.LOCK_UN)
        f.close()

    atexit.register(unlock)

def is_connection_usable():
  try:
    connection.connection.ping()
  except:
    return False
  else:
    return True

class Robot:
    def __init__(self):
        self.features = "通知机器人"
        # 判断周几，周一获取周六周日的数据
        today = datetime.now().weekday()
        if today == 0:
            self.start_time = dt.date.fromordinal(dt.date.today().toordinal() - 3)
        else:
            self.start_time = dt.date.fromordinal(dt.date.today().toordinal() - 1)
        self.end_time = dt.date.fromordinal(dt.date.today().toordinal())

        mumbers = FeishuMembers.objects.all()
        self.mumbers_ = {}
        for mumber in mumbers:
            self.mumbers_[mumber.name] = mumber.member_id

    def get_jira_issue(self, query):
        path = "search"
        url = urljoin(JIRA_BASE_API, path)
        added_res = requests.request(
            "GET",
            url,
            headers=HEADERS,
            params=query,
            auth=AUTH
        )
        res = json.loads(added_res.text)
        return res

    def join_url(self, query):
        lt = []
        for k, v in query.items():
            lt.append(k + '=' + str(v))
        query_string = '&'.join(lt)
        url = JIRA_BASE_SEARCH_URL + '?' + query_string
        return html.unescape(url)

    # jira推送
    # 项目 jira bug 机器人
    def project_jira_robot(self):
        robots = BugCountRobot.objects.all()
        for robot in robots:
            project_key = robot.project.project_key
            bug_type = robot.get_bug_type_display()

            # 新增
            logger.info("新增查询")
            added_query = {
                'jql': 'project = %s AND issuetype = %s '
                       'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                       'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                       'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                       'AND created >= %s AND created < %s '
                       'ORDER BY priority '
                       % (project_key, bug_type, self.start_time, self.end_time),
                'maxResults': 1000
            }
            added_res = self.get_jira_issue(added_query)
            added_count = len(added_res["issues"])  # 新增数量
            added_content = []
            assignee_data = {}
            priority_data = {}
            for issue in added_res["issues"]:
                key = issue["key"]
                priority = issue["fields"]["priority"]["name"]
                summary = issue["fields"]["summary"]
                try:
                    assignee = issue["fields"]['assignee']['displayName']
                except TypeError:
                    assignee = "未分配"
                issue_url = "https://jira-software.mastergo.com/browse/%s" % key
                added_content.append(
                    {
                        "key": key,
                        "priority": priority,
                        "summary": summary,
                        "assignee": assignee,
                        "issue_url": issue_url
                    }
                )
                if assignee not in assignee_data:
                    assignee_data[assignee] = 1
                else:
                    assignee_data[assignee] += 1

                if priority not in priority_data:
                    priority_data[priority] = 1
                else:
                    priority_data[priority] += 1
            added_content_beta = {"assignee_data": assignee_data, "priority_data": priority_data}

            # 遗留
            logger.info("遗留查询")
            total_query = {
                'jql': 'project = %s AND issuetype = %s AND  status in %s '
                       'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                       'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                       'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                       'ORDER BY priority'
                       % (project_key, bug_type, OPEN_STATUS),
                'maxResults': 1000
            }

            total_res = self.get_jira_issue(total_query)
            total_count = len(total_res["issues"])

            assignee_data = {}
            priority_data = {}
            status_data = {"待处理": 0, "处理中": 0, "其他": 0}
            issues_list = total_res["issues"]
            for issue in issues_list:
                status = issue["fields"]["status"]["name"]
                priority = issue["fields"]["priority"]["name"]
                try:
                    assignee = issue["fields"]['assignee']['displayName']
                except TypeError:
                    assignee = "未分配"
                if assignee not in assignee_data:
                    assignee_data[assignee] = 1
                else:
                    assignee_data[assignee] += 1

                if priority not in priority_data:
                    priority_data[priority] = 1
                else:
                    priority_data[priority] += 1

                if status in PENDING_STATUS:
                    status_data["待处理"] += 1
                elif status in PROCESSED_STATUS:
                    status_data["处理中"] += 1
                else:
                    status_data["其他"] += 1
            retained_content = {"assignee_data": assignee_data, "priority_data": priority_data,
                                "status_data": status_data}

            logger.info("存库")
            bcd = BugCountData()
            bcd.added_yesterday_count = str(added_count)
            bcd.added_content = added_content
            bcd.in_process_count = status_data["处理中"]
            bcd.pendding_count = status_data["待处理"]
            bcd.totality = total_count
            bcd.retained_content = str(retained_content)
            bcd.robot = robot
            bcd.save()

            logger.info("发送飞书")

            if bug_type == "Oncall_线上Bug":
                content = [
                    {
                        "tag": "text",
                        "text": "1. 昨日新增: %s \n" % str(added_count)
                    }
                ]
                logger.info(added_content)
                if not added_content:
                    content += [
                        {
                            "tag": "text",
                            "text": "- 无问题详情展示 \n"
                        }
                    ]
                else:
                    for info in added_content:
                        priority = info["priority"]
                        key = info["key"]
                        summary = info["summary"]
                        assignee = info["assignee"]
                        issue_url = info["issue_url"]
                        content += [
                            {
                                "tag": "text",
                                "text": " -【%s】- " % priority
                            },
                            {
                                "tag": "a",
                                "text": key,
                                "href": issue_url
                            },
                            {
                                "tag": "text",
                                "text": " - "
                            },

                        ]
                        if assignee in self.mumbers_:
                            open_id = self.mumbers_[assignee]
                            content += [
                                {
                                    "tag": "at",
                                    "user_id": open_id,
                                }
                            ]
                        else:
                            content += [
                                {
                                    "tag": "text",
                                    "text": "@%s" % assignee,
                                }
                            ]
                        content += [
                            {
                                "tag": "text",
                                "text": " - %s \n" % summary
                            },
                        ]
                content += [
                    {
                        "tag": "text",
                        "text": "2. 存量Oncall统计 总数: %s \n" % str(total_count)
                    },
                    {
                        "tag": "text",
                        "text": "- 优先级统计: %s \n" % retained_content["priority_data"]
                    },
                    {
                        "tag": "text",
                        "text": "- 状态统计: %s \n" % retained_content["status_data"]
                    },
                    {
                        "tag": "text",
                        "text": "- 经办人统计: %s \n" % retained_content["assignee_data"]
                    }
                ]
            else:
                content = [
                    {
                        "tag": "text",
                        "text": "1. 昨日新增: %s \n" % str(added_count)
                    }
                ]

                content += [
                    {
                        "tag": "text",
                        "text": "- 优先级统计: %s \n" % added_content_beta["priority_data"]
                    },
                    {
                        "tag": "text",
                        "text": "- 经办人统计: %s \n" % added_content_beta["assignee_data"]
                    },
                ]
                content += [
                    {
                        "tag": "text",
                        "text": "2. 存量问题统计 总数: %s \n" % str(total_count)
                    },
                    {
                        "tag": "text",
                        "text": "- 优先级统计: %s \n" % retained_content["priority_data"]
                    },
                    {
                        "tag": "text",
                        "text": "- 状态统计: %s \n" % retained_content["status_data"]
                    },
                    {
                        "tag": "text",
                        "text": "- 经办人统计: %s \n" % retained_content["assignee_data"]
                    }
                ]

            feishu_url = robot.webhook
            data = {"msg_type": "post", "content": {"post": {"zh_cn": {
                "title": "%s %s日报 - %s" % (
                    time.strftime("%Y-%m-%d", time.localtime()), robot.project.project_name, bug_type),
                "content": [content]}}}}
            print(json.dumps(content, ensure_ascii=False))
            requests.post(url=feishu_url, data=json.dumps(data), headers=HEADERS)
            logger.info(project_key + " 发送完成！")

    # jira推送
    # 整体日报
    def daily_overall(self):
        # 新增
        logger.info("新增查询")
        added_query = {
            'jql': 'issuetype = %s '
                   'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                   'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                   'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                   'AND created >= %s AND created < %s ORDER BY priority ' % (
                       "Oncall_线上Bug ", self.start_time, self.end_time),
            'maxResults': 1000
        }
        added_res = self.get_jira_issue(added_query)
        added_totality = len(added_res["issues"])  # 新增数量
        added_totality_url = self.join_url(added_query)
        added_content = []
        priority_data = {
            "P0": {
                "count": 0,
                "url": self.join_url(
                    {
                        'jql': 'issuetype = %s '
                               'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND created >= %s AND created < %s AND priority = %s' % (
                                   "Oncall_线上Bug ", self.start_time, self.end_time, "P0"),
                    }
                )
            },
            "P1": {
                "count": 0,
                "url": self.join_url(
                    {
                        'jql': 'issuetype = %s '
                               'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND created >= %s AND created < %s AND priority = %s' % (
                                   "Oncall_线上Bug ", self.start_time, self.end_time, "P1"),
                    }
                )
            },
            "P2": {
                "count": 0,
                "url": self.join_url(
                    {
                        'jql': 'issuetype = %s '
                               'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND created >= %s AND created < %s AND priority = %s' % (
                                   "Oncall_线上Bug ", self.start_time, self.end_time, "P2"),
                    }
                )
            },
            "P3": {
                "count": 0,
                "url": self.join_url(
                    {
                        'jql': 'issuetype = %s '
                               'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND created >= %s AND created < %s AND priority = %s' % (
                                   "Oncall_线上Bug ", self.start_time, self.end_time, "P3"),
                    }
                )
            }
        }
        for issue in added_res["issues"]:
            key = issue["key"]
            priority = issue["fields"]["priority"]["name"]
            summary = issue["fields"]["summary"]
            try:
                resolution = issue["fields"]["resolution"]["name"]
            except TypeError:
                resolution = "未解决"
            try:
                assignee = issue["fields"]['assignee']['displayName']
            except TypeError:
                assignee = "未分配"

            try:
                classifications = ",".join(issue["fields"]["customfield_10505"])
            except:
                classifications = "其他"

            issue_url = "https://jira-software.mastergo.com/browse/%s" % key

            try:
                reason = issue["fields"]["customfield_10400"]
                if reason is None:
                    reason = "无"
            except:
                reason = "无"
            added_content.append(
                {
                    "key": key,
                    "priority": priority,
                    "resolution": resolution,
                    "summary": summary,
                    "assignee": assignee,
                    "issue_url": issue_url,
                    "reason": reason,
                    "classifications": classifications
                }
            )

            priority_data[priority]["count"] += 1

        # 存量
        logger.info("存量查询")
        total_query = {
            'jql': 'issuetype = %s '
                   'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                   'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                   'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                   'AND status in %s'
                   'ORDER BY priority ' % ("Oncall_线上Bug", OPEN_STATUS),
            'maxResults': 1000
        }

        total_res = self.get_jira_issue(total_query)
        totality_count = len(total_res["issues"])
        totality_url = self.join_url(total_query)
        total_priority_data = {
            "P0": {
                "count": 0,
                "url": self.join_url(
                    {
                        'jql': 'issuetype = %s '
                               'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND status in %s'
                               'AND priority = %s ' % ("Oncall_线上Bug", OPEN_STATUS, "P0"),
                    }
                )
            },
            "P1": {
                "count": 0,
                "url": self.join_url(
                    {
                        'jql': 'issuetype = %s '
                               'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND status in %s'
                               'AND priority = %s ' % ("Oncall_线上Bug", OPEN_STATUS, "P1"),
                    }
                )
            },
            "P2": {
                "count": 0,
                "url": self.join_url(
                    {
                        'jql': 'issuetype = %s '
                               'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND status in %s'
                               'AND priority = %s ' % ("Oncall_线上Bug", OPEN_STATUS, "P2"),
                    }
                )
            },
            "P3": {
                "count": 0,
                "url": self.join_url(
                    {
                        'jql': 'issuetype = %s '
                               'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND status in %s'
                               'AND priority = %s ' % ("Oncall_线上Bug", OPEN_STATUS, "P3"),
                    }
                )
            }
        }
        status_data = {
            "待处理": {
                "count": 0,
                "url": self.join_url(
                    {
                        'jql': 'issuetype = %s '
                               'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND status in %s' % ("Oncall_线上Bug", PENDING_STATUS)
                    }
                )
            },
            "处理中": {
                "count": 0,
                "url": self.join_url(
                    {
                        'jql': 'issuetype = %s '
                               'AND project not in (MG_Oncall, MasterGo需求池, "Jira Test") '
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND status in %s' % ("Oncall_线上Bug", PROCESSED_STATUS)
                    }
                )
            }
        }
        project_data = {}
        issues_list = total_res["issues"]
        for issue in issues_list:
            status = issue["fields"]["status"]["name"]
            priority = issue["fields"]["priority"]["name"]
            project = issue["fields"]["project"]["name"]

            if priority == "P4":
                continue
            total_priority_data[priority]["count"] += 1
            if status in PENDING_STATUS:
                status_data["待处理"]["count"] += 1
            elif status in PROCESSED_STATUS:
                status_data["处理中"]["count"] += 1
            else:
                pass

            if project not in project_data:
                project_data[project] = 1
            else:
                project_data[project] += 1
        project_data = sorted(project_data.items(), key=lambda x: x[1], reverse=True)

        content = [
            {
                "tag": "text",
                "text": "1. 昨日新增 总数: "
            },
            {
                "tag": "a",
                "text": str(added_totality),
                "href": added_totality_url
            },
        ]
        for d in priority_data:
            content += [
                {
                    "tag": "text",
                    "text": " | %s: " % d
                },
                {
                    "tag": "a",
                    "text": str(priority_data[d]["count"]),
                    "href": priority_data[d]["url"]
                }
            ]
        content += [
            {
                "tag": "text",
                "text": "\n"
            },
        ]

        for d in added_content:

            content += [
                {
                    "tag": "text",
                    "text": " -【%s】" % d["priority"]
                },
                {
                    "tag": "text",
                    "text": " -【%s】" % d["classifications"]
                },
                {
                    "tag": "text",
                    "text": " -【%s】- " % d["resolution"]
                },
                {
                    "tag": "a",
                    "text": d["key"],
                    "href": d["issue_url"]
                },
                {
                    "tag": "text",
                    "text": " - "
                },
            ]
            if d["assignee"] in self.mumbers_:
                open_id = self.mumbers_[d["assignee"]]
                content += [
                    {
                        "tag": "at",
                        "user_id": open_id,
                    }
                ]
            else:
                content += [
                    {
                        "tag": "text",
                        "text": "@%s" % d["assignee"],
                    }
                ]

            content += [
                {
                    "tag": "text",
                    "text": " - %s - 原因说明: %s \n" % (
                        d["summary"], d["reason"])
                }
            ]

        content += [
            {
                "tag": "text",
                "text": "\n2. 存量Oncall 总数: "
            },
            {
                "tag": "a",
                "text": str(totality_count),
                "href": totality_url
            },
            {
                "tag": "text",
                "text": "\n"
            }
        ]
        content += [
            {
                "tag": "text",
                "text": " - 优先级统计: "
            }
        ]
        for k in total_priority_data:
            content += [
                {
                    "tag": "text",
                    "text": " | %s: " % k
                },
                {
                    "tag": "a",
                    "text": str(total_priority_data[k]["count"]),
                    "href": total_priority_data[k]["url"]
                },
            ]
        content += [
            {
                "tag": "text",
                "text": "\n - 状态统计: "
            }
        ]
        for k in status_data:
            content += [
                {
                    "tag": "text",
                    "text": k
                },
                {
                    "tag": "a",
                    "text": str(status_data[k]["count"]),
                    "href": status_data[k]["url"]
                },
                {
                    "tag": "text",
                    "text": ", "
                }
            ]
        content += [
            {
                "tag": "text",
                "text": "\n"
            }
        ]

        project_str = ""
        for d in project_data:
            project_str += d[0] + ": " + str(d[1]) + ", "
        content += [
            {
                "tag": "text",
                "text": " - 经办JIRA工程统计: %s \n" % project_str
            }
        ]

        feishu_url = "https://open.feishu.cn/open-apis/bot/v2/hook/5c313404-067d-4c84-826d-5610b48e399e"
        data = {"msg_type": "post", "content": {"post": {"zh_cn": {
            "title": "用户反馈Oncall日报 - %s " % time.strftime("%Y-%m-%d", time.localtime()),
            "content": [content]}}}}
        print(json.dumps(content, ensure_ascii=False))
        res = requests.post(url=feishu_url, data=json.dumps(data), headers=HEADERS)
        logger.info("daily 发送完成！")

    def daily_overall_card(self):
        # 新增
        added_query = {
            'jql': 'issuetype = %s '
                   "AND project not in (MG_Oncall, MasterGo需求池, 'Jira Test') "
                   'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                   'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                   'AND created >= %s AND created < %s ORDER BY priority ' % ("Oncall_线上Bug ", self.start_time, self.end_time),
            'maxResults': 1000
        }
        added_res = get_jira_issue(added_query)
        added_totality = len(added_res["issues"])  # 新增数量
        added_totality_url = join_url(added_query)
        added_content = []
        priority_data = {
            "P0": {
                "count": 0,
                "url": join_url(
                    {
                        'jql': 'issuetype = %s '
                               "AND project not in (MG_Oncall, MasterGo需求池, 'Jira Test') "
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND created >= %s AND created < %s AND priority = %s' % (
                                   "Oncall_线上Bug ", self.start_time, self.end_time, "P0"),
                    }
                )
            },
            "P1": {
                "count": 0,
                "url": join_url(
                    {
                        'jql': 'issuetype = %s '
                               "AND project not in (MG_Oncall, MasterGo需求池, 'Jira Test') "
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND created >= %s AND created < %s AND priority = %s' % (
                                   "Oncall_线上Bug ", self.start_time, self.end_time, "P1"),
                    }
                )
            },
            "P2": {
                "count": 0,
                "url": join_url(
                    {
                        'jql': 'issuetype = %s '
                               "AND project not in (MG_Oncall, MasterGo需求池, 'Jira Test') "
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND created >= %s AND created < %s AND priority = %s' % (
                                   "Oncall_线上Bug ", self.start_time, self.end_time, "P2"),
                    }
                )
            },
            "P3": {
                "count": 0,
                "url": join_url(
                    {
                        'jql': 'issuetype = %s '
                               "AND project not in (MG_Oncall, MasterGo需求池, 'Jira Test') "
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND created >= %s AND created < %s AND priority = %s' % (
                                   "Oncall_线上Bug ", self.start_time, self.end_time, "P3"),
                    }
                )
            }
        }
        for issue in added_res["issues"]:
            key = issue["key"]
            priority = issue["fields"]["priority"]["name"]
            if priority == "P4":
                continue
            summary = issue["fields"]["summary"]
            try:
                resolution = issue["fields"]["resolution"]["name"]
            except TypeError:
                resolution = "未解决"
            try:
                assignee = issue["fields"]['assignee']['displayName']
            except TypeError:
                assignee = "未分配"

            try:
                classifications = ",".join(issue["fields"]["customfield_10505"])
            except:
                classifications = "其他"

            issue_url = "https://jira-software.mastergo.com/browse/%s" % key

            try:
                reason = issue["fields"]["customfield_10400"]
                if reason is None:
                    reason = ""
            except:
                reason = "其他"
            added_content.append(
                {
                    "key": key,
                    "priority": priority,
                    "resolution": resolution,
                    "summary": summary,
                    "assignee": assignee,
                    "issue_url": issue_url,
                    "reason": reason,
                    "classifications": classifications
                }
            )
            priority_data[priority]["count"] += 1

        # 存量
        total_query = {
            'jql': 'issuetype = %s '
                   "AND project not in (MG_Oncall, MasterGo需求池, 'Jira Test') "
                   'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                   'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                   'AND status in %s'
                   'ORDER BY priority ' % ("Oncall_线上Bug", OPEN_STATUS),
            'maxResults': 1000
        }

        total_res = get_jira_issue(total_query)
        totality_count = len(total_res["issues"])
        totality_url = join_url(total_query)
        total_priority_data = {
            "P0": {
                "count": 0,
                "url": join_url(
                    {
                        'jql': 'issuetype = %s '
                               "AND project not in (MG_Oncall, MasterGo需求池, 'Jira Test') "
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND status in %s'
                               'AND priority = %s ' % ("Oncall_线上Bug", OPEN_STATUS, "P0"),
                    }
                )
            },
            "P1": {
                "count": 0,
                "url": join_url(
                    {
                        'jql': 'issuetype = %s '
                               "AND project not in (MG_Oncall, MasterGo需求池, 'Jira Test') "
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND status in %s'
                               'AND priority = %s ' % ("Oncall_线上Bug", OPEN_STATUS, "P1"),
                    }
                )
            },
            "P2": {
                "count": 0,
                "url": join_url(
                    {
                        'jql': 'issuetype = %s '
                               "AND project not in (MG_Oncall, MasterGo需求池, 'Jira Test') "
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND status in %s'
                               'AND priority = %s ' % ("Oncall_线上Bug", OPEN_STATUS, "P2"),
                    }
                )
            },
            "P3": {
                "count": 0,
                "url": join_url(
                    {
                        'jql': 'issuetype = %s '
                               "AND project not in (MG_Oncall, MasterGo需求池, 'Jira Test') "
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND status in %s'
                               'AND priority = %s ' % ("Oncall_线上Bug", OPEN_STATUS, "P3"),
                    }
                )
            }
        }
        status_data = {
            "待处理": {
                "count": 0,
                "url": join_url(
                    {
                        'jql': 'issuetype = %s '
                               "AND project not in (MG_Oncall, MasterGo需求池, 'Jira Test') "
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND status in %s' % ("Oncall_线上Bug", PENDING_STATUS)
                    }
                )
            },
            "处理中": {
                "count": 0,
                "url": join_url(
                    {
                        'jql': 'issuetype = %s '
                               "AND project not in (MG_Oncall, MasterGo需求池, 'Jira Test') "
                               'AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) '
                               'AND project in (BEBA, BEBS, CSDK, CXR, CZ, EBP, FEI, KFPT, PERF, SJXT, SQ, SYHBS, ZC, ZHZHT, ZZ) '
                               'AND status in %s' % ("Oncall_线上Bug", PROCESSED_STATUS)
                    }
                )
            }
        }
        project_data = {}
        issues_list = total_res["issues"]
        for issue in issues_list:
            status = issue["fields"]["status"]["name"]
            priority = issue["fields"]["priority"]["name"]
            project = issue["fields"]["project"]["name"]

            if priority == "P4":
                continue
            total_priority_data[priority]["count"] += 1
            if status in PENDING_STATUS:
                status_data["待处理"]["count"] += 1
            elif status in PROCESSED_STATUS:
                status_data["处理中"]["count"] += 1
            else:
                pass

            if project not in project_data:
                project_data[project] = 1
            else:
                project_data[project] += 1
        project_data = sorted(project_data.items(), key=lambda x: x[1], reverse=True)

        # 填充card模版
        base_data = open(r'./common/feishu_card_base_json.json', 'r', encoding="utf-8").read()
        news = [
            str(added_totality),
            added_totality_url,
            str(priority_data["P0"]["count"]),
            priority_data["P0"]["url"],
            str(priority_data["P1"]["count"]),
            priority_data["P1"]["url"],
            str(priority_data["P2"]["count"]),
            priority_data["P2"]["url"],
            str(priority_data["P3"]["count"]),
            priority_data["P3"]["url"],
            str(totality_count),
            totality_url,
            str(total_priority_data["P0"]["count"]),
            total_priority_data["P0"]["url"],
            str(total_priority_data["P1"]["count"]),
            total_priority_data["P1"]["url"],
            str(total_priority_data["P2"]["count"]),
            total_priority_data["P2"]["url"],
            str(total_priority_data["P3"]["count"]),
            total_priority_data["P3"]["url"],
            str(status_data["待处理"]["count"]),
            status_data["待处理"]["url"],
            str(status_data["处理中"]["count"]),
            status_data["处理中"]["url"],
            str(project_data),
            time.strftime("%Y-%m-%d", time.localtime())
        ]
        olds = [
            "${totality_added}",
            "${totality_url_added}",
            "${P0_count_added}",
            "${P0_url_added}",
            "${P1_count_added}",
            "${P1_url_added}",
            "${P2_count_added}",
            "${P2_url_added}",
            "${P3_count_added}",
            "${P3_url_added}",
            "${totality_count_retention}",
            "${totality_url_retention}",
            "${P0_count_retention}",
            "${P0_url_retention}",
            "${P1_count_retention}",
            "${P1_url_retention}",
            "${P2_count_retention}",
            "${P2_url_retention}",
            "${P3_count_retention}",
            "${P3_url_retention}",
            "${pending_count}",
            "${pending_url}",
            "${processed_count}",
            "${processed_url}",
            "${distribution_of_project}",
            "${datetime}"
        ]
        new_base_data = replaceMulti(base_data, olds, news)

        interpolation_data_list = []
        for data in added_content:
            interpolation_data = open(r'./common/feishu_card_Interpolation_data.json', 'r', encoding="utf-8").read()
            try:
                open_id = "7085161767541702658"
            except:
                open_id = "7085161767541702658"
            news = [
                data["key"],
                data["priority"],
                data["resolution"],
                open_id,
                data["issue_url"],
                data["reason"],
                data["summary"],
                data["classifications"],
            ]
            olds = [
                "${jira_key}",
                "${priority}",
                "${resolve}",
                "${assigned}",
                "${jira_key_url}",
                "${reason}",
                "${title}",
                "${classification}",
            ]

            new_interpolation_data = replaceMulti(interpolation_data, olds, news)
            interpolation_data_list.append(new_interpolation_data)

        olds = ['{"issues":"issues"}']
        news = [",".join(interpolation_data_list[0:20])]
        new_base_data = replaceMulti(new_base_data, olds, news)

        feishu_url = "https://open.feishu.cn/open-apis/bot/v2/hook/5c313404-067d-4c84-826d-5610b48e399e"
        card = json.dumps(json.loads(new_base_data))
        body = json.dumps({"msg_type": "interactive", "card": card})
        res = requests.post(url=feishu_url, data=body, headers={
            "Accept": "application/json",
            "Content-Type": "application/json"
        })





logger.info('django-apscheduler start')
logger.info('djaxngo-apscheduler close db.connection')

if not is_connection_usable():
    connection.close()

# 实例化调度器
scheduler = BackgroundScheduler(timezone='Asia/Shanghai')
try:
    # 开启定时工作
    # 调度器使用DjangoJobStore()
    scheduler.add_jobstore(DjangoJobStore(), "default")


    @register_job(scheduler, 'cron', day_of_week='mon-fri', hour='9', minute='0', second='0', id='jira_bug_robot',
                  replace_existing=True)
    def jira_bug_robot():
        r = Robot()
        r.project_jira_robot()


    @register_job(scheduler, 'cron', day_of_week='mon-fri', hour='9', minute='30', second='0',
                  id='daily_overall_robot',
                  replace_existing=True)
    def daily_overall_robot():
        r = Robot()
        r.daily_overall()


    # 文件锁方式
    initscheduler(scheduler)

    # 常规方式
    # register_events(scheduler)
    # scheduler.start()

except Exception as e:
    print(e)
    scheduler.shutdown()
