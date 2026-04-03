from pydantic import BaseModel
from short_link._fastapi import app
from short_link import database, curd


class RemoveRequest(BaseModel):
    short: str  # 删除的短链接


@app.post("/remove")
async def remove(body: RemoveRequest):
    with database.SessionLocation() as session:
        if curd.get_with_short(session=session, short=body.short) is None:
            return {"code": 1, "msg": "该短链接地址不存在"}

        curd.remove_with_short(session=session, short=body.short)

        return {"code": 0, "msg": "OK"}


@app.options("/remove")
async def remove_opt():
    return {"code": 0, "msg": "OK"}
