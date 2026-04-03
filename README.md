# 质量平台通用能力后台服务

## 一、基本信息
### 1.1 基本信息

|     | 线上服                        | 测试服                                     |
|------|---------------------------|----------------------------------------|
| 项目目录 | /QA/quality-platform-backend/prod | /QA/quality-platform-backend/dev |
| 端口（nginx） | [8006](http://182.92.237.159:8006)  | [8009](http://182.92.237.159:8009) |
| 项目服务（uwsgi） | 8001  | 8002 |
| 数据库 | eval_platform  | eval_platform_dev |
| celery-redis 表号 | 1  | 2 |

### 1.2 项目部署

> 具体的部署信息和环境配置参考 conf/readme.md

#### 1.2.1 部署方式
项目采用 uwsgi + nginx 方式进行部署

uwsgi 和 nginx 都有两份配置文件，分别指向线上和测试服
- conf/quality_platform_backend.conf
- conf/quality_platform_backend_dev.conf
- conf/uwsgi.conf
- conf/uwsgi_dev.conf

尽可能不要修改其中内容

***

#### 1.2.2 启动

<b>服务启动<b>

> **注意!!!**
> 
> prod环境和dev环境的配置不要动，个人调试需要复制一份 local_settings_templates.py 为  local_settings.py, 然后修改里面的数据库配置和celery配置！


启动配置单独的启动脚本
- script/server.sh

配置两个必填参数
- -a：action，start/stop/restart
- -e：env，pro/dev/其他

```shell
sh script/server.sh -a start -e prod
```

> 本地调试依旧可以使用 python3 manage.py runserver 方式启动

<b>celery启动<b>

nohup方式，后期调整到pm2或者systemd中

```shell
# woker启动
nohup celery -A quality-platform-backend worker --loglevel=info > ./logs/celery_worker.log 2>&1 &

# celery-beat
nohup celery -A quality-platform-backend beat -l INFO --scheduler django_celery_beat.schedulers:DatabaseScheduler > ./logs/celery_beat.log 2>&1 &

# flower启动
nohup celery  -A quality-platform-backend flower > ./logs/celery_flower.log 2>&1 &

```


## 二、业务测试工具
### 2.1 数据交换项目
#### 功能
- 创建性能/评测任务
- 查看任务详情
- 生成测试报告
- 测试数据管理
- [接口文档](https://jwzg.feishu.cn/docx/GuoXdoBRooSYvbxd4JlcEMC1nbf?from=space_persnoal_filelist
)
- [使用说明](https://jwzg.feishu.cn/drive/folder/fldcnzyuXVgTidMcbTHwrnaLACW)

## 三、测试工具
### 3.1 短链接生成工具
- [体验地址](https://qa.mastergo.com:3001/ie/tool/shortConnect)

### 3.2 Jira统计自动通知
- [体验地址](https://qa.mastergo.com:3001/tool/rebot)
- [接口文档](https://jwzg.feishu.cn/docx/KB3kdoY6rovhBmx8hgrcX2nYnRg)
- 功能：
    - 创建项目通知，类型可选oncall和内测缺陷
    - 每天早上9点定时向webhook发送bug统计数据
    - 发送格式：
    ```
    2023-03-07 C++ SDK日报 - Oncall_线上Bug
    1. 昨日新增: 5
    2. 处理中: 25
    3. 总数: 129
    4. oncall经办人分布: {'jerry.zhuang': 1, 'David': 27, '刘延兴': 1, '李树松': 13, '刘书华': 21, '戚京翔': 8, '夏德冰': 6, '盖勇会': 6, '李俊': 10, '顾振民': 1, '鲍贺星': 24, '崔庄': 1, '李梓杨': 1, '王欢': 1, '刘伟': 6, '秦涛': 1, '白思亮': 1}
    5. 链接:  https://jira-software.mastergo.com
    ```

### 3.3 jira状态同步工具
- [体验地址](https://qa.mastergo.com:3001/tools/jira)
- [接口文档](https://jwzg.feishu.cn/docx/KB3kdoY6rovhBmx8hgrcX2nYnRg)
- 功能：
    - 每日定时运行jira同步任务
    - 任务内容可视化
    - 手动触发执行任务

### 3.4 测试设备管理
- 暂停

### 3.5 排查平台
- [排查平台一期的实现和使用](https://jwzg.feishu.cn/docx/VvuGdkV3NocTWlxCYxgcrIfsnrf)
- [接口文档](https://jwzg.feishu.cn/docx/X4PLd0VVnoLjpVxgnZcc42UVnp2)

### 3.6 日报
- 暂停

## 四. 常用能力接入
##### 1. 定时任务
- [django-apscheduler](https://pypi.org/project/django-apscheduler/)
- [django-celery-beat](https://github.com/celery/django-celery-beat)

##### 2. 异步任务
- celery
  - 中间件: 182.92.237.159/redis
  - [文档](https://docs.celeryq.dev/en/latest/index.html)

##### 3. 日志
- [logging](https://docs.python.org/zh-cn/3/library/logging.html), logger如下
```python
    'loggers': {
        'mglog': {
            'handlers': ['console', 'mglog'],
            'level': 'INFO',
            'propagate': True,
        },
        'django': {
            'handlers': ['sysconsole', 'system'],
            'level': 'INFO',
            'propagate': False,
        },
    }
```