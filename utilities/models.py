import datetime

from django.db import models


# 测试设备
class TestDevice(models.Model):
    DEVICE_TYPE = (
        ("0", "电脑"),
        ("1", "手机"),
        ("2", "平板"),
        ("3", "其他")
    )

    OS_TYPE = (
        ("0", "Win"),
        ("1", "Mac-intel"),
        ("2", "Mac-os"),
        ("3", "Android"),
        ("4", "IOS"),
        ("5", "Harmony OS")
    )

    MEMORY = (
        ("0", "4g"),
        ("1", "6g"),
        ("2", "8g"),
        ("3", "12g"),
        ("4", "16g"),
        ("5", "32g")
    )

    device_model = models.CharField(max_length=255, verbose_name="型号")
    device_type = models.CharField(max_length=10, choices=DEVICE_TYPE, null=False, default="1", verbose_name="设备类型")
    os_type = models.CharField(max_length=10, choices=OS_TYPE, null=False, default="3", verbose_name="系统类型")
    os_version = models.CharField(max_length=255, verbose_name="系统版本")
    android_version = models.CharField(max_length=255, verbose_name="安卓版本")
    ios_version = models.CharField(max_length=255, verbose_name="ios版本")
    harmony_version = models.CharField(max_length=255, verbose_name="鸿蒙版本")
    memory = models.CharField(max_length=10, choices=MEMORY, null=False, default="3", verbose_name="内存大小")
    brand = models.CharField(max_length=255, verbose_name="品牌")
    release_date = models.DateField(auto_now=True, null=True, verbose_name="发布日期")
    holder = models.CharField(max_length=255, verbose_name="持有人")


# jira 项目
class JiraProject(models.Model):
    project_id = models.CharField(max_length=255, null=False, default="", verbose_name="项目id")
    project_key = models.CharField(max_length=255, null=False, default="", verbose_name="项目key")
    project_name = models.CharField(max_length=255, null=False, default="", verbose_name="项目名称")


class JiraData(models.Model):
    project_id = models.CharField(max_length=255, null=False, default="", verbose_name="项目id")
    create_time = models.DateTimeField(auto_now=True)
    is_delete = models.IntegerField(default=0, verbose_name="是否删除，0未删除，1已删除")
    p0_bug = models.IntegerField(default=0, verbose_name="P0的bug数量")
    p1_bug = models.IntegerField(default=0, verbose_name="P1的bug数量")
    auto_bug = models.IntegerField(default=0, verbose_name="自动化发现的bug数量")
    inside_oncall_bug = models.CharField(max_length=512, verbose_name="内部发现的线上Oncall有效Bug，json字符串")
    inside_test_bug = models.CharField(max_length=512, verbose_name="内部发现的内测有效Bug，json字符串")
    outside_oncall_bug = models.CharField(max_length=512, verbose_name="外部发现的线上Oncall有效Bug，json字符串")


# bug 通知机器人
class BugCountRobot(models.Model):
    BUG_TYPE = (
        ("0", "Oncall_线上Bug"),
        ("1", "内测缺陷"),
    )
    project = models.ForeignKey('JiraProject', models.CASCADE, db_column='project__project', blank=True, null=True,
                                verbose_name="项目")
    bug_type = models.CharField(max_length=10, choices=BUG_TYPE, null=False, default="0", verbose_name="统计bug类型")
    webhook = models.CharField(max_length=255, default="", verbose_name="飞书webhook")
    create_date = models.DateField(auto_now=True, auto_now_add=False)


# bug 通知机器人统计的集体数据
class BugCountData(models.Model):
    added_yesterday_count = models.IntegerField(default=0, verbose_name="昨日新增")
    added_content = models.TextField(null=True)
    in_process_count = models.IntegerField(default=0, verbose_name="处理中数量")
    pendding_count = models.IntegerField(default=0, verbose_name="待处理数量")
    totality = models.IntegerField(default=0, verbose_name="总数")
    retained_content = models.TextField(null=True)
    create_date = models.DateField(auto_now=True, auto_now_add=False)
    robot = models.ForeignKey('BugCountRobot', models.CASCADE, db_column='rebot__bugCountRebot', blank=True, null=True)


class JiraStatuSyncTask(models.Model):
    STATUS = (
        ("doing", "运行中"),
        ("done", "运行完成"),
        ("err", "运行异常")
    )
    sync_task = models.CharField(max_length=255, verbose_name="jira同步任务", unique=True, blank=False, null=False,
                                 default="jira同步任务-%s" % str(datetime.date.today()))

    fetch_common_duplicated_status = models.CharField(max_length=10, choices=STATUS, null=False, default="doing",
                                                      verbose_name="获取常规项目重复jira状态")
    mod_common_duplicated_to_close_status = models.CharField(max_length=10, choices=STATUS, null=False, default="doing",
                                                             verbose_name="常规项目重复jira变更状态")

    fetch_mgoc_distributed_status = models.CharField(max_length=10, choices=STATUS, null=False, default="doing",
                                                     verbose_name="获取mgoc已分发jira状态")
    mod_mgoc_distributed_to_close_status = models.CharField(max_length=10, choices=STATUS, null=False, default="doing",
                                                            verbose_name="mgoc项目分发jira变更状态")

    fetch_mgoc_duplicated_status = models.CharField(max_length=10, choices=STATUS, null=False, default="doing",
                                                    verbose_name="获取mgoc重复jira状态")
    mod_mgoc_duplicated_to_close_status = models.CharField(max_length=10, choices=STATUS, null=False, default="doing",
                                                           verbose_name="mgoc项目重复jira变更状态")

    fetch_mgoc_closed_status = models.CharField(max_length=10, choices=STATUS, null=False, default="doing",
                                                verbose_name="获取mgoc关闭jira状态")
    mod_mgoc_closed_to_reopen_status = models.CharField(max_length=10, choices=STATUS, null=False, default="doing",
                                                        verbose_name="mgoc项目关闭jira变更状态")

    create_time = models.DateTimeField(auto_now=True)


class JiraStatuSyncData(models.Model):
    TRANSITION_STATUS = (
        ("ready", "可以转换"),
        ("unready", "不可转换"),
        ("done", "转换完成"),
        ("err", "异常")
    )
    TRANSITION_TYPE = (
        ("0", "common duplicated"),
        ("1", "mgoc distributed"),
        ("2", "mgoc duplicated"),
        ("3", "mgoc closed")
    )
    jira_key = models.CharField(max_length=255, verbose_name="jira key", default="")
    jira_url = models.CharField(max_length=255, verbose_name="jira url", default="")
    jira_status = models.CharField(max_length=255, verbose_name="jira status", default="")
    mod_type = models.CharField(max_length=10, choices=TRANSITION_TYPE, null=False, default="doing",
                                verbose_name="ISSUE 转换类型")
    project = models.ForeignKey('JiraProject', models.CASCADE, db_column='project__jiraProject', blank=True, null=True)
    link_issue_infos = models.TextField(verbose_name="所链接的issue", default="")
    transition_status = models.CharField(max_length=10, choices=TRANSITION_STATUS, null=False, default="doing",
                                         verbose_name="ISSUE 转换状态")
    task = models.ForeignKey('JiraStatuSyncTask', models.CASCADE, db_column='task_id', blank=True, null=True,
                             verbose_name="jira同步任务")


class FeishuMembers(models.Model):
    member_id = models.CharField(max_length=255, verbose_name="member_id")
    member_id_type = models.CharField(max_length=255, verbose_name="member_id_type")
    name = models.CharField(max_length=255, verbose_name="姓名")
    tenant_key = models.CharField(max_length=255, verbose_name="tenant_key")
