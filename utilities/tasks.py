from __future__ import absolute_import

import datetime
import json
import logging
import os
from urllib.parse import urljoin

import requests
from celery import shared_task
from django.db.models import Q

from common.code_status import code_status
from common.jira_base_info import HEADERS, AUTH, JIRA_BASE_API
from common.log import setup_logger
from quality_platform_backend.settings import BASE_DIR
from utilities.models import JiraProject, JiraStatuSyncTask, JiraStatuSyncData, JiraData

CELERY_LOGPATH = os.path.join(BASE_DIR, 'utilities', 'celerylogs')


@shared_task
def test_sch():
    print(11)


@shared_task
def go_sync_task():
    chain = createJiraStatuSyncTask.s() | \
            fetch_common_project_duplicate_issues.s() | mod_common_project_duplicate_issues_close.s() | \
            fetch_MGOC_project_distribute_issues.s() | mod_MGOC_project_issues_close.s(mod_type_="1") | \
            fetch_MGOC_project_duplicate_issues.s() | mod_MGOC_project_issues_close.s(mod_type_="2") | \
            fetch_MGOC_project_closed_issues.s() | mod_MGOC_project_closed_issues_reopen.s()
    chain()


def get_link_issues(processed_key_list, key_dict, issue, ori_issue_can_be_close):
    """
    递归获取 link issue 并返回
    :param key: 父key
    :param key_dict: 记录信息dict
    :param issue: 需要遍历的issue
    :param ori_issue_can_be_close: 是否可以关闭
    :return:
    """

    origin_issue_key = key_dict["origin_issue"]  # 母问题，来自MGOC
    link_infos = []  # 记录所有link_issue的信息
    issuelinks = issue["fields"]['issuelinks']  # 读取该isuue的issuelinks字段
    for issuelink in issuelinks:
        link_info = {}  # 记录link_issue的信息
        inward_type = issuelink["type"]["inward"]  # link 类型
        outward_type = issuelink["type"]["outward"]  # link 类型
        if "outwardIssue" in issuelink:
            link_key = issuelink["outwardIssue"]["key"]

            if link_key == origin_issue_key:  # 判断链接的key是不是指向母问题
                continue
            if link_key in processed_key_list:  # 判断链接的key是不是指向父问题
                continue
            if key_dict["project"] != "mgoc":
                if "MGOC" in link_key:
                    continue
            processed_key_list.append(link_key)
            link_issue_status = issuelink["outwardIssue"]["fields"]["status"]["name"]  # 链接的 issue 状态
            if link_issue_status not in ("已分发", "关闭", "完成", "已解决(已上线)", "重复/不是问题", "已上线/已解决", "私有化已部署", "重复问题"):
                ori_issue_can_be_close = False
            link_info["key"] = link_key
            link_info["status"] = link_issue_status
            link_info["link_type"] = outward_type

            # 进入到该issue的link中
            self_url = issuelink["outwardIssue"]["self"]
            response = requests.request(
                "GET",
                self_url,
                headers=HEADERS,
                auth=AUTH
            )
            link_issue = json.loads(response.text)
            ori_issue_can_be_close, res = get_link_issues(processed_key_list, key_dict, link_issue,
                                                          ori_issue_can_be_close)
            link_info["link_issues"] = res
            link_infos.append(link_info)

        elif "inwardIssue" in issuelink:
            link_key = issuelink["inwardIssue"]["key"]
            if link_key == origin_issue_key:
                continue
            if link_key in processed_key_list:
                continue
            if key_dict["project"] != "mgoc":
                if "MGOC" in link_key:
                    continue
            processed_key_list.append(link_key)
            link_issue_status = issuelink["inwardIssue"]["fields"]["status"]["name"]
            if link_issue_status not in ("已分发", "关闭", "完成", "已解决(已上线)", "重复/不是问题", "已上线/已解决", "私有化已部署"):
                ori_issue_can_be_close = False
            link_info["key"] = link_key
            link_info["status"] = link_issue_status
            link_info["link_type"] = inward_type

            self_url = issuelink["inwardIssue"]["self"]
            response = requests.request(
                "GET",
                self_url,
                headers=HEADERS,
                auth=AUTH
            )
            link_issue = json.loads(response.text)
            ori_issue_can_be_close, res = get_link_issues(processed_key_list, key_dict, link_issue,
                                                          ori_issue_can_be_close)
            link_info["link_issues"] = res
            link_infos.append(link_info)

        else:
            print("no child")
            continue
    return ori_issue_can_be_close, link_infos


@shared_task
def createJiraStatuSyncTask():
    # 实例 logger
    logpath = os.path.join(CELERY_LOGPATH, "createJiraStatuSyncTask")
    loggername = setup_logger(logpath)
    logger = logging.getLogger(loggername)
    logger.info("createJiraStatuSyncTask")

    try:
        # 设置任务名，如果存在，后面 + temp_HMS
        task_name = "jira同步任务-%s" % str(datetime.date.today())
        tasks = JiraStatuSyncTask.objects.filter(sync_task=task_name)
        if tasks:
            task_name += "_temp_" + datetime.datetime.now().strftime('%H%M%S')
        logger.info('task_name: %s' % task_name)

        jiraStatuSyncTask = JiraStatuSyncTask()
        jiraStatuSyncTask.sync_task = task_name
        jiraStatuSyncTask.fetch_common_duplicated_status = "doing"
        jiraStatuSyncTask.common_duplicated_to_close_status = "doing"

        jiraStatuSyncTask.fetch_mgoc_distributed_status = "doing"
        jiraStatuSyncTask.mgoc_distributed_to_close_status = "doing"

        jiraStatuSyncTask.fetch_mgoc_duplicated_status = "doing"
        jiraStatuSyncTask.mgoc_duplicated_to_close_status = "doing"

        jiraStatuSyncTask.fetch_mgoc_closed_status = "doing"
        jiraStatuSyncTask.mgoc_closed_to_reopen_status = "doing"
        jiraStatuSyncTask.save()
        logger.info('task_name: %s, 创建成功' % task_name)
        content = code_status["0"]
        content["task_name"] = task_name
        content["data"] = "新建任务成功，task_name: %s" % task_name
        return content
    except Exception as e:
        logger.exception('同步任务创建失败,createJiraStatuSyncTask, %s' % str(e))
        content = code_status["1"]
        content["task_name"] = "err"
        content["data"] = "同步任务创建失败,createJiraStatuSyncTask, %s" % str(e)
        return content


# 第一步：常规项目重复问题
@shared_task(name="fetch_common_project_duplicate_issues")
def fetch_common_project_duplicate_issues(res):
    """
    获取 常规项目 中已分发的 重复issue 及其 link_issue
    :return: {mgoc_issue_key: "", link_issue_info: []}
    """
    # 判断
    task_name = res["task_name"]
    if res["code"] != 0:
        content = code_status["1"]
        content["task_name"] = "err"
        content["data"] = "task_name: %s, 同步任务创建失败, fetch_common_project_duplicate_issues" % task_name
        return content

    task = JiraStatuSyncTask.objects.get(sync_task=task_name)
    # 日志实例化
    logpath = os.path.join(CELERY_LOGPATH, "task_name:%s.fetchCommonDuplicate" % task_name)
    loggername = setup_logger(logpath)
    logger = logging.getLogger(loggername)

    try:
        projects = JiraProject.objects.all()
        jiraStatuSyncDataList = []
        for project in projects:
            if project.project_key == "MGOC":
                continue
            logger.info("project: %s is running ..." % project.project_key)
            url_path = 'search'
            query = {
                'jql': 'project = %s AND status = 重复问题 AND updated >= %s' % (project.project_key, "-1d"),
                'maxResults': 50
            }
            url = urljoin(JIRA_BASE_API, url_path)

            try:
                logger.info("开始请求 jira 数据")
                response = requests.request(
                    "GET",
                    url,
                    headers=HEADERS,
                    params=query,
                    auth=AUTH
                )
                if response.status_code == 200:
                    issues = json.loads(response.text)["issues"]
                    logger.info("获取数据成功, 请求url： %s" % response.url)
                else:
                    logger.exception("获取数据失败, %s, %s" % (response.status_code, response.text))
                    content = code_status["1"]
                    content["task_name"] = task_name
                    content["data"] = "获取数据失败, %s, %s" % (response.status_code, response.text)
                    task.fetch_common_duplicated_status = "err"
                    task.save()
                    return content

            except Exception as e:
                logger.exception("task_name: %s, jira 数据请求失败, 任务异常, msg：%s" % (task_name, str(e)))
                content = code_status["7"]
                content["task_name"] = task_name
                content["data"] = "task_name: %s, jira 数据请求失败, msg：%s" % (task_name, str(e))
                task.fetch_common_duplicated_status = "err"
                task.save()
                return content

            for issue in issues:
                key = issue["key"]
                logger.info("key: %s is runing ..." % key)
                ori_issue_can_be_close = True
                key_dict = {"origin_issue": key, "project": "common", "link_issues": {}}
                # 搜集关联 issue
                issue_can_be_close, link_issue_info = get_link_issues([key], key_dict, issue, ori_issue_can_be_close)
                # 记录数据
                jssd = JiraStatuSyncData()
                jssd.jira_key = key
                jssd.jira_url = "https://jira-software.mastergo.com/browse/%s" % key
                jssd.jira_status = "重复问题"
                jssd.mod_type = "0"
                jssd.project = project
                if issue_can_be_close:
                    logger.info("key: %s is ready close ..." % key)
                    jssd.transition_status = "ready"
                else:
                    jssd.transition_status = "unready"
                jssd.link_issue_infos = json.dumps(link_issue_info)
                jssd.task = task
                jiraStatuSyncDataList.append(jssd)
            logger.info("project: %s is done ..." % project.project_key)
        # 批量存储
        JiraStatuSyncData.objects.bulk_create(jiraStatuSyncDataList)
        task.fetch_common_duplicated_status = "done"
        task.save()
        logger.info("task_name: %s, 任务运行成功." % task_name)
        content = code_status["0"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务运行成功" % task_name
        return content
    except Exception as e:
        task.fetch_common_duplicated_status = "err"
        task.save()
        logger.exception("task_name: %s, 后台处理失败, 任务异常, msg：%s" % (task_name, str(e)))
        content = code_status["1"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务异常, msg：%s" % (task_name, str(e))
        return content


# 常规问题 关闭问题
@shared_task(name="mod_common_project_duplicate_issues_close")
def mod_common_project_duplicate_issues_close(fetch_common_res):
    """
    修改 常规项目 重复issue 的状态
    transitions id:281
    :return:
    """
    task_name = fetch_common_res["task_name"]
    if fetch_common_res["code"] != 0:
        if task_name != "err":
            task = JiraStatuSyncTask.objects.get(sync_task=task_name)
            task.mod_common_duplicated_to_close_status = "err"
            task.save()
            content = code_status["1"]
            content["task_name"] = task_name
            content["data"] = "task_name: %s, 同步任务创建失败, mod_common_project_duplicate_issues_close" % task_name
            return content
        content = code_status["1"]
        content["task_name"] = "err"
        content["data"] = "task_name: %s, 上级任务异常: fetch_common" % task_name
        return content

    task = JiraStatuSyncTask.objects.get(sync_task=task_name)
    # 实例 logger
    logpath = os.path.join(CELERY_LOGPATH, "task_name%s.modCommonDuplicate" % task_name)
    loggername = setup_logger(logpath)
    logger = logging.getLogger(loggername)

    try:
        issues = JiraStatuSyncData.objects.filter(
            Q(task=task) & Q(mod_type="0") & (Q(transition_status="ready") | Q(transition_status="err")))
        if not issues:
            content = code_status["0"]
            content["task_name"] = task_name
            content["data"] = "无数据可进行转换, task_name: %s" % task_name
            logger.info("无数据可进行转换, task_name: %s" % task_name)
            task.mod_common_duplicated_to_close_status = "done"
            task.save()
            return content
    except JiraStatuSyncData.DoesNotExist:
        content = code_status["6"]
        content["task_name"] = task_name
        content["data"] = "JiraStatuSyncData Not Found, task_name: %s" % task_name
        logger.exception("JiraStatuSyncData Not Found, task_name: %s" % task_name)
        task.mod_common_duplicated_to_close_status = "err"
        task.save()
        return content

    try:
        for issue in issues:
            logger.info("key: %s, 进入转换流程" % issue.jira_key)
            url_path = 'issue/%s/transitions' % issue.jira_key
            url = urljoin(JIRA_BASE_API, url_path)
            payload = json.dumps({
                "transition": {
                    "id": "281"
                }
            })
            try:
                logger.info("开始请求 jira api")
                response = requests.request(
                    "POST",
                    url,
                    data=payload,
                    headers=HEADERS,
                    auth=AUTH
                )
                if response.status_code == 204:
                    issue.transition_status = "done"
                    logger.info("数据转换成功, jira issue: %s, 请求url： %s" % (issue.jira_key, response.url))
                else:
                    issue.transition_status = "err"
                    logger.exception(
                        "数据转换失败, jira issue: %s, %s, %s" % (issue.jira_key, response.status_code, response.text))
            except Exception as e:
                issue.transition_status = "err"
                logger.exception(
                    "数据转换失败, jira issue: %s, %s" % (issue.jira_key, str(e)))
        JiraStatuSyncData.objects.bulk_update(issues, ['transition_status'])
        task.mod_common_duplicated_to_close_status = "done"
        task.save()
        logger.info("task_name: %s 运行结束，" % task_name)
        content = code_status["0"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务运行结束" % task_name
        return content
    except Exception as e:
        task.mod_common_duplicated_to_close_status = "err"
        task.save()
        logger.info("task_name: %s 运行结束，出现异常情况： %s，" % (task_name, str(e)))
        content = code_status["1"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务异常, msg：%s" % (str(task_name), str(e))
        return content


# 第二步：MGOC 分发任务
@shared_task(name="fetch_MGOC_distribute_issues")
def fetch_MGOC_project_distribute_issues(mod_common_res):
    """
    获取 MGOC 中已分发的 issue 及其 link_issue
    :return: {mgoc_issue_key: "", link_issue_info: []}
    """
    task_name = mod_common_res["task_name"]
    if mod_common_res["code"] != 0:
        if task_name != "err":
            task = JiraStatuSyncTask.objects.get(sync_task=task_name)
            task.fetch_mgoc_distributed_status = "err"
            task.save()
            content = code_status["1"]
            content["task_name"] = task_name
            content["data"] = "task_name: %s, 上级任务异常: mod_common" % task_name
            return content
        content = code_status["1"]
        content["task_name"] = "err"
        content["data"] = "task_name: %s, 任务未创建" % task_name
        return content

    task = JiraStatuSyncTask.objects.get(sync_task=task_name)
    # 实例 logger
    logpath = os.path.join(CELERY_LOGPATH, "task_name%s.fetchMgocDistribute" % task_name)
    loggername = setup_logger(logpath)
    logger = logging.getLogger(loggername)

    try:
        project = JiraProject.objects.get(project_key="MGOC")
        url_path = 'search'
        query = {
            'jql': 'project = %s AND status = 已分发  AND updated >= %s' % (project.project_key, "-1d"),
            'maxResults': 50
        }
        url = urljoin(JIRA_BASE_API, url_path)

        try:
            logger.info("开始请求 jira 数据")
            response = requests.request(
                "GET",
                url,
                headers=HEADERS,
                params=query,
                auth=AUTH
            )
            if response.status_code == 200:
                issues = json.loads(response.text)["issues"]
                logger.info("获取数据成功, 请求url： %s" % response.url)
            else:
                logger.exception("获取数据失败, %s, %s" % (response.status_code, response.text))
                content = code_status["1"]
                content["task_name"] = task_name
                content["data"] = "获取数据失败, %s, %s" % (response.status_code, response.text)
                task.fetch_mgoc_distributed_status = "err"
                task.save()
                return content
        except Exception as e:
            logger.exception("task_name: %s, jira 数据请求失败, 任务异常, msg：%s" % (task_name, str(e)))
            content = code_status["7"]
            content["task_name"] = task_name
            content["data"] = "task_name: %s, jira 数据请求失败, msg：%s" % (task_name, str(e))
            task.fetch_mgoc_distributed_status = "err"
            task.save()
            return content

        jiraStatuSyncDataList = []
        for issue in issues:
            key = issue["key"]
            logger.info("key: %s is runing ..." % key)
            ori_issue_can_be_close = True
            key_dict = {"origin_issue": key, "project": "mgoc", "link_issues": {}}
            issue_can_be_close, link_issue_info = get_link_issues([key], key_dict, issue, ori_issue_can_be_close)
            jssd = JiraStatuSyncData()
            jssd.jira_key = key
            jssd.jira_url = "https://jira-software.mastergo.com/browse/%s" % key
            jssd.jira_status = "已分发"
            jssd.mod_type = "1"
            jssd.project = project
            if issue_can_be_close:
                logger.info("key: %s is ready close ..." % key)
                jssd.transition_status = "ready"
            else:
                jssd.transition_status = "unready"
            jssd.link_issue_infos = json.dumps(link_issue_info)
            jssd.task = task
            jiraStatuSyncDataList.append(jssd)
        JiraStatuSyncData.objects.bulk_create(jiraStatuSyncDataList)
        task.fetch_mgoc_distributed_status = "done"
        task.save()
        logger.info("task_name: %s, 任务运行成功." % task_name)
        content = code_status["0"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务运行成功" % task_name
        return content
    except Exception as e:
        task.fetch_mgoc_distributed_status = "err"
        task.save()
        logger.exception("task_name: %s, 后台处理失败, 任务异常, msg：%s" % (task_name, str(e)))
        content = code_status["1"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务异常, msg：%s" % (task_name, str(e))
        return content


# 第三步：MGOC 重复问题
@shared_task(name="fetch_MGOC_project_duplicate_issues")
def fetch_MGOC_project_duplicate_issues(res):
    """
    获取 MGOC 中已分发的 重复issue 及其 link_issue
    :return: {mgoc_issue_key: "", link_issue_info: []}
    """
    task_name = res["task_name"]
    if res["code"] != 0:
        if task_name != "err":
            task = JiraStatuSyncTask.objects.get(sync_task=task_name)
            task.fetch_mgoc_duplicated_status = "err"
            task.save()
            content = code_status["1"]
            content["task_name"] = task_name
            content["data"] = "task_name: %s, 上级任务异常: mod_mgoc_distribute" % task_name
            return content
        content = code_status["1"]
        content["task_name"] = "err"
        content["data"] = "task_name: %s, 任务未创建" % task_name
        return content

    task = JiraStatuSyncTask.objects.get(sync_task=task_name)
    # 实例 logger
    logpath = os.path.join(CELERY_LOGPATH, "task_name%s.fetchMgocduplicate" % task_name)
    loggername = setup_logger(logpath)
    logger = logging.getLogger(loggername)

    try:
        project = JiraProject.objects.get(project_key="MGOC")
        url_path = 'search'
        query = {
            'jql': 'project = %s AND status = 重复问题  AND updated >= %s' % (project.project_key, "-1d"),
            'maxResults': 50
        }
        url = urljoin(JIRA_BASE_API, url_path)

        try:
            logger.info("开始请求 jira 数据")
            response = requests.request(
                "GET",
                url,
                headers=HEADERS,
                params=query,
                auth=AUTH
            )
            if response.status_code == 200:
                issues = json.loads(response.text)["issues"]
                logger.info("获取数据成功, 请求url： %s" % response.url)
            else:
                logger.info("获取数据失败, %s, %s" % (response.status_code, response.text))
                content = code_status["1"]
                content["task_name"] = task_name
                content["data"] = "获取数据失败, %s, %s" % (response.status_code, response.text)
                task.fetch_mgoc_duplicated_status = "err"
                return content
        except Exception as e:
            logger.exception("task_name: %s, jira 数据请求失败, 任务异常, msg：%s" % (task_name, str(e)))
            content = code_status["7"]
            content["task_name"] = task_name
            content["data"] = "task_name: %s, jira 数据请求失败, msg：%s" % (task_name, str(e))
            task.fetch_mgoc_duplicated_status = "err"
            return content

        jiraStatuSyncDataList = []
        for issue in issues:
            key = issue["key"]
            logger.info("key: %s is runing ..." % key)
            ori_issue_can_be_close = True
            key_dict = {"origin_issue": key, "project": "mgoc", "link_issues": {}}
            issue_can_be_close, link_issue_info = get_link_issues([key], key_dict, issue, ori_issue_can_be_close)
            jssd = JiraStatuSyncData()
            jssd.jira_key = key
            jssd.jira_url = "https://jira-software.mastergo.com/browse/%s" % key
            jssd.jira_status = "重复问题"
            jssd.mod_type = "2"
            jssd.project = project
            if issue_can_be_close:
                logger.info("key: %s is ready close ..." % key)
                jssd.transition_status = "ready"
            else:
                jssd.transition_status = "unready"
            jssd.link_issue_infos = json.dumps(link_issue_info)
            jssd.task = task
            jiraStatuSyncDataList.append(jssd)
        JiraStatuSyncData.objects.bulk_create(jiraStatuSyncDataList)
        task.fetch_mgoc_duplicated_status = "done"
        task.save()
        logger.info("task_name: %s, 任务运行成功." % task_name)
        content = code_status["0"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务运行成功" % task_name
        return content
    except Exception as e:
        logger.exception("task_name: %s, 后台处理失败, 任务异常, msg：%s" % (task_name, str(e)))
        content = code_status["1"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务异常, msg：%s" % (task_name, str(e))
        task.fetch_mgoc_duplicated_status = "err"
        task.save()
        return content


# MGOC 关闭问题
@shared_task(name="mod_MGOC_issues_close")
def mod_MGOC_project_issues_close(res, mod_type_="1"):
    """
    修改 mgoc 已经分发/重复 issue 的状态
    transitions id:71
    :return:
    """
    task_name = res["task_name"]
    if res["code"] != 0:
        if task_name != "err":
            task = JiraStatuSyncTask.objects.get(sync_task=task_name)
            task.fetch_mgoc_distributed_status = "err"
            task.save()
            content = code_status["1"]
            content["task_name"] = task_name
            if mod_type_ == "1":
                content["data"] = "task_name: %s, 上级任务异常: fetch_distribute" % task_name
            else:
                content["data"] = "task_name: %s, 上级任务异常: fetch_duplicate" % task_name
            return content
        content = code_status["1"]
        content["task_name"] = "err"
        content["data"] = "task_name: %s, 任务未创建" % task_name
        return content

    task = JiraStatuSyncTask.objects.get(sync_task=task_name)
    # 实例 logger
    logpath = os.path.join(CELERY_LOGPATH, "task_name%s.modMgoc_%s" % (task_name, mod_type_))
    loggername = setup_logger(logpath)
    logger = logging.getLogger(loggername)

    try:
        issues = JiraStatuSyncData.objects.filter(
            Q(task=task) & Q(mod_type=mod_type_) & (Q(transition_status="ready") | Q(transition_status="err")))
        if not issues:
            content = code_status["0"]
            content["task_name"] = task_name
            content["data"] = "无数据可进行转换, task_name: %s" % task_name
            logger.info("无数据可进行转换, task_name: %s" % task_name)
            if mod_type_ == "1":
                task.mod_mgoc_distributed_to_close_status = "done"
            if mod_type_ == "2":
                task.mod_mgoc_duplicated_to_close_status = "done"
            task.save()
            return content
    except JiraStatuSyncData.DoesNotExist:
        content = code_status["6"]
        content["task_name"] = task_name
        content["data"] = "JiraStatuSyncData Not Found, task_name: %s" % task_name
        return content

    try:
        for issue in issues:
            logger.info("key: %s, 进入转换流程" % issue.jira_key)
            url_path = 'issue/%s/transitions' % issue.jira_key
            url = urljoin(JIRA_BASE_API, url_path)
            payload = json.dumps({
                "transition": {
                    "id": "71"
                }
            })
            try:
                response = requests.request(
                    "POST",
                    url,
                    data=payload,
                    headers=HEADERS,
                    auth=AUTH
                )
                if response.status_code == 204:
                    issue.transition_status = "done"
                    logger.info("数据转换成功, jira issue: %s, 请求url： %s" % (issue.jira_key, response.url))
                else:
                    issue.transition_status = "err"
                    logger.exception(
                        "数据转换失败, jira issue: %s, %s, %s" % (issue.jira_key, response.status_code, response.text))
            except Exception as e:
                issue.transition_status = "err"
                logger.exception(
                    "数据转换失败, jira issue: %s, %s" % (issue.jira_key, str(e)))
        JiraStatuSyncData.objects.bulk_update(issues, ['transition_status'])
        if mod_type_ == "1":
            task.mod_mgoc_distributed_to_close_status = "done"
        if mod_type_ == "2":
            task.mod_mgoc_duplicated_to_close_status = "done"
        task.save()
        logger.info("task_name: %s 运行结束，" % task_name)
        content = code_status["0"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务运行结束" % task_name
        return content

    except Exception as e:
        if mod_type_ == "1":
            task.mod_mgoc_distributed_to_close_status = "err"
        if mod_type_ == "2":
            task.mod_mgoc_duplicated_to_close_status = "err"
        task.save()
        logger.info("task_name: %s 运行结束，出现异常情况： %s，" % (task_name, str(e)))
        content = code_status["1"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务异常, msg：%s" % (task_name, str(e))
        return content


# 第四步：MOOC 关闭问题
@shared_task(name="fetch_MGOC_closed_issues")
def fetch_MGOC_project_closed_issues(res):
    """
    获取 MGOC 中已分发的 issue 及其 link_issue
    :return: {mgoc_issue_key: "", link_issue_info: []}
    """
    task_name = res["task_name"]
    if res["code"] != 0:
        if task_name != "err":
            task = JiraStatuSyncTask.objects.get(sync_task=task_name)
            task.fetch_mgoc_closed_status = "err"
            task.save()
            content = code_status["1"]
            content["task_name"] = task_name
            content["data"] = "task_name: %s, 上级任务异常: mod_MGOC" % task_name
            return content
        content = code_status["1"]
        content["task_name"] = "err"
        content["data"] = "task_name: %s, 任务未创建" % task_name
        return content

    task = JiraStatuSyncTask.objects.get(sync_task=task_name)
    # 实例 logger
    logpath = os.path.join(CELERY_LOGPATH, "task_name%s.fetchMgocClosed" % task_name)
    loggername = setup_logger(logpath)
    logger = logging.getLogger(loggername)

    try:
        project = JiraProject.objects.get(project_key="MGOC")
        url_path = 'search'
        query = {
            'jql': 'project = %s AND status = 关闭  AND updated >= %s' % (project.project_key, "-1d"),
            'maxResults': 50
        }
        url = urljoin(JIRA_BASE_API, url_path)

        try:
            logger.info("开始请求 jira 数据")
            response = requests.request(
                "GET",
                url,
                headers=HEADERS,
                params=query,
                auth=AUTH
            )
            if response.status_code == 200:
                issues = json.loads(response.text)["issues"]
                logger.info("获取数据成功, 请求url： %s" % response.url)
            else:
                logger.info("获取数据失败, %s, %s" % (response.status_code, response.text))
                content = code_status["1"]
                content["task_name"] = task_name
                content["data"] = "获取数据失败, %s, %s" % (response.status_code, response.text)
                task.fetch_mgoc_closed_status = "err"
                task.save()
                return content
        except Exception as e:
            logger.exception("task_name: %s, jira 数据请求失败, 任务异常, msg：%s" % (task_name, str(e)))
            content = code_status["7"]
            content["task_name"] = task_name
            content["data"] = "task_name: %s, jira 数据请求失败, msg：%s" % (task_name, str(e))
            task.fetch_mgoc_closed_status = "err"
            task.save()
            return content

        jiraStatuSyncDataList = []
        for issue in issues:
            key = issue["key"]
            logger.info("key: %s is runing ..." % key)
            ori_issue_can_be_close = True
            key_dict = {"origin_issue": key, "project": "mgoc", "link_issues": {}}
            ori_issue_can_be_close, link_issue_info = get_link_issues([key], key_dict, issue,
                                                                      ori_issue_can_be_close)
            jssd = JiraStatuSyncData()
            jssd.jira_key = key
            jssd.jira_url = "https://jira-software.mastergo.com/browse/%s" % key
            jssd.jira_status = "已关闭"
            jssd.mod_type = "3"
            jssd.project = project
            if not ori_issue_can_be_close:
                logger.info("key: %s is ready reopen ..." % key)
                jssd.transition_status = "ready"
            else:
                jssd.transition_status = "unready"
            jssd.link_issue_infos = json.dumps(link_issue_info)
            jssd.task = task
            jiraStatuSyncDataList.append(jssd)
        JiraStatuSyncData.objects.bulk_create(jiraStatuSyncDataList)
        task.fetch_mgoc_closed_status = "done"
        task.save()
        logger.info("task_name: %s, 任务运行成功." % task_name)
        content = code_status["0"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务运行成功" % task_name
        return content
    except Exception as e:
        task.fetch_mgoc_closed_status = "err"
        task.save()
        logger.exception("task_name: %s, 后台处理失败, 任务异常, msg：%s" % (task_name, str(e)))
        content = code_status["1"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务异常, msg：%s" % (task_name, str(e))
        return content


@shared_task(name="mod_MGOC_closed_issues_reopen")
def mod_MGOC_project_closed_issues_reopen(res):
    """
        修改 mgoc 已经关闭 issue 的状态
        transitions id:111
        :return:
    """
    task_name = res["task_name"]
    if res["code"] != 0:
        if task_name != "err":
            task = JiraStatuSyncTask.objects.get(sync_task=task_name)
            task.mod_common_duplicated_to_close_status = "err"
            task.save()
            content = code_status["1"]
            content["task_name"] = task_name
            content["data"] = "task_name: %s, 上级任务异常: fetch_common" % task_name
            return content
        content = code_status["1"]
        content["task_name"] = "err"
        content["data"] = "task_name: %s, 任务未创建" % task_name
        return content

    task = JiraStatuSyncTask.objects.get(sync_task=task_name)
    # 实例 logger
    logpath = os.path.join(CELERY_LOGPATH, "task_name%s.modMgocClosed" % task_name)
    loggername = setup_logger(logpath)
    logger = logging.getLogger(loggername)
    try:
        issues = JiraStatuSyncData.objects.filter(
            Q(task=task) & Q(mod_type="3") & (Q(transition_status="ready") | Q(transition_status="err")))
        if not issues:
            content = code_status["0"]
            content["task_name"] = task_name
            content["data"] = "无数据可进行转换, task_name: %s" % task_name
            logger.info("无数据可进行转换, task_name: %s" % task_name)
            task.mod_mgoc_closed_to_reopen_status = "done"
            task.save()
            return content
    except JiraStatuSyncData.DoesNotExist:
        content = code_status["6"]
        content["task_name"] = task_name
        content["data"] = "JiraStatuSyncData Not Found, task_name: %s" % task_name
        return content

    try:
        for issue in issues:
            logger.info("key: %s, 进入转换流程" % issue.jira_key)
            url_path = 'issue/%s/transitions' % issue.jira_key
            url = urljoin(JIRA_BASE_API, url_path)
            payload = json.dumps({
                "transition": {
                    "id": "111"
                }
            })
            try:
                logger.info("开始请求 jira api")
                response = requests.request(
                    "POST",
                    url,
                    data=payload,
                    headers=HEADERS,
                    auth=AUTH
                )
                if response.status_code == 204:
                    issue.transition_status = "done"
                    logger.info("数据转换成功, jira issue: %s, 请求url： %s" % (issue.jira_key, response.url))
                else:
                    issue.transition_status = "err"
                    task.mod_mgoc_closed_to_reopen_status = "doing"
                    logger.exception(
                        "数据转换失败, jira issue: %s, %s, %s" % (issue.jira_key, response.status_code, response.text))
            except Exception as e:
                issue.transition_status = "err"
                task.mod_mgoc_closed_to_reopen_status = "doing"
                logger.exception(
                    "数据转换失败, jira issue: %s, %s" % (issue.jira_key, str(e)))
        JiraStatuSyncData.objects.bulk_update(issues, ['transition_status'])
        task.mod_mgoc_closed_to_reopen_status = "done"
        task.save()
        logger.info("task_name: %s 运行结束，" % task_name)
        content = code_status["0"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务运行结束" % task_name
        return content
    except Exception as e:
        task.mod_mgoc_closed_to_reopen_status = "err"
        task.save()
        logger.info("task_name: %s 运行结束，出现异常情况： %s，" % (task_name, str(e)))
        content = code_status["1"]
        content["task_name"] = task_name
        content["data"] = "task_name: %s, 任务异常, msg：%s" % (task_name, str(e))
        return content


@shared_task(name="send_msg")
def send_msg(args, webhook, title, content):
    data = {"msg_type": "post", "content": {"post": {"zh_cn": {
        "title": title,
        "content": [
            [{"tag": "text", "text": content}]
        ]}}}}
    requests.post(url=webhook, data=json.dumps(data), headers=HEADERS)


@shared_task
def count_jira_data():
    def get_jira_issue(query):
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

    jds: dict[str, dict[str, int or dict[str, int]]] = {}

    p0_query = {"jql": 'project not in (MG_Oncall, MasterGo需求池, "Jira Test") AND type in (Oncall_线上Bug, 内测缺陷) AND type = Oncall_线上Bug AND issueLinkType = clones AND priority in (P0) AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) AND bugtype not in (需求问题, 配置问题, 部署问题, 私有化版本问题, 私有化运维问题) AND created >= 2023-04-01'}
    p0 = get_jira_issue(p0_query)

    # 统计p0级的bug
    for issue in p0["issues"]:
        jds.setdefault(issue["fields"]["project"]["id"], {})
        jds[issue["fields"]["project"]["id"]].setdefault("p0", 0)
        jds[issue["fields"]["project"]["id"]]["p0"] += 1

    p1_query = {"jql": 'project not in (MG_Oncall, MasterGo需求池, "Jira Test") AND type in (Oncall_线上Bug, 内测缺陷) AND type = Oncall_线上Bug AND issueLinkType = clones AND priority in (P1) AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) AND bugtype not in (需求问题, 配置问题, 部署问题, 私有化版本问题, 私有化运维问题) AND created >= 2023-04-01'}
    p1 = get_jira_issue(p1_query)

    # 统计p1级的bug
    for issue in p1["issues"]:
        jds.setdefault(issue["fields"]["project"]["id"], {})
        jds[issue["fields"]["project"]["id"]].setdefault("p1", 0)
        jds[issue["fields"]["project"]["id"]]["p1"] += 1

    auto_query = {"jql": 'project not in (MG_Oncall, MasterGo需求池, "Jira Test") AND type in (Oncall_线上Bug, 内测缺陷) AND (type = 内测缺陷 OR type = Oncall_线上Bug AND issueLinkType != clones) AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) AND bugtype not in (需求问题, 配置问题, 部署问题, 私有化版本问题, 私有化运维问题) AND created >= 2023-04-01 AND 发现渠道 = 自动化'}
    auto = get_jira_issue(auto_query)

    # 统计自动化发现的bug
    for issue in auto["issues"]:
        jds.setdefault(issue["fields"]["project"]["id"], {})
        jds[issue["fields"]["project"]["id"]].setdefault("auto_bug", 0)
        jds[issue["fields"]["project"]["id"]]["auto_bug"] += 1

    inside_oncall_query = {
        "jql": 'project not in (MG_Oncall, MasterGo需求池, "Jira Test") AND type in (Oncall_线上Bug) AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) AND bugtype not in (需求问题, 配置问题, 部署问题, 私有化版本问题, 私有化运维问题) AND created >= 2023-04-01 AND (type = 内测缺陷 OR type = Oncall_线上Bug AND issueLinkType != clones)'}
    inside_oncall = get_jira_issue(inside_oncall_query)

    # 统计内部oncall的bug
    for issue in inside_oncall["issues"]:
        jds.setdefault(issue["fields"]["project"]["id"], {"进入开发": 0, "等待处理": 0, "已解决(已上线)": 0, "All": 0, "预发布验证": 0})
        jds[issue["fields"]["project"]["id"]].setdefault("inside_oncall", {})
        jds[issue["fields"]["project"]["id"]]["inside_oncall"].setdefault(issue["fields"]["status"]["name"], 0)
        jds[issue["fields"]["project"]["id"]]["inside_oncall"][issue["fields"]["status"]["name"]] += 1

    inside_test_query = {
        "jql": 'project not in (MG_Oncall, MasterGo需求池, "Jira Test") AND type in (内测缺陷) AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) AND bugtype not in (需求问题, 配置问题, 部署问题, 私有化版本问题, 私有化运维问题) AND created >= 2023-04-01 AND (type = 内测缺陷 OR type = Oncall_线上Bug AND issueLinkType != clones)'}
    inside_test = get_jira_issue(inside_test_query)

    # 统计内部测试出的bug
    for issue in inside_test["issues"]:
        jds.setdefault(issue["fields"]["project"]["id"], {"进入开发": 0, "等待处理": 0, "已解决(已上线)": 0, "All": 0, "预发布验证": 0})
        jds[issue["fields"]["project"]["id"]].setdefault("inside_test", {})
        jds[issue["fields"]["project"]["id"]]["inside_test"].setdefault(issue["fields"]["status"]["name"], 0)
        jds[issue["fields"]["project"]["id"]]["inside_test"][issue["fields"]["status"]["name"]] += 1

    outside_oncall_query = {
        "jql": 'project not in (MG_Oncall, MasterGo需求池, "Jira Test") AND type in (Oncall_线上Bug, 内测缺陷) AND (resolution not in (被否决, 重复提交) OR resolution = Unresolved) AND bugtype not in (需求问题, 配置问题, 部署问题, 私有化版本问题, 私有化运维问题) AND created >= 2023-04-01 AND type = Oncall_线上Bug AND issueLinkType = clones'}
    outside_oncall = get_jira_issue(outside_oncall_query)

    # 统计外部oncall的bug
    for issue in outside_oncall["issues"]:
        jds.setdefault(issue["fields"]["project"]["id"], {"进入开发": 0, "等待处理": 0, "已解决(已上线)": 0, "All": 0, "预发布验证": 0})
        jds[issue["fields"]["project"]["id"]].setdefault("outside_oncall", {})
        jds[issue["fields"]["project"]["id"]]["outside_oncall"].setdefault(issue["fields"]["status"]["name"], 0)
        jds[issue["fields"]["project"]["id"]]["outside_oncall"][issue["fields"]["status"]["name"]] += 1

    all_project = JiraData()
    all_project.project_id = "all"

    all_inside_oncall_bug: dict[str, int] = {"进入开发": 0, "等待处理": 0, "已解决(已上线)": 0, "All": 0, "预发布验证": 0}
    all_inside_test_bug: dict[str, int] = {"进入开发": 0, "等待处理": 0, "已解决(已上线)": 0, "All": 0, "预发布验证": 0}
    all_outside_oncall_bug: dict[str, int] = {"进入开发": 0, "等待处理": 0, "已解决(已上线)": 0, "All": 0, "预发布验证": 0}

    jd_list: list[JiraData] = []
    for (pid, jdi) in jds.items():
        print(jdi)
        jd = JiraData()
        jd.project_id = pid
        jd.p0_bug = jdi.get("p0", 0)
        jd.p1_bug = jdi.get("p1", 0)
        jd.auto_bug = jdi.get("auto_bug", 0)

        if jdi.get("inside_oncall") is not None:
            v = jdi.get("inside_oncall")
            v["All"] = sum(v.values())
            jd.inside_oncall_bug = json.dumps(v, ensure_ascii=False)

            for k, v in v.items():
                all_inside_oncall_bug[k] += v

        if jdi.get("inside_test") is not None:
            v = jdi.get("inside_test")
            v["All"] = sum(v.values())
            jd.inside_test_bug = json.dumps(v, ensure_ascii=False)

            for k, v in v.items():
                all_inside_test_bug[k] += v

        if jdi.get("outside_oncall") is not None:
            v = jdi.get("outside_oncall")
            v["All"] = sum(v.values())
            jd.outside_oncall_bug = json.dumps(v, ensure_ascii=False)

            for k, v in v.items():
                all_outside_oncall_bug[k] += v

        all_project.p0_bug += jd.p0_bug
        all_project.p1_bug += jd.p1_bug
        all_project.auto_bug = jd.auto_bug

        jd_list.append(jd)

    all_project.inside_oncall_bug = json.dumps(all_inside_oncall_bug, ensure_ascii=False)
    all_project.inside_test_bug = json.dumps(all_inside_test_bug, ensure_ascii=False)
    all_project.outside_oncall_bug = json.dumps(all_outside_oncall_bug, ensure_ascii=False)
    jd_list.append(all_project)

    JiraData.objects.bulk_create(jd_list)
