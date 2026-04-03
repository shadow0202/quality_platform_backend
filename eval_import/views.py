import json

# Create your views here.
# import logging
import logging
import os

from django.db.models import Q
from django.http import HttpResponse

# Create your views here.
from django.views.decorators.csrf import csrf_exempt

from common.code_status import code_status
from eval_import.models import PerformanceTask, PerformanceData, File, Product, EvalTask, ValidateData, EvalData, \
    EvalLayers, Caseset, Operation

# 获取性能任务列表接口
from quality_platform_backend.settings import MEDIA_ROOT

file_base_dir = ""
logger = logging.getLogger('mglog')


def getPerformanceTask(request):
    if request.method == "GET":
        logger.info('request method: getPerformanceTask, GET, into')
        performance_tasks = PerformanceTask.objects.all()
        if performance_tasks:
            try:
                tasks = []
                for performance_task in performance_tasks:
                    data = {"id": performance_task.id, "task_name": performance_task.task_name,
                            "is_test_open": performance_task.is_test_open, "is_success": performance_task.is_success,
                            "product": performance_task.product.product,
                            "create_time": str(performance_task.create_time),
                            "comments": str(performance_task.comments)}
                    case_set = performance_task.case_set.caseset
                    file_type = performance_task.case_set.file_type.file_type
                    data["case_set"] = case_set
                    data["file_type"] = file_type
                    tasks.append(data)
                content = code_status["0"]
                content["data"] = tasks
                logger.info('request method: getPerformanceTask, GET, success')
                return HttpResponse(json.dumps(content), content_type="application/json")
            except Exception as e:
                logger.exception("后台处理失败: " + str(e))
                content = code_status["1"]
                content["data"] = str(e)
                return HttpResponse(json.dumps(content), content_type="application/json")
        else:
            logger.exception("请求数据为空")
            content = code_status["2"]
            content["data"] = ""
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        logger.error("请求方法错误")
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


# 获取性能数据接口
def getPerformanceData(request, task_id):
    if request.method == "GET":
        logger.info('request method: getPerformanceData, GET, into')
        if not task_id.isdigit():
            content = code_status["4"]
            content["data"] = ""
            return HttpResponse(json.dumps(content), content_type="application/json")
        try:
            task = PerformanceTask.objects.get(id=task_id)
        except PerformanceTask.DoesNotExist as e:
            logger.exception('参数不存在，task_id: %s' % task_id)
            content = code_status["3"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")

        data = {"id": task.id,
                "task_name": task.task_name}
        is_test_open = task.is_test_open
        file_type = task.case_set.file_type.file_type
        product = task.product
        data["file_type"] = file_type
        data["product"] = product.product
        data["performance_data"] = {}

        # 获取该caseset中所有的文件
        files = File.objects.filter(case_set=task.case_set)
        if not files:
            logger.exception('请求数据为空，case_set: %s' % str(task.case_set.caseset))
            content = code_status["2"]
            content["data"] = ""
            return HttpResponse(json.dumps(content), content_type="application/json")

        validate_data = {}

        try:
            logger.info("测试产品: %s" % str(product.product))
            # 获取具体测试数据
            if product.id == 1:
                per_upload_data = PerformanceData.objects.filter(
                    Q(task=task) & Q(is_upload_success=True))
                upload_success_count = per_upload_data.count()
                upload_success_rate = upload_success_count / files.count()
                data["performance_data"]["upload_success_rate"] = upload_success_rate

                upload_time_cost_list = list(per_upload_data.values_list("upload_time_cost", flat=True))
                upload_time_cost_list.sort()
                p_95 = upload_time_cost_list[int(len(upload_time_cost_list) * 0.95)]
                p_75 = upload_time_cost_list[int(len(upload_time_cost_list) * 0.75)]
                p_50 = upload_time_cost_list[int(len(upload_time_cost_list) * 0.50)]
                data["performance_data"]["upload_cost"] = {
                    "p_95": p_95,
                    "p_75": p_75,
                    "p_50": p_50
                }

                if is_test_open:
                    logger.info("test open: True")
                    per_open_data = PerformanceData.objects.filter(
                        Q(task=task) & Q(is_open_success=True))
                    open_success_count = per_open_data.count()
                    open_success_rate = open_success_count / upload_success_count
                    data["performance_data"]["open_success_rate"] = open_success_rate

                    open_time_cost_list = list(per_upload_data.values_list("open_time_cost", flat=True))
                    open_time_cost_list.sort()
                    p_95_open = open_time_cost_list[int(len(open_time_cost_list) * 0.95)]
                    p_75_open = open_time_cost_list[int(len(open_time_cost_list) * 0.75)]
                    p_50_open = open_time_cost_list[int(len(open_time_cost_list) * 0.50)]
                    data["performance_data"]["open_cost"] = {
                        "p_95": p_95_open,
                        "p_75": p_75_open,
                        "p_50": p_50_open
                    }

                    layer_is_finite_false_count = ValidateData.objects.filter(
                        Q(task=task) & Q(layer_is_finite=False)).count()
                    layer_is_finite_false_rate = layer_is_finite_false_count / open_success_count
                    validate_data["layer_is_finite"] = layer_is_finite_false_rate

                    text_layer_false_count = ValidateData.objects.filter(
                        Q(task=task) & Q(text_layer=False)).count()
                    text_layer_false_rate = text_layer_false_count / open_success_count
                    validate_data["text_layer"] = text_layer_false_rate

                    roottextstyle_false_count = ValidateData.objects.filter(
                        Q(task=task) & Q(roottextstyle=False)).count()
                    roottextstyle_false_rate = roottextstyle_false_count / open_success_count
                    validate_data["roottextstyle"] = roottextstyle_false_rate

                    pen_layer_false_count = ValidateData.objects.filter(
                        Q(task=task) & Q(pen_layer=False)).count()
                    pen_layer_false_rate = pen_layer_false_count / open_success_count
                    validate_data["pen_layer"] = pen_layer_false_rate

                    instance_false_count = ValidateData.objects.filter(
                        Q(task=task) & Q(instance=False)).count()
                    instance_false_rate = instance_false_count / open_success_count
                    validate_data["instance"] = instance_false_rate
                else:
                    logger.info("test open: False")
            else:
                per_upload_data = PerformanceData.objects.filter(
                    Q(task=task) & Q(is_upload_success=True))
                upload_success_count = per_upload_data.count()
                upload_success_rate = upload_success_count / files.count()
                data["performance_data"]["upload_success_rate"] = upload_success_rate

                upload_time_cost_list = list(per_upload_data.values_list("upload_time_cost", flat=True))
                upload_time_cost_list.sort()
                p_95 = upload_time_cost_list[int(len(upload_time_cost_list) * 0.95)]
                p_75 = upload_time_cost_list[int(len(upload_time_cost_list) * 0.75)]
                p_50 = upload_time_cost_list[int(len(upload_time_cost_list) * 0.50)]
                data["performance_data"]["upload_cost"] = {
                    "p_95": p_95,
                    "p_75": p_75,
                    "p_50": p_50
                }

                if is_test_open:
                    open_success_count = PerformanceData.objects.filter(
                        Q(task=task) & Q(is_open_success=True)).count()
                    open_success_rate = open_success_count / upload_success_count
                    data["performance_data"]["open_success_rate"] = open_success_rate

                    open_time_cost_list = list(per_upload_data.values_list("open_time_cost", flat=True))
                    open_time_cost_list.sort()
                    p_95_open = open_time_cost_list[int(len(open_time_cost_list) * 0.95)]
                    p_75_open = open_time_cost_list[int(len(open_time_cost_list) * 0.75)]
                    p_50_open = open_time_cost_list[int(len(open_time_cost_list) * 0.50)]
                    data["performance_data"]["open_cost"] = {
                        "p_95": p_95_open,
                        "p_75": p_75_open,
                        "p_50": p_50_open
                    }

            logger.info('request method: getPerformanceData, GET, success')
            data["performance_data"]["validate_data"] = validate_data
            content = code_status["0"]
            content["data"] = data
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            logger.exception("后台处理失败: " + str(e))
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        logger.error("请求方法错误")
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


# 获取上传失败文件接口
def getUploadFailedFiles(request, task_id):
    if request.method == "GET":
        if not task_id.isdigit():
            content = code_status["4"]
            content["data"] = ""
            return HttpResponse(json.dumps(content), content_type="application/json")
        try:
            task = PerformanceTask.objects.get(id=task_id)
        except PerformanceTask.DoesNotExist as e:
            content = code_status["3"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")

        failed_files = []  # 存放失败文件信息
        try:
            # 获取失败的case
            failed_data = PerformanceData.objects.filter(Q(task=task) & Q(is_upload_success=False))
            for d in failed_data:
                file = d.file

                # 查询这个评测集上个任务的结果
                previous_data = PerformanceData.objects.filter(file=file).order_by("id")
                if previous_data.count() > 1 and previous_data[0].id != d.id:
                    previous_d = previous_data[list(previous_data).index(d) - 1]
                else:
                    previous_d = d
                previous_is_upload_success = previous_d.is_upload_success

                failed_files.append(
                    {"file_id": file.id,
                     "file_name": file.file_name,
                     "file_path": os.path.join(file_base_dir, file.file_path),
                     "upload_failure_reasons": d.upload_failure_reason,
                     "case_set": file.case_set.caseset,
                     "file_layers": file.file_layers,
                     "file_size": file.file_size,
                     "previous_is_upload_success": previous_is_upload_success
                     })
            content = code_status["0"]
            content["data"] = failed_files
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


# 获取打开失败文件接口
def getOpenFailedFiles(request, task_id):
    if request.method == "GET":
        if not task_id.isdigit():
            content = code_status["4"]
            content["data"] = ""
            return HttpResponse(json.dumps(content), content_type="application/json")
        try:
            task = PerformanceTask.objects.get(id=task_id)
        except PerformanceTask.DoesNotExist as e:
            content = code_status["3"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")

        failed_files = []  # 存放失败文件信息
        try:
            # 获取失败的case
            failed_data = PerformanceData.objects.filter(
                Q(task=task) & Q(is_upload_success=True) & Q(is_open_success=False))
            for d in failed_data:
                file = d.file
                failed_files.append(
                    {"file_id": file.id,
                     "filename": file.file_name,
                     "file_path": os.path.join(file_base_dir, file.file_path),
                     "open_failure_reasons": d.open_failure_reason,
                     "case_set": file.case_set.caseset,
                     "file_layers": file.file_layers,
                     "file_size": file.file_size})
            content = code_status["0"]
            content["data"] = failed_files
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


def getUploadCostTop50(request, task_id):
    if request.method == "GET":
        if not task_id.isdigit():
            content = code_status["4"]
            content["data"] = ""
            return HttpResponse(json.dumps(content), content_type="application/json")
        try:
            task = PerformanceTask.objects.get(id=task_id)
        except PerformanceTask.DoesNotExist as e:
            content = code_status["3"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")

        try:
            data = []
            performance_data = PerformanceData.objects.filter(Q(task=task) & Q(is_upload_success=True)).order_by(
                "-upload_time_cost")
            n = 1
            for performance_d in performance_data:
                file = performance_d.file

                # 查询这个评测集上个任务的结果
                previous_data = PerformanceData.objects.filter(file=file).order_by("id")
                if previous_data.count() > 1 and previous_data[0].id != performance_d.id:
                    previous_d = previous_data[list(previous_data).index(performance_d) - 1]
                else:
                    previous_d = performance_d
                previous_upload_time_cost = previous_d.upload_time_cost

                data.append(
                    {
                        "file_id": file.id,
                        "file_name": file.file_name,
                        "case_set": task.case_set.caseset,
                        "file_size": file.file_size,
                        "file_layers": file.file_layers,
                        "file_path": os.path.join(file_base_dir, file.file_path),
                        "upload_time_cost": performance_d.upload_time_cost,
                        "previous_upload_time_cost": previous_upload_time_cost
                    }
                )
                if n == 50:
                    break
                n += 1
            content = code_status["0"]
            content["data"] = data
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


def getOpenCostTop50(request, task_id):
    if request.method == "GET":
        if not task_id.isdigit():
            content = code_status["4"]
            content["data"] = ""
            return HttpResponse(json.dumps(content), content_type="application/json")
        try:
            task = PerformanceTask.objects.get(id=task_id)
        except PerformanceTask.DoesNotExist as e:
            content = code_status["3"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")

        try:
            data = []
            performance_data = PerformanceData.objects.filter(Q(task=task) & Q(is_open_success=True)).order_by(
                "-open_time_cost")
            n = 1
            for performance_d in performance_data:
                file = performance_d.file

                # 查询这个评测集上个任务的结果
                previous_data = PerformanceData.objects.filter(file=file).order_by("id")
                if previous_data.count() > 1 and previous_data[0].id != performance_d.id:
                    previous_d = previous_data[list(previous_data).index(performance_d) - 1]
                else:
                    previous_d = performance_d
                previous_open_time_cost = previous_d.open_time_cost

                data.append(
                    {
                        "file_id": file.id,
                        "file_name": file.file_name,
                        "case_set": task.case_set.caseset,
                        "file_size": file.file_size,
                        "file_path": os.path.join(file_base_dir, file.file_path),
                        "file_layers": file.file_layers,
                        "open_time_cost": performance_d.open_time_cost,
                        "previous_open_time_cost": previous_open_time_cost
                    }
                )
                if n == 50:
                    break
                n += 1
            content = code_status["0"]
            content["data"] = data
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


# 返回评测任务接口
def getEvalTask(request):
    if request.method == "GET":
        eval_tasks = EvalTask.objects.all()
        if eval_tasks:
            try:
                tasks = []
                for eval_task in eval_tasks:
                    data = {"id": eval_task.id,
                            "task_name": eval_task.task_name,
                            "is_success": eval_task.is_success,
                            "create_time": str(eval_task.create_time),
                            "case_set": eval_task.case_set.caseset,
                            "file_type": eval_task.case_set.file_type.file_type,
                            "comments": str(eval_task.comments),
                            }

                    tasks.append(data)
                content = code_status["0"]
                content["data"] = tasks
                return HttpResponse(json.dumps(content), content_type="application/json")
            except Exception as e:
                content = code_status["1"]
                content["data"] = str(e)
                return HttpResponse(json.dumps(content), content_type="application/json")
        else:
            content = code_status["2"]
            content["data"] = ""
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


# 返回性能数据接口
def getEvalData(request, task_id):
    if request.method == "GET":
        if not task_id.isdigit():
            content = code_status["4"]
            content["data"] = ""
            return HttpResponse(json.dumps(content), content_type="application/json")
        try:
            task = EvalTask.objects.get(id=task_id)
        except EvalTask.DoesNotExist as e:
            content = code_status["3"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
        try:
            case_set = task.case_set  # 评测集
            # 查询这个评测集上个任务的结果
            previous_tasks = EvalTask.objects.filter(case_set=case_set).order_by("id")
            if previous_tasks.count() > 1 and previous_tasks[0].id != task.id:
                previous_task = previous_tasks[list(previous_tasks).index(task) - 1]
            else:
                previous_task = task

            data = {"id": task.id, "task_name": task.task_name, "case_set": case_set.caseset, "eval_data": []}
            eval_data = EvalData.objects.filter(task=task)
            for eval_d in eval_data:
                similarity = eval_d.similarity
                eval_layer = eval_d.layer
                eval_layer_id = eval_layer.id
                eval_img_path = eval_layer.img_path
                file_name = eval_layer.file.file_name
                file_path = os.path.join(MEDIA_ROOT, task.case_set.caseset)
                mg_layer = eval_d.mg_layer
                mg_layer_id = mg_layer.layer_id
                layer_name = mg_layer.layer_name
                mg_img_path = mg_layer.img_path
                url = mg_layer.url.mg_url
                res_img_path = eval_d.res_img_path

                previous_eval_d = EvalData.objects.get(Q(task=previous_task) & Q(layer=eval_d.layer))
                previous_similarity = previous_eval_d.similarity

                data["eval_data"].append(
                    {
                        "layer_name": layer_name,
                        "mg_layer_id": mg_layer_id,
                        "mg_img": mg_img_path,
                        "eval_layer_id": eval_layer_id,
                        "eval_img": eval_img_path,
                        "res_img": res_img_path,
                        "file": file_name,
                        "file_path": file_path,
                        "mg_url": url,
                        "similarity": similarity,
                        "is_decline": True if similarity < previous_similarity else False
                    }
                )
            content = code_status["0"]
            content["data"] = data
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


def getValidateData(request, task_id, error_type):
    global drity_data
    if request.method == "GET":
        if not task_id.isdigit():
            content = code_status["4"]
            content["data"] = ""
            return HttpResponse(json.dumps(content), content_type="application/json")

        if error_type.strip() not in ["text", "roottext", "pen", "instance", "layer"]:
            content = code_status["3"]
            content["data"] = ""
            return HttpResponse(json.dumps(content), content_type="application/json")

        try:
            task = PerformanceTask.objects.get(id=task_id)
        except EvalTask.DoesNotExist as e:
            content = code_status["3"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")

        if not task.is_test_open:
            content = code_status["6"]
            content["data"] = ""
            return HttpResponse(json.dumps(content), content_type="application/json")

        try:
            if error_type == "text":
                drity_data = ValidateData.objects.filter(task=task, text_layer=False)
            if error_type == "roottext":
                drity_data = ValidateData.objects.filter(task=task, roottextstyle=False)
            if error_type == "pen":
                drity_data = ValidateData.objects.filter(task=task, pen_layer=False)
            if error_type == "instance":
                drity_data = ValidateData.objects.filter(task=task, instance=False)
            if error_type == "layer":
                drity_data = ValidateData.objects.filter(task=task, layer_is_finite=False)

            drity_files = []
            for d in drity_data:
                file = d.file
                drity_files.append(
                    {"file_id": file.id,
                     "file_name": file.file_name,
                     "file_path": os.path.join(file_base_dir, file.file_path),
                     "case_set": file.case_set.caseset,
                     "file_layers": file.file_layers,
                     "file_size": file.file_size,
                     "drity_data": d.id})

            content = code_status["0"]
            content["data"] = drity_files
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


def getCaseAllResult(request, eval_layer_id):
    if request.method == "GET":
        if not eval_layer_id.isdigit():
            content = code_status["4"]
            content["data"] = ""
            return HttpResponse(json.dumps(content), content_type="application/json")
        try:
            try:
                eval_layer = EvalLayers.objects.get(id=eval_layer_id)
            except Exception as e:
                content = code_status["3"]
                content["data"] = str(e)
                return HttpResponse(json.dumps(content), content_type="application/json")

            data = {
                "eval_layer_id": eval_layer_id,
                "eval_layer_name": eval_layer.layer_name,
                "eval_layer_img_path": eval_layer.img_path,
                "file": eval_layer.file.file_name,
                "case_set": eval_layer.file.case_set.caseset,
                "mg_history_data": []
            }
            eval_data = EvalData.objects.filter(layer=eval_layer_id)
            for eval_d in eval_data:
                data["mg_history_data"].append(
                    {
                        "mg_layer_img_path": eval_d.mg_layer.img_path,
                        "mg_layer_name": eval_d.mg_layer.layer_name,
                        "mg_layer_id": eval_d.mg_layer.layer_id,
                        "similarity": eval_d.similarity,
                        "task_name": eval_d.task.task_name
                    }
                )
            content = code_status["0"]
            content["data"] = data
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")

    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


def newTaskPage(request):
    if request.method == "GET":
        try:
            case_sets = Caseset.objects.all()
            data = {"performance_case_set": [], "eval_case_set": [], "prducts": []}
            for case_set in case_sets:
                case_use = case_set.case_use
                if case_use.id == 1:
                    data["performance_case_set"].append(
                        {
                            "case_set_id": case_set.id,
                            "case_set_name": case_set.caseset
                        }
                    )
                if case_use.id == 2:
                    data["eval_case_set"].append(
                        {
                            "case_set_id": case_set.id,
                            "case_set_name": case_set.caseset
                        }
                    )
            products = Product.objects.all()
            for product in products:
                data["prducts"].append(
                    {
                        "id": product.id,
                        "product": product.product
                    }
                )
            content = code_status["0"]
            content["data"] = data
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


@csrf_exempt
def newPerformanceTask(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body.decode())
            task_name = data["task_name"]  # 任务名称
            is_test_open = data["is_test_open"]  # 是否测试打开
            operation = data["operation"]  # 导入 or 导出
            case_set = data["case_set"]  # 评测集
            product = data["product"]  # 测试产品
            comments = data["comments"]  # 任务说明

            task = PerformanceTask()
            task.task_name = task_name
            task.is_test_open = True if is_test_open == "1" else False
            task.operation = Operation.objects.get(id=operation)
            task.case_set = Caseset.objects.get(id=case_set)
            task.product = Product.objects.get(id=product)
            task.comments = comments
            task.is_success = 0

            task.save()

            content = code_status["0"]
            content["data"] = "新建任务成功"
            return HttpResponse(json.dumps(content), content_type="application/json")

        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


@csrf_exempt
def newEvalTask(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body.decode())
            task_name = data["task_name"]  # 任务名称
            case_set = data["case_set"]  # 评测集
            comments = data["comments"]  # 任务说明

            task = EvalTask()
            task.task_name = task_name
            task.case_set = Caseset.objects.get(id=case_set)
            task.comments = comments
            task.is_success = 0

            task.save()

            content = code_status["0"]
            content["data"] = "新建任务成功"
            return HttpResponse(json.dumps(content), content_type="application/json")

        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


def eval_report(request, task_id):
    if request.method == "GET":
        try:
            if not task_id.isdigit():
                content = code_status["4"]
                content["data"] = ""
                return HttpResponse(json.dumps(content), content_type="application/json")
            try:
                task = EvalTask.objects.get(id=task_id)
            except EvalTask.DoesNotExist as e:
                content = code_status["3"]
                content["data"] = str(e)
                return HttpResponse(json.dumps(content), content_type="application/json")
            case_set = task.case_set.caseset
            create_time = str(task.create_time)
            test_env = "pre"
            task_url = "https://qa.mastergo.com:3001/ie/task/evaluating/%s" % task.id

            # 查询这个评测集上个任务的结果
            previous_tasks = EvalTask.objects.filter(case_set=task.case_set).order_by("id")
            if previous_tasks.count() > 1 and previous_tasks[0].id != task.id:
                previous_task = previous_tasks[list(previous_tasks).index(task) - 1]
            else:
                previous_task = task

            data = {}

            higher_count = 0
            lower_count = 0
            keep_count = 0

            higher_data = []
            lower_data = []

            eval_data = EvalData.objects.filter(task=task)
            for eval_d in eval_data:
                eval_layer = eval_d.layer
                similarity = eval_d.similarity  # 本次任务的相似度

                previous_eval_d = EvalData.objects.get(Q(task=previous_task) & Q(layer=eval_layer))
                previous_similarity = previous_eval_d.similarity

                if similarity < previous_similarity:
                    lower_count += 1
                    lower_data.append(
                        {
                            "case": eval_layer.id,
                            "eval_layer": eval_layer.layer_name,
                            "eval_layer_path": eval_layer.img_path,
                            "mg_layer_path": eval_d.mg_layer.img_path,
                            "res_path": eval_d.res_img_path,
                            "mg_layer_pre_path": previous_eval_d.mg_layer.img_path,
                            "res_path_pre": previous_eval_d.res_img_path,
                            "similarity": similarity,
                            "previous_similarity": previous_similarity
                        }
                    )
                elif similarity > previous_similarity:
                    higher_count += 1
                    higher_data.append(
                        {
                            "case": eval_layer.id,
                            "eval_layer": eval_layer.layer_name,
                            "eval_layer_path": eval_layer.img_path,
                            "mg_layer_path": eval_d.mg_layer.img_path,
                            "res_path": eval_d.res_img_path,
                            "mg_layer_pre_path": previous_eval_d.mg_layer.img_path,
                            "res_path_pre": previous_eval_d.res_img_path,
                            "similarity": similarity,
                            "previous_similarity": previous_similarity
                        }
                    )
                else:
                    keep_count += 1

            data["case_set"] = case_set
            data["create_time"] = create_time
            data["test_env"] = test_env
            data["task_url"] = task_url
            data["higher_count"] = higher_count
            data["lower_count"] = lower_count
            data["keep_count"] = keep_count
            data["higher_data"] = higher_data
            data["lower_data"] = lower_data
            content = code_status["0"]
            content["data"] = data
            return HttpResponse(json.dumps(content), content_type="application/json")
        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


def performance_report(request, task_id):
    if request.method == "GET":
        try:
            if not task_id.isdigit():
                content = code_status["4"]
                content["data"] = ""
                return HttpResponse(json.dumps(content), content_type="application/json")
            try:
                task = PerformanceTask.objects.get(id=task_id)
            except PerformanceTask.DoesNotExist as e:
                content = code_status["3"]
                content["data"] = str(e)
                return HttpResponse(json.dumps(content), content_type="application/json")

            data = {}
            case_set = task.case_set.caseset
            create_time = str(task.create_time)
            test_env = "pre"
            task_url = "https://qa.mastergo.com:3001/ie/task/performance/%s" % task.id
            data["case_set"] = case_set
            data["create_time"] = create_time
            data["test_env"] = test_env
            data["task_url"] = task_url

            product = task.product
            is_test_open = task.is_test_open

            # 查询这个评测集上个任务的结果
            previous_tasks = PerformanceTask.objects.filter(case_set=task.case_set).order_by("id")
            if previous_tasks.count() > 1 and previous_tasks[0].id != task.id:
                previous_task = previous_tasks[list(previous_tasks).index(task) - 1]
            else:
                previous_task = task

            # 获取该caseset中所有的文件
            files = File.objects.filter(case_set=task.case_set)
            if not files:
                content = code_status["2"]
                content["data"] = ""
                return HttpResponse(json.dumps(content), content_type="application/json")
            data["performance_data"] = {}
            data["performance_data"]["overview"] = {}
            data["performance_data"]["case_detail"] = {}
            data["performance_data"]["case_detail"]["upload"] = {
                "falsebuttrue": [],
                "trueandfalse": [],
            }
            data["performance_data"]["case_detail"]["validate"] = {
                "layer_is_finite": {
                    "falsebuttrue": [],
                    "trueandfalse": []
                },
                "text": {
                    "falsebuttrue": [],
                    "trueandfalse": []
                },
                "rootText": {
                    "falsebuttrue": [],
                    "trueandfalse": []
                },
                "pen": {
                    "falsebuttrue": [],
                    "trueandfalse": []
                },
                "instance": {
                    "falsebuttrue": [],
                    "trueandfalse": []
                }
            }
            validate_data = {}

            # 获取具体测试数据
            if product.id == 1:
                per_upload_data = PerformanceData.objects.filter(
                    Q(task=task) & Q(is_upload_success=True))
                upload_success_count = per_upload_data.count()
                upload_success_rate = upload_success_count / files.count()
                data["performance_data"]["overview"]["upload_success_rate"] = upload_success_rate

                per_upload_data_previous = PerformanceData.objects.filter(
                    Q(task=previous_task) & Q(is_upload_success=True))
                upload_success_count_previous = per_upload_data_previous.count()
                upload_success_rate_previous = upload_success_count_previous / files.count()
                data["performance_data"]["overview"]["upload_success_rate_preious"] = upload_success_rate_previous

                if upload_success_rate > upload_success_rate_previous:
                    data["performance_data"]["overview"][
                        "is_upload_success_higher"] = True
                elif upload_success_rate > upload_success_rate_previous:
                    data["performance_data"]["overview"][
                        "is_upload_success_higher"] = False
                else:
                    data["performance_data"]["overview"][
                        "is_upload_success_higher"] = "-"

                # 本次失败，上次成功case
                upload_false_data = PerformanceData.objects.filter(
                    Q(task=task) & Q(is_upload_success=False))
                for upload_false_d in upload_false_data:
                    per_upload_d_previous = PerformanceData.objects.get(
                        Q(task=previous_task) & Q(file=upload_false_d.file))
                    if per_upload_d_previous.is_upload_success:
                        data["performance_data"]["case_detail"]["upload"]["falsebuttrue"].append(
                            {
                                "file": upload_false_d.file.file_name,
                                "file_path": os.path.join(file_base_dir, upload_false_d.file.file_path),
                                "upload_failure_reason": upload_false_d.upload_failure_reason,
                                "upload_console": upload_false_d.upload_console
                            }
                        )

                # 上次失败，本次成功case
                upload_false_data_previous = PerformanceData.objects.filter(
                    Q(task=previous_task) & Q(is_upload_success=False))
                for upload_false_d_pre in upload_false_data_previous:
                    per_upload_d = PerformanceData.objects.get(
                        Q(task=task) & Q(file=upload_false_d_pre.file))
                    if per_upload_d.is_upload_success:
                        data["performance_data"]["case_detail"]["upload"]["trueandfalse"].append(
                            {
                                "file": upload_false_d_pre.file.file_name,
                                "file_path": os.path.join(file_base_dir, upload_false_d_pre.file.file_path),
                                "upload_failure_reason": upload_false_d_pre.upload_failure_reason,
                                "upload_console": upload_false_d_pre.upload_console
                            }
                        )

                if is_test_open:
                    per_open_data = PerformanceData.objects.filter(
                        Q(task=task) & Q(is_open_success=True))
                    open_success_count = per_open_data.count()
                    open_success_rate = open_success_count / upload_success_count
                    data["performance_data"]["overview"]["open_success_rate"] = open_success_rate

                    per_open_data_previous = PerformanceData.objects.filter(
                        Q(task=previous_task) & Q(is_open_success=True))
                    open_success_count_previous = per_open_data_previous.count()
                    open_success_rate_previous = open_success_count_previous / upload_success_count_previous
                    data["performance_data"]["overview"]["open_success_rate_previous"] = open_success_rate_previous

                    data["performance_data"]["overview"][
                        "is_open_success_higher"] = True if open_success_rate > open_success_rate_previous else False

                    layer_is_finite_false_count = ValidateData.objects.filter(
                        Q(task=task) & Q(layer_is_finite=False)).count()
                    layer_is_finite_false_rate = layer_is_finite_false_count / open_success_count
                    validate_data["layer_is_finite_false_rate"] = layer_is_finite_false_rate

                    layer_is_finite_false_count_previous = ValidateData.objects.filter(
                        Q(task=previous_task) & Q(layer_is_finite=False)).count()
                    layer_is_finite_false_rate_previous = layer_is_finite_false_count_previous / open_success_count_previous
                    validate_data["layer_is_finite_false_rate_previous"] = layer_is_finite_false_rate_previous

                    validate_data[
                        "is_layer_is_finite_false_rate_higher"] = True if layer_is_finite_false_rate > layer_is_finite_false_rate_previous else False

                    text_layer_false_count = ValidateData.objects.filter(
                        Q(task=task) & Q(text_layer=False)).count()
                    text_layer_false_rate = text_layer_false_count / open_success_count
                    validate_data["text_layer_false_rate"] = text_layer_false_rate

                    text_layer_false_count_previous = ValidateData.objects.filter(
                        Q(task=previous_task) & Q(text_layer=False)).count()
                    text_layer_false_rate_previous = text_layer_false_count_previous / open_success_count_previous
                    validate_data["text_layer_false_rate_previous"] = text_layer_false_rate_previous

                    validate_data[
                        "is_text_layer_false_rate_higher"] = True if text_layer_false_rate > text_layer_false_rate_previous else False

                    roottextstyle_false_count = ValidateData.objects.filter(
                        Q(task=task) & Q(roottextstyle=False)).count()
                    roottextstyle_false_rate = roottextstyle_false_count / open_success_count
                    validate_data["roottextstyle_false_rate"] = roottextstyle_false_rate

                    roottextstyle_false_count_previous = ValidateData.objects.filter(
                        Q(task=previous_task) & Q(roottextstyle=False)).count()
                    roottextstyle_false_rate_previous = roottextstyle_false_count_previous / open_success_count_previous
                    validate_data["roottextstyle_false_rate_previous"] = roottextstyle_false_rate_previous

                    validate_data[
                        "is_roottextstyle_false_rate_higher"] = True if roottextstyle_false_rate > roottextstyle_false_rate_previous else False

                    pen_layer_false_count = ValidateData.objects.filter(
                        Q(task=task) & Q(pen_layer=False)).count()
                    pen_layer_false_rate = pen_layer_false_count / open_success_count
                    validate_data["pen_layer"] = pen_layer_false_rate

                    pen_layer_false_count_previous = ValidateData.objects.filter(
                        Q(task=previous_task) & Q(pen_layer=False)).count()
                    pen_layer_false_rate_previous = pen_layer_false_count_previous / open_success_count_previous
                    validate_data["pen_layer_false_rate_previous"] = pen_layer_false_rate_previous

                    validate_data[
                        "is_pen_layer_false_rate_higher"] = True if pen_layer_false_rate > pen_layer_false_rate_previous else False

                    instance_false_count = ValidateData.objects.filter(
                        Q(task=task) & Q(instance=False)).count()
                    instance_false_rate = instance_false_count / open_success_count
                    validate_data["instance"] = instance_false_rate

                    instance_false_count_previous = ValidateData.objects.filter(
                        Q(task=previous_task) & Q(instance=False)).count()
                    instance_false_rate_previous = instance_false_count_previous / open_success_count_previous
                    validate_data["instance_false_rate_previous"] = instance_false_rate_previous

                    validate_data[
                        "is_instance_false_rate_higher"] = True if instance_false_rate > instance_false_rate_previous else False

                    # layer_is_finite_false_data
                    # 本次失败，上次成功case
                    layer_is_finite_false_data = ValidateData.objects.filter(
                        Q(task=task) & Q(layer_is_finite=False))
                    for layer_is_finite_false_d in layer_is_finite_false_data:
                        try:
                            per_layer_is_finite_false_d_previous = ValidateData.objects.get(
                                Q(task=previous_task) & Q(file=layer_is_finite_false_d.file))
                            if per_layer_is_finite_false_d_previous.layer_is_finite:
                                data["performance_data"]["case_detail"]["validate"]["layer_is_finite"][
                                    "falsebuttrue"].append(
                                    {
                                        "file": layer_is_finite_false_d.file.file_name,
                                        "file_path": os.path.join(file_base_dir,
                                                                  layer_is_finite_false_d.file.file_path),
                                        "type": "layer_is_finite",
                                        "validate_id": layer_is_finite_false_d.id
                                    }
                                )
                        except ValidateData.DoesNotExist:
                            pass
                    # 上次失败，本次成功case
                    layer_is_finite_false_data_previous = ValidateData.objects.filter(
                        Q(task=previous_task) & Q(layer_is_finite=False))
                    for layer_is_finite_false_d_previous in layer_is_finite_false_data_previous:
                        try:
                            layer_is_finite_false_d = ValidateData.objects.get(
                                Q(task=task) & Q(file=layer_is_finite_false_d_previous.file))
                            if layer_is_finite_false_d.layer_is_finite:
                                data["performance_data"]["case_detail"]["validate"]["layer_is_finite"][
                                    "trueandfalse"].append(
                                    {
                                        "file": layer_is_finite_false_d_previous.file.file_name,
                                        "file_path": os.path.join(file_base_dir,
                                                                  layer_is_finite_false_d_previous.file.file_path),
                                        "type": "layer_is_finite",
                                        "validate_id": layer_is_finite_false_d_previous.id
                                    }
                                )
                        except ValidateData.DoesNotExist:
                            pass

                    # text
                    # 本次失败，上次成功case
                    text_false_data = ValidateData.objects.filter(
                        Q(task=task) & Q(text_layer=False))
                    for text_false_d in text_false_data:
                        try:
                            text_false_d_previous = ValidateData.objects.get(
                                Q(task=previous_task) & Q(file=text_false_d.file))
                            if text_false_d_previous.text_layer:
                                data["performance_data"]["case_detail"]["validate"]["text"][
                                    "falsebuttrue"].append(
                                    {
                                        "file": text_false_d.file.file_name,
                                        "file_path": os.path.join(file_base_dir,
                                                                  text_false_d.file.file_path),
                                        "type": "text",
                                        "validate_id": text_false_d.id
                                    }
                                )
                        except ValidateData.DoesNotExist:
                            pass
                    # 上次失败，本次成功case
                    text_false_data_previous = ValidateData.objects.filter(
                        Q(task=previous_task) & Q(text_layer=False))
                    for text_false_d_previous in text_false_data_previous:
                        try:
                            text_false_d = ValidateData.objects.get(
                                Q(task=task) & Q(file=text_false_d_previous.file))
                            if text_false_d.text_layer:
                                data["performance_data"]["case_detail"]["validate"]["text"][
                                    "trueandfalse"].append(
                                    {
                                        "file": text_false_d_previous.file.file_name,
                                        "file_path": os.path.join(file_base_dir,
                                                                  text_false_d_previous.file.file_path),
                                        "type": "text",
                                        "validate_id": text_false_d_previous.id
                                    }
                                )
                        except ValidateData.DoesNotExist:
                            pass

                    # rootText
                    # 本次失败，上次成功case
                    rootText_false_data = ValidateData.objects.filter(
                        Q(task=task) & Q(roottextstyle=False))
                    for rootText_false_d in rootText_false_data:
                        try:
                            rootText_false_d_previous = ValidateData.objects.get(
                                Q(task=previous_task) & Q(file=rootText_false_d.file))
                            if rootText_false_d_previous.roottextstyle:
                                data["performance_data"]["case_detail"]["validate"]["rootText"][
                                    "falsebuttrue"].append(
                                    {
                                        "file": rootText_false_d.file.file_name,
                                        "file_path": os.path.join(file_base_dir,
                                                                  rootText_false_d.file.file_path),
                                        "type": "rootText",
                                        "validate_id": rootText_false_d.id
                                    }
                                )
                        except ValidateData.DoesNotExist:
                            pass

                    # 上次失败，本次成功case
                    rootText_false_data_previous = ValidateData.objects.filter(
                        Q(task=previous_task) & Q(roottextstyle=False))
                    for rootText_false_d_previous in rootText_false_data_previous:
                        try:
                            rootText_false_d = ValidateData.objects.get(
                                Q(task=task) & Q(file=rootText_false_d_previous.file))
                            if rootText_false_d.roottextstyle:
                                data["performance_data"]["case_detail"]["validate"]["rootText"][
                                    "trueandfalse"].append(
                                    {
                                        "file": rootText_false_d_previous.file.file_name,
                                        "file_path": os.path.join(file_base_dir,
                                                                  rootText_false_d_previous.file.file_path),
                                        "type": "rootText",
                                        "validate_id": rootText_false_d_previous.id
                                    }
                                )
                        except ValidateData.DoesNotExist:
                            pass

                    # pen
                    # 本次失败，上次成功case
                    pen_false_data = ValidateData.objects.filter(
                        Q(task=task) & Q(pen_layer=False))
                    for pen_false_d in pen_false_data:
                        try:
                            pen_false_d_previous = ValidateData.objects.get(
                                Q(task=previous_task) & Q(file=pen_false_d.file))
                            if pen_false_d_previous.pen_layer:
                                data["performance_data"]["case_detail"]["validate"]["pen"][
                                    "falsebuttrue"].append(
                                    {
                                        "file": pen_false_d.file.file_name,
                                        "file_path": os.path.join(file_base_dir,
                                                                  pen_false_d.file.file_path),
                                        "type": "pen",
                                        "validate_id": pen_false_d.id
                                    }
                                )
                        except ValidateData.DoesNotExist:
                            pass

                    # 上次失败，本次成功case
                    pen_false_data_previous = ValidateData.objects.filter(
                        Q(task=previous_task) & Q(pen_layer=False))
                    for pen_false_d_previous in pen_false_data_previous:
                        try:
                            pen_false_d = ValidateData.objects.get(
                                Q(task=task) & Q(file=pen_false_d_previous.file))
                            if pen_false_d.pen_layer:
                                data["performance_data"]["case_detail"]["validate"]["pen"][
                                    "trueandfalse"].append(
                                    {
                                        "file": pen_false_d_previous.file.file_name,
                                        "file_path": os.path.join(file_base_dir,
                                                                  pen_false_d_previous.file.file_path),
                                        "type": "pen",
                                        "validate_id": pen_false_d_previous.id
                                    }
                                )
                        except ValidateData.DoesNotExist:
                            pass

                    # instance
                    # 本次失败，上次成功case
                    instance_false_data = ValidateData.objects.filter(
                        Q(task=task) & Q(instance=False))
                    for instance_false_d in instance_false_data:
                        try:
                            instance_false_d_previous = ValidateData.objects.get(
                                Q(task=previous_task) & Q(file=instance_false_d.file))
                            if instance_false_d_previous.instance:
                                data["performance_data"]["case_detail"]["validate"]["instance"][
                                    "falsebuttrue"].append(
                                    {
                                        "file": instance_false_d.file.file_name,
                                        "file_path": os.path.join(file_base_dir,
                                                                  instance_false_d.file.file_path),
                                        "type": "instance",
                                        "validate_id": instance_false_d.id
                                    }
                                )
                        except ValidateData.DoesNotExist:
                            pass

                    # 上次失败，本次成功case
                    instance_false_data_previous = ValidateData.objects.filter(
                        Q(task=previous_task) & Q(instance=False))
                    for instance_false_d_previous in instance_false_data_previous:
                        try:
                            instance_false_d = ValidateData.objects.get(
                                Q(task=task) & Q(file=instance_false_d_previous.file))
                            if instance_false_d.instance:
                                data["performance_data"]["case_detail"]["validate"]["instance"][
                                    "trueandfalse"].append(
                                    {
                                        "file": instance_false_d_previous.file.file_name,
                                        "file_path": os.path.join(file_base_dir,
                                                                  instance_false_d_previous.file.file_path),
                                        "type": "instance",
                                        "validate_id": instance_false_d_previous.id
                                    }
                                )
                        except ValidateData.DoesNotExist:
                            pass

            data["performance_data"]["overview"]["validate_data"] = validate_data
            content = code_status["0"]
            content["data"] = data
            return HttpResponse(json.dumps(content), content_type="application/json")

        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")


def download_validate(request, validate_id):
    if request.method == "GET":
        try:
            if not validate_id.isdigit():
                content = code_status["4"]
                content["data"] = ""
                return HttpResponse(json.dumps(content), content_type="application/json")
            try:
                validate = ValidateData.objects.get(id=validate_id)
            except PerformanceTask.DoesNotExist as e:
                content = code_status["3"]
                content["data"] = str(e)
                return HttpResponse(json.dumps(content), content_type="application/json")

            data = {}
            validate_data = validate.validate_data
            data["validate_data"] = validate_data
            content = code_status["0"]
            content["data"] = data
            return HttpResponse(json.dumps(content), content_type="application/json")

        except Exception as e:
            content = code_status["1"]
            content["data"] = str(e)
            return HttpResponse(json.dumps(content), content_type="application/json")
    else:
        content = code_status["5"]
        content["data"] = ""
        return HttpResponse(json.dumps(content), content_type="application/json")
