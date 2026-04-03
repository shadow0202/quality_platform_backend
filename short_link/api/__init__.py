from short_link._fastapi import app


@app.get("/")
async def root():
    return {"message": "Hello World"}
