## 运行环境隔离

通过读取环境变量("QUALITY_PLATFORM_ENV"),确认应该读取哪个配置文件。


```python
# settings.py
CURRENT_ENV = os.getenv('QUALITY_PLATFORM_ENV')
if CURRENT_ENV == 'prod':
    from quality_platform_backend.envs.pro_settings import *
    print("当前环境：PROD")
elif CURRENT_ENV == 'dev':
    from quality_platform_backend.envs.dev_settings import *
    print("当前环境：DEV")
else:
    from quality_platform_backend.envs.local_settings import *
    print("当前环境：LOCAL")
```

在setting的同级目录，存放了三个配置文件和一个模版文件

> 每个配置文件记录该环境的特殊配置，如数据库、celery、debug开关等。

```
quality_platform_backend/
├── settings.py
├── envs
│   ├── pro_settings.py
│   ├── dev_settings.py
│   └── loacl_settings.py
│   └── loacl_template_settings.py
```



同样，celery文件也使用相同的方式来判断环境

```python
# celery.py
CURRENT_ENV = os.getenv('QUALITY_PLATFORM_ENV')
if CURRENT_ENV == 'prod':
    app = Celery('quality_platform_backend', broker='redis://:Password123@redis@127.0.0.1:6379/1')
    print("当前环境：PROD")
elif CURRENT_ENV == 'dev':
    app = Celery('quality_platform_backend', broker='redis://:Password123@redis@127.0.0.1:6379/2')
    print("当前环境：DEV")
else:
    app = Celery('quality_platform_backend', broker='redis://:Password123@redis@127.0.0.1:6379/2')
    print("当前环境：LOCAL")
```

## uWSGI配置
通过uwsgi ini方式去启动项目，配置两套ini文件，分别为prod和dev

|     | prod                        | dev                                     |
|------|---------------------------|----------------------------------------|
| 项目服务（uwsgi） | 8001  | 8002 |

> dev环境和prod和在端口和项目地址上有区别，实际部署时候需要注意修改相关参数

```ini
# prod
[uwsgi]
#使用 Nginx 连接时使用，Django程序所在服务器地址
#socket=192.168.63.132:8001

#直接做 Web 服务器使用，Django程序所在服务器地址(以上两者二选一)
socket=0.0.0.0:8001

#项目目录
chdir=/QA/quality-platform-backend/prod/quality-platform-backend/

#项目中wsgi.py文件的目录，相对于项目目录
wsgi-file=quality_platform_backend/wsgi.py

# 进程数
processes=5

# uwsgi服务器的角色
master=True

# 存放进程编号的文件
pidfile=/QA/quality-platform-backend/prod/quality-platform-backend/pid/quality-platform-backend.pid

# 日志文件，因为uwsgi可以脱离终端在后台运行，日志看不见。我们以前的runserver是依赖终端的
daemonize=/QA/quality-platform-backend/prod/quality-platform-backend/logs/server.log

# 指定依赖的虚拟环境, 路径到虚拟环境的名字即可(可以命令查看 which python)
virtualenv=/QA/quality-platform-backend/venv
home=/QA/quality-platform-backend/venv

```

## nginx 配置
同样，在nginx中也对prod和dev都进行了配置。
> 也是在端口和项目地址上的区别

```json
server {
    listen       8006;
    server_name  qa.mastergo.com;
    location /media  {
        alias /QA/quality-platform-backend/prod/quality-platform-backend/media;
    }
    location /static {
        alias /QA/quality-platform-backend/prod/quality-platform-backend/static;
    }
    location / {
              include uwsgi_params;
              uwsgi_pass 127.0.0.1:8001;
              uwsgi_ignore_client_abort on;
        }
}
```

## 启动脚本

在启动脚本中，设置了 action（动作）和 env（环境）的参数指定。

通过指定的环境，可以在脚本中临时设置QUALITY_PLATFORM_ENV的值，从而知道启动哪份配置文件和settings.py

```sh
#!/bin/bash

HOME=$(dirname $(dirname $(readlink -f "$0")))
echo "start server at $HOME..."

while getopts ":a:e:" opt; do
case $opt in
    a)
        action=$OPTARG
        ;;
    e)
        server_env=$OPTARG
        ;;
    :)
        echo "Options -$OPTARG requires an argument."
        exit 1
        ;;
    ?)
        echo "Invalid option: -$OPTARG"
        exit 1
        ;;
esac
done

if [ "$action" != "start" ] && [ "$action" != "stop" ] && [ "$action" != "restart" ]
then
    echo "Invalid action!"
    echo "Use:"
    echo "sh server.sh -a start/stop/restart"
    exit 1
fi

pidfile=$HOME/pid/quality-platform-backend.pid

if [ "$action" = "restart" ] || [ "$action" = "stop" ]
then
    echo "Stopping server..."
    if [ ! -f $pidfile ] && [ "$action" = "stop" ]
    then
        echo "No $pidfile file!"
        exit 1
    fi
    pid=`cat $pidfile`
    echo "停止进程"
    kill -9 $pid

    sleep 10
fi



if [ "$action" = "restart" ] || [ "$action" = "start" ]
then
    export QUALITY_PLATFORM_ENV=$server_env
    echo "set QUALITY_PLATFORM_ENV: QUALITY_PLATFORM_ENV=$QUALITY_PLATFORM_ENV"

    if [ "$QUALITY_PLATFORM_ENV" = "prod" ]
    then
        echo "uwsgi --ini conf/uwsgi.ini"
        uwsgi --ini conf/uwsgi.ini
    else
        echo "uwsgi --ini conf/uwsgi_dev.ini"
        uwsgi --ini conf/uwsgi_dev.ini
    fi

    sleep 5
fi

echo "done"


```