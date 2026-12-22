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

from src.services.redis_db import RedisService

BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "static" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


redis_service = RedisService()


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Redis подключён" if redis_service.is_available() else "Redis недоступен")
    yield
    redis_service.connect.close()


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


class Item(BaseModel):
    id: int | None = None  # назначается сервером
    name: str
    price: float


class User(BaseModel):
    name: str
    items: list[Item] = []


# Временное хранилище в памяти
user = User(
    name="Alex",
    items=[Item(id=1, name="Ноутбук", price=900), Item(id=2, name="Мышь", price=25)],
)


def find_item(item_id: int) -> Item:
    for item in user.items:
        if item.id == item_id:
            return item
    raise HTTPException(status_code=404, detail="Item not found")


@app.get("/", response_class=HTMLResponse)
def read_root(request: Request):
    redis_service.add_visit()
    images = sorted(p.name for p in UPLOAD_DIR.iterdir() if p.suffix in (".png", ".jpg"))
    return templates.TemplateResponse(request, "index.html", {
        "user": user,
        "images": images,
        "redis_ok": redis_service.is_available(),
        "visits": redis_service.get_visits(),
    })


# CREATE
@app.post("/items/", status_code=201)
async def create_item(item: Item):
    item.id = max((i.id for i in user.items), default=0) + 1
    user.items.append(item)
    return item


# READ
@app.get("/items/")
async def read_items():
    return user.items


@app.get("/items/{item_id}")
async def read_item(item_id: int):
    return find_item(item_id)


# UPDATE
@app.put("/items/{item_id}")
async def update_item(item_id: int, item: Item):
    old = find_item(item_id)
    old.name, old.price = item.name, item.price
    return old


# DELETE
@app.delete("/items/{item_id}")
async def delete_item(item_id: int):
    item = find_item(item_id)
    user.items.remove(item)
    return {"message": "Item deleted", "item": item}


# USER
@app.get("/user/", response_model=User)
async def read_user():
    return user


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
