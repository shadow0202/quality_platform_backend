import copy
import json
import logging
import os
from json import JSONDecodeError

import requests
import subprocess

from common.code_status import mg_file_transform_status
from common.log import setup_logger
from quality_platform_backend.settings import MEDIA_ROOT, BASE_DIR
from trouble_shoot.models import LayerData, Task

CELERY_LOGPATH = os.path.join(BASE_DIR, 'trouble_shoot', 'celerylogs')


class MGFIleTools:
    def __init__(self, file_key, task_id):
        self.file_key = file_key
        self.task_id = task_id
        self.task = Task.objects.get(id=task_id)
        if self.task.env == "0":
            self.url = "https://mastergo.com/data/%s" % file_key
        else:
            self.url = "https://dev.mastergo.com/data/%s" % file_key

        logpath = os.path.join(CELERY_LOGPATH, "fetch_layer_data")
        loggername = setup_logger(logpath)
        self.logger = logging.getLogger(loggername)
        self.logger.info("begin download mg_file, task_id:%s, fileKey: %s" % (task_id, file_key))

        # 原始turtle文件
        self.mg_file_dir = os.path.join(MEDIA_ROOT, "mg_files", "turtle")
        # 解压后的json文件
        self.json_dir = os.path.join(MEDIA_ROOT, "mg_files", "json")
        try:
            if not os.path.isdir(self.mg_file_dir):
                os.makedirs(self.mg_file_dir)
            if not os.path.isdir(self.json_dir):
                os.makedirs(self.json_dir)
        except FileExistsError:
            self.logger.exception("创建目录异常")

    def download_mg_file(self):
        try:
            self.logger.info("开始请求下载文件: %s" % self.file_key)
            self.logger.info("修改任务的拉取layer的状态：downloading")
            self.task.fetch_layer_status = "0"
            self.task.save(update_fields=["fetch_layer_status"])
            res = requests.get(self.url)
            with open(os.path.join(self.mg_file_dir, self.file_key + "_" + str(self.task_id)), "wb") as f:
                f.write(res.content)
            self.logger.info("下载完成: %s" % self.file_key)
            content = copy.deepcopy(mg_file_transform_status["0"])
            return content
        except Exception as e:
            self.logger.info("修改任务的拉取layer的状态：downloading failed")
            self.task.fetch_layer_status = "1"
            self.task.save(update_fields=["fetch_layer_status"])
            self.logger.exception("下载异常: %s, %s" % self.file_key, str(e))
            content = copy.deepcopy(mg_file_transform_status["1"])
            return content

    def transform_file(self):
        download_status = self.download_mg_file()
        try:
            if download_status["mg_file_transform_code"] == 0:
                self.logger.info("修改任务的拉取layer的状态：turtle to json")
                self.task.fetch_layer_status = "2"
                self.task.save(update_fields=["fetch_layer_status"])
                turtle_path = os.path.join(BASE_DIR, "common", "turtle")
                status, output = subprocess.getstatusoutput(turtle_path + ' --json %s --output %s' % (
                    os.path.join(self.mg_file_dir, self.file_key + "_" + str(self.task_id)),
                    os.path.join(self.json_dir, self.file_key + "_" + str(self.task_id) + ".json")))
                self.logger.info(output)
                if status == 0:
                    content = copy.deepcopy(mg_file_transform_status["4"])
                    self.logger.info("transform_file success, task_id: %s" % str(self.task_id))
                    return content
                else:
                    self.logger.info("修改任务的拉取layer的状态：turtle to json failed")
                    self.task.fetch_layer_status = "3"
                    self.task.save(update_fields=["fetch_layer_status"])
                    content = copy.deepcopy(mg_file_transform_status["5"])
                    self.logger.exception("transform_file failed, file_key: %s" % str(self.file_key))
                    return content
            else:
                return download_status
        except Exception as e:
            self.logger.info("修改任务的拉取layer的状态：turtle to json failed")
            self.task.fetch_layer_status = "3"
            self.task.save(update_fields=["fetch_layer_status"])
            content = copy.deepcopy(mg_file_transform_status["5"])
            self.logger.exception("transform_file failed, file_key:%s, %s" % (str(self.file_key), str(e)))
            return content

    def load_json(self):
        transform_status = self.transform_file()
        try:
            if transform_status["mg_file_transform_code"] == 4:
                self.logger.info("修改任务的load json的状态：load json")
                self.task.fetch_layer_status = "4"
                self.task.save(update_fields=["fetch_layer_status"])
                s = ""
                for line in open(os.path.join(self.json_dir, self.file_key + "_" + str(self.task_id) + ".json"), 'r',
                                 encoding='utf-8'):
                    if not line.strip().endswith('\\\\",'):
                        line = line.replace('\\\\"', '\\"')
                    if line.strip().endswith('\\\\"\\\\",'):
                        line = line.replace('\\\\"\\\\",', '\\"\\\\",')
                    s += line
                res = ''.join(s).replace('\n', '')
                try:
                    json_res = json.loads(res, strict=False)
                    content = copy.deepcopy(mg_file_transform_status["2"])
                    content["data"] = json_res
                    self.logger.info("load_json success, task_id:%s" % str(self.task_id))
                except JSONDecodeError:
                    self.logger.info("修改任务的load json的状态：load json failed")
                    self.task.fetch_layer_status = "5"
                    self.task.save(update_fields=["fetch_layer_status"])
                    content = copy.deepcopy(mg_file_transform_status["3"])
                    content["data"] = "JSONDecodeError"
                    self.logger.exception("load_json failed, task_id:%s, JSONDecodeError" % str(self.task_id))
                return content
            else:
                return transform_status
        except Exception as e:
            self.logger.info("修改任务的load json的状态：load json failed")
            self.task.fetch_layer_status = "5"
            self.task.save(update_fields=["fetch_layer_status"])
            content = copy.deepcopy(mg_file_transform_status["3"])
            content["data"] = "load_json failed, %s" % str(e)
            self.logger.exception("load_json failed, %s" % str(e))
            return content

    @staticmethod
    def filter_by_id(mg_file_info, inheritFrom=None, styleId=None, id=None):
        params = locals()
        params.pop('mg_file_info')
        for key in params:
            if params[key] is None:
                continue
            if mg_file_info.get(key) != params[key]:
                return False
        return True

    @staticmethod
    def get_paints_by_style_id(mg_file_info, style_ids):
        try:
            paints = mg_file_info["paints"]
        except KeyError:
            paints = []
        paint_list = []
        for paint in paints:
            if paint["styleId"] in style_ids:
                paint_list.append(paint)
        return paint_list

    @staticmethod
    def get_styles_by_id(mg_file_info, layer):
        try:
            fillStyleId = layer["fillStyleId"]
        except KeyError:
            fillStyleId = None

        try:
            strokeStyleId = layer["strokeStyleId"]
        except KeyError:
            strokeStyleId = None

        try:
            effectStyleId = layer["effectStyleId"]
        except KeyError:
            effectStyleId = None

        styles = mg_file_info["styles"]
        style_list = []
        style_ids = []
        for style in styles:
            if style["id"] in [fillStyleId, strokeStyleId, effectStyleId]:
                style_ids.append(style["id"])
                style_list.append(style)
        return style_list, style_ids

    def fetch_layer_info(self):
        load_status = self.load_json()
        layer_id = self.task.layerId
        try:
            if load_status["mg_file_transform_code"] == 2:
                self.logger.info("修改任务的 fetch layer data 的状态：fetch layer data..")
                self.task.fetch_layer_status = "6"
                self.task.save(update_fields=["fetch_layer_status"])
                json_res = load_status["data"]
                if "layers" in json_res:
                    r = {
                        "layer": None,
                        "layer_styles": None,
                        "layer_paints": None,
                        "component": None,
                        "component_styles": None,
                        "component_paints": None,
                    }

                    layers = list(filter(lambda x: self.filter_by_id(x, id=layer_id), json_res["layers"]))
                    if len(layers) == 0:
                        self.logger.info("无此layer, layerId:%s" % layer_id)
                    else:
                        layer = layers[0]
                        r["layer"] = layer
                        try:
                            isInstance = layer["layer"]["group"]["isInstance"]
                        except KeyError:
                            isInstance = "false"
                        if isInstance == "true":
                            inheritFrom = layer["inheritFrom"]
                            com_layers = list(
                                filter(lambda x: self.filter_by_id(x, id=inheritFrom), json_res["layers"]))
                            if len(layers) == 0:
                                self.logger.info("没有查询到组件信息")
                            else:
                                com_layer = com_layers[0]
                                r["component"] = com_layer
                                style_list, style_ids = self.get_styles_by_id(json_res, com_layer)
                                panints_list = self.get_paints_by_style_id(json_res, style_ids)
                                r["component_styles"] = style_list
                                r["component_paints"] = panints_list

                            style_list, style_ids = self.get_styles_by_id(json_res, layer)
                            panints_list = self.get_paints_by_style_id(json_res, style_ids)
                            r["layer_styles"] = style_list
                            r["layer_paints"] = panints_list
                        else:
                            style_list, style_ids = self.get_styles_by_id(json_res, layer)
                            panints_list = self.get_paints_by_style_id(json_res, style_ids)
                            r["layer_styles"] = style_list
                            r["layer_paints"] = panints_list
                    ld = LayerData()
                    ld.layerData = r
                    ld.task = self.task
                    ld.status = "0"
                    ld.save()
                self.logger.info("修改任务的 fetch layer data 的状态：fetch layer data success")
                self.task.fetch_layer_status = "8"
                self.task.save(update_fields=["fetch_layer_status"])
                content = copy.deepcopy(mg_file_transform_status["6"])
                self.logger.info("fetch layer data success")
                return content
            else:
                return load_status
        except Exception as e:
            self.logger.info("修改任务的 fetch layer data 的状态：fetch layer data failed")
            self.task.fetch_layer_status = "7"
            self.task.save(update_fields=["fetch_layer_status"])
            content = copy.deepcopy(mg_file_transform_status["7"])
            self.logger.exception("fetch layer data failed, %s" % str(e))
            return content
