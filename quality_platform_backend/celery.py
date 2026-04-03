# coding:utf-8
from __future__ import absolute_import, unicode_literals
import os
from celery import Celery
from kombu import Queue


# 指定Django默认配置文件模块
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_platform_backend.settings')

# 为我们的项目myproject创建一个Celery实例。这里不指定broker容易出现错误。
CURRENT_ENV = os.getenv('QUALITY_PLATFORM_ENV')
if CURRENT_ENV == 'prod':
    app = Celery('quality_platform_backend', broker='redis://:Password123@redis@127.0.0.1:6379/1')
    print("当前环境：PROD")
elif CURRENT_ENV == 'dev':
    app = Celery('quality_platform_backend', broker='redis://:Password123@redis@127.0.0.1:6379/2')
    print("当前环境：DEV")
else:
    app = Celery('quality_platform_backend', broker='redis://:Password123@redis@127.0.0.1:6379/*')
    print("当前环境：LOCAL")


# 路由
app.conf.task_routes = {'trouble_shoot.tasks.go_fetch_log_task': {'queue': 'trouble_shoot_queue'}}
# 配置默认队列， 若存在没有指定路由的， 将指定给默认队列
app.conf.task_default_queue = 'default'
app.conf.task_queues = (
    Queue('default', routing_key='default'),
    Queue('trouble_shoot_queue', routing_key='trouble_shoot_queue'),
)
app.conf.task_default_exchange = 'tasks'
app.conf.task_default_exchange_type = 'topic'
app.conf.task_default_routing_key = 'default'


# 这里指定从django的settings.py里读取celery配置
app.config_from_object('django.conf:settings')

# 自动从所有已注册的django app中加载任务
app.autodiscover_tasks()


# 用于测试的异步任务
@app.task(bind=True)
def debug_task(self):
    print('Request: {0!r}'.format(self.request))