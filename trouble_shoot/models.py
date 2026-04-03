from django.db import models

# Create your models here.
from django.db.models import JSONField, Value


class Task(models.Model):
    TASK_STATUS = (
        ("0", "doing.."),
        ("1", "success"),
        ("2", "failed"),
        ("3", "no such documentId/fileKey"),
        ("4", "no data"),
    )
    MESSAGE_STATUS = (
        ("0", "doing..."),
        ("1", "success"),
        ("2", "failed")
    )
    FETCH_LAYER_STATUS = (
        ("0", "downloading file.."),
        ("1", "downloading file failed"),
        ("2", "turtle to json.."),
        ("3", "turtle to json failed"),
        ("4", "load json.."),
        ("5", "load json failed"),
        ("6", "fetch layer data .."),
        ("7", "fetch layer data failed"),
        ("8", "success"),
        ("9", "没有查找layer的操作"),
        ("10", "Unanticipated Exception Has Occurred"),
    )
    ENV = (
        ("0", "prod"),
        ("1", "dev"),
        ("2", "pre"),
        ("3", "other")
    )
    documentId = models.CharField(max_length=255, default="", verbose_name="documentId")
    fileKey = models.CharField(max_length=255, default="", verbose_name="fileKey")
    userId = models.CharField(max_length=255, default="", verbose_name="userId")
    layerId = models.CharField(max_length=255, default="", verbose_name="layerId")
    startTime = models.CharField(max_length=255, default="", verbose_name="startTime")
    endTime = models.CharField(max_length=255, default="", verbose_name="endTime")
    env = models.CharField(max_length=10, choices=ENV, null=False, default="0", verbose_name="任务状态")
    change_set_count = models.IntegerField(default=0)
    task_status = models.CharField(max_length=10, choices=TASK_STATUS, null=False, default="0", verbose_name="任务状态")
    message_status = models.CharField(max_length=10, choices=MESSAGE_STATUS, null=False, default="0",
                                      verbose_name="message状态")
    fetch_layer_status = models.CharField(max_length=10, choices=FETCH_LAYER_STATUS, null=False, default="9",
                                          verbose_name="获取layer信息状态")


def get_default_log_status():
    return {'es_log_code': 1, 'msg': ""}


def get_default_data():
    return Value('null')


class AllDataOriginalResult(models.Model):
    change_set = JSONField()
    message = JSONField(default=get_default_data)
    c_log = JSONField(null=False, default=get_default_log_status)
    change_set_manager_log = JSONField(null=False, default=get_default_log_status)
    task = models.ForeignKey('Task', models.CASCADE, db_column='task__alldataresult', blank=True, null=True,
                             verbose_name="任务")


class OriginalClog(models.Model):
    c_log = JSONField(null=False, default=get_default_log_status)
    task = models.ForeignKey('Task', models.CASCADE, db_column='task_id', blank=True, null=True,
                             verbose_name="任务")


class OriginalChangesetManagerLog(models.Model):
    change_set_manager_log = JSONField(null=False, default=get_default_log_status)
    # clog = models.ManyToManyField(OriginalClog)
    task = models.ForeignKey('Task', models.CASCADE, db_column='task_id', blank=True, null=True,
                             verbose_name="任务")


class OriginalMessage(models.Model):
    message = JSONField(default=get_default_data)
    task = models.ForeignKey('Task', models.CASCADE, db_column='task_id', blank=True, null=True,
                             verbose_name="任务")


class OriginalChangeset(models.Model):
    change_set = JSONField()
    # cmog = models.ManyToManyField(OriginalChangesetManagerLog)
    message = models.ForeignKey('OriginalMessage', models.CASCADE, db_column='message', blank=True, null=True,
                                verbose_name="message")
    task = models.ForeignKey('Task', models.CASCADE, db_column='task_id', blank=True, null=True,
                             verbose_name="任务")


class JoinedDataResult(models.Model):
    change_set = JSONField(null=True, default=get_default_data)
    documentId = models.CharField(max_length=255, default="", verbose_name="documentId")
    userId = models.CharField(max_length=255, default="", verbose_name="userId")
    actionSerialId = models.CharField(max_length=255, default="", verbose_name="actionSerialId")
    layerIds = models.CharField(max_length=255, default="", verbose_name="layerIds")

    messageId = models.CharField(max_length=255, default="", verbose_name="messageId")
    message = JSONField(null=True, default=get_default_data)

    change_set_manager_log = JSONField(null=True, default=get_default_data)
    changesetId = models.CharField(max_length=255, default="", verbose_name="changesetId")
    sessionId = models.CharField(max_length=255, default="", verbose_name="sessionId")

    c_log = JSONField(null=True, default=get_default_data)
    task = models.ForeignKey('Task', models.CASCADE, db_column='task_joinedDataResult', blank=True, null=True,
                             verbose_name="任务")


class LayerData(models.Model):
    effectStyleId = models.CharField(max_length=255, default="", verbose_name="effectStyleId")
    fillStyleId = models.CharField(max_length=255, default="", verbose_name="fillStyleId")
    girdStyleId = models.CharField(max_length=255, default="", verbose_name="girdStyleId")
    layerId = models.CharField(max_length=255, default="", verbose_name="layerId")
    layerName = models.CharField(max_length=255, default="", verbose_name="layerName")
    pageId = models.CharField(max_length=255, default="", verbose_name="pageId")
    layerData = models.JSONField(null=True, default=get_default_data, verbose_name="layerData")
    task = models.ForeignKey('Task', models.CASCADE, db_column='task_layerData', blank=True, null=True,
                             verbose_name="任务")


class SessionTask(models.Model):
    TASK_STATUS = (
        ("0", "正在获取数据"),
        ("1", "数据处理完成"),
        ("2", "数据处理失败"),
        ("3", "数据为空")
    )
    ENV = (
        ("0", "prod"),
        ("1", "dev"),
        ("2", "pre"),
        ("3", "other")
    )
    documentId = models.CharField(max_length=255, default="", verbose_name="documentId")
    userId = models.CharField(max_length=255, default="", verbose_name="userId")
    startTime = models.CharField(max_length=255, default="", verbose_name="startTime")
    endTime = models.CharField(max_length=255, default="", verbose_name="endTime")
    env = models.CharField(max_length=10, choices=ENV, null=False, default="0", verbose_name="任务状态")
    session_count = models.IntegerField(default=0)
    task_status = models.CharField(max_length=10, choices=TASK_STATUS, null=False, default="0", verbose_name="任务状态")


class SessionData(models.Model):
    session_data = models.JSONField(null=True, default=get_default_data, verbose_name="session基本信息")
    task = models.ForeignKey('SessionTask', models.CASCADE, db_column='task__sessionData', blank=True, null=True,
                             verbose_name="任务")


class SessionPerformanceData(models.Model):
    performance_data = models.JSONField(null=True, default=get_default_data, verbose_name="性能数据")
    task = models.ForeignKey('SessionTask', models.CASCADE, db_column='task__sessionData', blank=True, null=True,
                             verbose_name="任务")


class SessionFontData(models.Model):
    font_data = models.JSONField(null=True, default=get_default_data, verbose_name="字体数据")
    task = models.ForeignKey('SessionTask', models.CASCADE, db_column='task__sessionData', blank=True, null=True,
                             verbose_name="任务")


class SessionResource(models.Model):
    resource_data = models.JSONField(null=True, default=get_default_data, verbose_name="资源数据")
    task = models.ForeignKey('SessionTask', models.CASCADE, db_column='task__sessionData', blank=True, null=True,
                             verbose_name="任务")


class SessionOfflineCache(models.Model):
    offline_cache_data = models.JSONField(null=True, default=get_default_data, verbose_name="离线")
    task = models.ForeignKey('SessionTask', models.CASCADE, db_column='task__sessionData', blank=True, null=True,
                             verbose_name="任务")


class SessionCrashData(models.Model):
    crash_data = models.JSONField(null=True, default=get_default_data, verbose_name="崩溃信息")
    task = models.ForeignKey('SessionTask', models.CASCADE, db_column='task__sessionData', blank=True, null=True,
                             verbose_name="任务")


class SessionErrorLog(models.Model):
    error_log = models.JSONField(null=True, default=get_default_data, verbose_name="错误日志")
    task = models.ForeignKey('SessionTask', models.CASCADE, db_column='task__sessionData', blank=True, null=True,
                             verbose_name="任务")
