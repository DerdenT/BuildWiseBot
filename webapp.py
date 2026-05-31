# webapp.py
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse, FileResponse, RedirectResponse
import database as db
import json
import aiohttp
import config
from aiohttp_socks import ProxyConnector

app = FastAPI()

PROXY_URL = "socks5://sdKF8p:C1sWk3@147.45.87.98:8000"  # ваш прокси

@app.on_event("startup")
async def startup():
    await db.init_db()

@app.get("/")
async def index():
    return FileResponse("static/index.html")

async def get_telegram_file_url(file_id: str) -> str | None:
    try:
        connector = ProxyConnector.from_url(PROXY_URL)
        timeout = aiohttp.ClientTimeout(total=5)
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            async with session.get(
                f"https://api.telegram.org/bot{config.BOT_TOKEN}/getFile",
                params={"file_id": file_id}
            ) as resp:
                data = await resp.json()
                if data.get("ok") and data["result"].get("file_path"):
                    file_path = data["result"]["file_path"]
                    return f"https://api.telegram.org/file/bot{config.BOT_TOKEN}/{file_path}"
    except Exception:
        return None

@app.get("/api/photo/{file_id}")
async def get_photo(file_id: str):
    url = await get_telegram_file_url(file_id)
    if url:
        return RedirectResponse(url=url)
    return JSONResponse(status_code=404, content={"error": "Photo not found"})

@app.get("/api/builds")
async def get_builds(goal: str = Query("games"), search: str = Query(None)):
    builds = await db.get_builds_by_goal_sorted(goal)
    result = []
    for b in builds:
        avg = await db.get_average_rating(b['id'])
        item = {
            "id": b['id'],
            "name": b['name'],
            "goal": b['goal'],
            "description": b['description'],
            "price_rub": b['price_rub'],
            "fps_estimate": b['fps_estimate'],
            "image_id": b['image_id'],
            "components": json.loads(b['components']),
            "rating": avg
        }
        if search and search.strip():
            search_lower = search.lower()
            if (search_lower not in item['name'].lower() and
                search_lower not in item['description'].lower()):
                continue
        result.append(item)
    return JSONResponse(content=result)

@app.get("/api/build/{build_id}")
async def get_build_detail(build_id: int):
    build = await db.get_build_by_id(build_id)
    if not build:
        return JSONResponse(status_code=404, content={"error": "Not found"})
    avg = await db.get_average_rating(build_id)
    return JSONResponse(content={
        "id": build['id'],
        "name": build['name'],
        "goal": build['goal'],
        "description": build['description'],
        "price_rub": build['price_rub'],
        "fps_estimate": build['fps_estimate'],
        "image_id": build['image_id'],
        "components": json.loads(build['components']),
        "rating": avg
    })

@app.get("/api/compare")
async def compare_builds(ids: str = Query("")):
    if not ids:
        return JSONResponse(content=[])
    id_list = [int(x.strip()) for x in ids.split(",") if x.strip().isdigit()]
    result = []
    for bid in id_list:
        build = await db.get_build_by_id(bid)
        if not build:
            continue
        avg = await db.get_average_rating(bid)
        result.append({
            "id": build['id'],
            "name": build['name'],
            "goal": build['goal'],
            "price_rub": build['price_rub'],
            "fps_estimate": build['fps_estimate'],
            "rating": avg,
            "components": json.loads(build['components'])
        })
    return JSONResponse(content=result)

@app.get("/api/access/{username}")
async def check_access(username: str):
    user = await db.get_user_by_username(username)
    return JSONResponse(content={"has_access": user is not None})