from django.db import models

# Create your models here.
from django.db import models


# 文件类型
class FileType(models.Model):
    id = models.AutoField(primary_key=True)
    file_type = models.CharField(max_length=255)

    def __str__(self):
        return self.file_type


# 文件用途
class CaseUse(models.Model):
    id = models.AutoField(primary_key=True)
    case_use = models.CharField(max_length=255)

    def __str__(self):
        return self.case_use


# 测试集
class Caseset(models.Model):
    id = models.AutoField(primary_key=True)
    caseset = models.CharField(max_length=255, blank=True)
    file_type = models.ForeignKey('FileType', models.CASCADE, db_column='file_type__caseset', blank=True)
    case_use = models.ForeignKey('CaseUse', models.CASCADE, db_column='case_use__caseset', blank=True)
    count = models.IntegerField(blank=True, null=True)
    create_time = models.DateField(auto_now=True, auto_now_add=False)

    def __str__(self):
        return self.caseset


# 测试文件
class File(models.Model):
    id = models.AutoField(primary_key=True)
    file_name = models.CharField(max_length=255, unique=True)
    case_set = models.ForeignKey('Caseset', models.CASCADE, db_column='case_set__file')
    file_size = models.FloatField(blank=True, null=True)
    file_layers = models.IntegerField(blank=True, null=True)
    file_path = models.CharField(max_length=255, default="")


# 操作方式,导入/导出
class Operation(models.Model):
    id = models.AutoField(primary_key=True)
    operation_type = models.CharField(max_length=255, blank=True)


# 测试产品
class Product(models.Model):
    id = models.AutoField(primary_key=True)
    product = models.CharField(max_length=255)


# 性能测试任务
class PerformanceTask(models.Model):
    TASK_STATUS = [
        ('0', 'doing'),
        ('1', 'done'),
        ('2', 'failed'),
    ]
    id = models.AutoField(primary_key=True)
    task_name = models.CharField(max_length=255)
    test_url = models.CharField(max_length=255, blank=True, null=True)
    is_test_open = models.BooleanField(default=False)
    case_set = models.ForeignKey('Caseset', models.CASCADE, db_column='caseset__pertask', blank=True, null=True)
    product = models.ForeignKey('Product', models.CASCADE, db_column='product__pertask', blank=True, null=True)
    operation = models.ForeignKey('Operation', models.CASCADE, db_column='operation_type__pertask')
    is_success = models.CharField(max_length=2, choices=TASK_STATUS)
    create_time = models.DateField(auto_now=True, auto_now_add=False)
    comments = models.CharField(max_length=255, blank=True, null=True)


# 性能测试数据
class PerformanceData(models.Model):
    id = models.AutoField(primary_key=True)
    file = models.ForeignKey('File', models.CASCADE, db_column='file__performacedata', blank=True, null=True)
    url = models.CharField(max_length=255, blank=True, null=True)

    is_upload_success = models.BooleanField(default=False)
    start_upload_time = models.DateTimeField(auto_now=True, null=True)
    end_upload_time = models.DateTimeField(auto_now=True, null=True)
    upload_time_cost = models.FloatField(blank=True, null=True)
    upload_failure_reason = models.CharField(max_length=255, blank=True, null=True)
    upload_console = models.TextField(blank=True, null=True)

    is_open_success = models.BooleanField(default=False)
    start_open_time = models.DateTimeField(auto_now=True, null=True)
    end_open_time = models.DateTimeField(auto_now=True, null=True)
    open_time_cost = models.FloatField(blank=True, null=True)
    open_failure_reason = models.CharField(max_length=255, blank=True, null=True)
    open_console = models.TextField(blank=True, null=True)

    product = models.ForeignKey('Product', models.CASCADE, db_column='product__performacedata')
    task = models.ForeignKey('PerformanceTask', models.CASCADE)


# 脏数据测试数据
class ValidateData(models.Model):
    id = models.AutoField(primary_key=True)
    layer_is_finite = models.BooleanField(default=False)
    text_layer = models.BooleanField(default=False)
    roottextstyle = models.BooleanField(default=False)
    pen_layer = models.BooleanField(default=False)
    instance = models.BooleanField(default=False)
    file = models.ForeignKey('File', models.CASCADE, db_column='file__validate')
    validate_data = models.TextField(blank=True, null=True)
    task = models.ForeignKey('PerformanceTask', models.CASCADE)


# 效果评估任务
class EvalTask(models.Model):
    TASK_STATUS = [
        ('0', 'doing'),
        ('1', 'done'),
        ('2', 'failed'),
    ]
    id = models.AutoField(primary_key=True)
    task_name = models.CharField(max_length=255)
    case_set = models.ForeignKey('Caseset', models.CASCADE, db_column='case_set__evaltask', blank=True, null=True)
    is_success = models.CharField(max_length=2, choices=TASK_STATUS)
    create_time = models.DateField(auto_now=True, auto_now_add=False)
    comments = models.CharField(max_length=255, blank=True, null=True)


# 上传mg后的图层信息
class EvalLayers(models.Model):
    id = models.AutoField(primary_key=True)
    layer_name = models.CharField(max_length=255, blank=True, null=True)
    img_path = models.CharField(max_length=255, null=True)
    file = models.ForeignKey('File', models.CASCADE, db_column='file__evallayers')


# 测试url
class EvalMgUrl(models.Model):
    id = models.AutoField(primary_key=True)
    mg_url = models.CharField(max_length=255, blank=True, null=True)
    file = models.ForeignKey('File', models.CASCADE, db_column='file__evalmgurl')
    task = models.ForeignKey('EvalTask', models.CASCADE, db_column='task__evalmgurl', null=True)


class EvalMgLayer(models.Model):
    id = models.AutoField(primary_key=True)
    layer_id = models.CharField(max_length=255, blank=True, null=True)
    layer_name = models.CharField(max_length=255, blank=True, null=True)
    img_path = models.CharField(max_length=255, null=True)
    url = models.ForeignKey('EvalMgUrl', models.CASCADE, db_column='url__evalmgLayer')


# 效果测试数据
class EvalData(models.Model):
    id = models.AutoField(primary_key=True)
    layer = models.ForeignKey('EvalLayers', models.CASCADE, db_column='layer__evaldata')
    mg_layer = models.ForeignKey('EvalMgLayer', models.CASCADE, db_column='mg_layer__evaldata')
    similarity = models.FloatField(blank=True, null=True)
    res_img_path = models.CharField(max_length=255, null=True)
    task = models.ForeignKey('EvalTask', models.CASCADE)
