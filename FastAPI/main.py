from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, List
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from redis import RedisError

from src.services.redis_db import RedisService

BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "static" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        RedisService().get_redis_client()
    except RedisError:
        print("Redis не работает, приложение запущено без него")
    yield


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


class Item(BaseModel):
    name: str
    price: float


# Временное хранилище в памяти
items: dict[int, Item] = {}


def check_item(item_id: int):
    if item_id not in items:
        raise HTTPException(status_code=404, detail="Item not found")


@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    images = sorted(p.name for p in UPLOAD_DIR.iterdir() if p.suffix in (".png", ".jpg"))
    return templates.TemplateResponse(request, "index.html", {"items": items, "images": images})


# CREATE
@app.post("/items/", status_code=201)
async def create_item(item: Item):
    item_id = max(items, default=0) + 1
    items[item_id] = item
    return {"id": item_id, "item": item}


# READ
@app.get("/items/")
async def read_items():
    return items


@app.get("/items/{item_id}")
async def read_item(item_id: int):
    check_item(item_id)
    return items[item_id]


# UPDATE
@app.put("/items/{item_id}")
async def update_item(item_id: int, item: Item):
    check_item(item_id)
    items[item_id] = item
    return {"message": "Item updated", "item": item}


# DELETE
@app.delete("/items/{item_id}")
async def delete_item(item_id: int):
    check_item(item_id)
    return {"message": "Item deleted", "item": items.pop(item_id)}


# UPLOAD
@app.post("/upload/")
async def upload_files(files: Annotated[List[UploadFile], File()]):
    checked = []
    for file in files:
        content = await file.read()
        # Проверяем содержимое файла, а не только расширение
        if content.startswith(b"\x89PNG\r\n\x1a\n"):
            ext = ".png"
        elif content.startswith(b"\xff\xd8\xff"):
            ext = ".jpg"
        else:
            raise HTTPException(status_code=400, detail="Можно загружать только PNG и JPG")
        checked.append((ext, content))

    for ext, content in checked:
        (UPLOAD_DIR / f"{uuid4().hex}{ext}").write_bytes(content)

    return RedirectResponse("/", status_code=303)


if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=8000)
