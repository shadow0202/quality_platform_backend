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

