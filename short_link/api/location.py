import curd

from short_link import database
from short_link._fastapi import app

from fastapi.responses import RedirectResponse, PlainTextResponse


@app.get("/s/{short}")
async def location(short: str):
    with database.SessionLocation() as session:
        data = curd.get_with_short(session=session, short=short)
        if data is not None:
            return RedirectResponse(data.url, 302)

    return PlainTextResponse("404 Page Not Found", 404)
