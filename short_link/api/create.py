from pydantic import BaseModel

import curd

from short_link import _fastapi, database, model


class CreateRequest(BaseModel):
    url: str  # 要生成短链接的URL地址
    short: str  # 指定具体的短链接地址


@app.post("/create")
async def create(body: CreateRequest):
    with database.SessionLocation() as session:
        if curd.get_with_short(session=session, short=body.short) is not None:
            return {"code": 1, "msg": "该短链接地址已存在，请更换一个重试"}

        data = model.ShortLink()
        data.url = body.url
        data.short = body.short

        curd.save(session=session, data=data)

        return {"code": 0, "msg": "OK"}


@app.options("/create")
async def create_opt():
    return {"code": 0, "msg": "OK"}
