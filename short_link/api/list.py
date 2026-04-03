import curd
from short_link._fastapi import app
from short_link import database


@app.get("/list")
async def list_data(short: str | None = None, page: int = 1, size: int = 10):
    with database.SessionLocation() as session:
        data = curd.get_list(session=session, short=short, page=page, size=size)

        if data is None:
            return {"code": 0, "msg": "ok", "data": []}

        return {"code": 0, "msg": "OK", "data": data}


@app.options("/list")
async def list_opt():
    return {"code": 0, "msg": "OK"}
