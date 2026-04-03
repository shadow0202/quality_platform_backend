# 接口状态码
code_status = {
    "0": {"code": 0, "msg": "success"},
    "1": {"code": 1, "msg": "后台处理失败"},
    "2": {"code": 2, "msg": "获取数据为空"},
    "3": {"code": 3, "msg": "参数不存在"},
    "4": {"code": 4, "msg": "参数类型错误"},
    "5": {"code": 5, "msg": "请求方法错误"},
    "6": {"code": 6, "msg": "数据不存在"},
    "7": {"code": 7, "msg": "jira 请求数据异常"},
    "8": {"code": 8, "msg": "文件/目录操作异常"},
}

# 获取change set、ES、message 状态码

change_set_status = {
    "0": {"change_set_code": 0, "msg": "全量获取 change set 成功"},
    "1": {"change_set_code": 1, "msg": "全量获取 change set 失败"},

    "2": {"change_set_code": 2, "msg": "单次获取 change set 成功"},
    "3": {"change_set_code": 3, "msg": "单次获取 change set 失败"},

    "4": {"change_set_code": 4, "msg": "no such fileKey"},
    "5": {"change_set_code": 5, "msg": "changeset 为空"}
}

es_log_status = {
    "0": {"es_log_code": 0, "msg": "获取log成功"},
    "1": {"es_log_code": 1, "msg": "获取log失败"},
}

message_status = {
    "0": {"message_code": 0, "msg": "获取 message 成功"},
    "1": {"message_code": 1, "msg": "获取 message 失败"},
    "2": {"message_code": 2, "msg": "获取 message 成功，json格式化失败"}
}

mg_file_transform_status = {
    "0": {"mg_file_transform_code": 0, "msg": "mg file download success"},
    "1": {"mg_file_transform_code": 1, "msg": "mg file download failed"},

    "2": {"mg_file_transform_code": 2, "msg": "load json success"},
    "3": {"mg_file_transform_code": 3, "msg": "load json failed"},

    "4": {"mg_file_transform_code": 4, "msg": "turtle 解压 success"},
    "5": {"mg_file_transform_code": 5, "msg": "turtle 解压 failed"},

    "6": {"mg_file_transform_code": 6, "msg": "fetch layer success"},
    "7": {"mg_file_transform_code": 7, "msg": "fetch layer failed"},
}