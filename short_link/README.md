# 短链接管理API

## 初始化

`python init.py`

## 本地启动

`uvicorn main:app --reload`

## 服务器启动

```
cd /path/to/short_link
ps -ef | grep uvicorn | grep -v grep | awk '{print $2}' | xargs kill
nohup uvicorn --workers 4 main:app > /dev/null 2>&1 &
```
``