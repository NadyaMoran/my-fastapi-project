import os
import sqlite3
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel

# В Docker WORKDIR=/app, поэтому "data" -> /app/data (том)
DATA_DIR = os.getenv("DATA_DIR", "data")
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "todo.db")

app = FastAPI(title="ToDo Service", version="1.0.0")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_db()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            completed INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.commit()
    conn.close()


init_db()


class ItemCreate(BaseModel):
    title: str
    description: Optional[str] = None
    completed: bool = False


class ItemUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    completed: Optional[bool] = None


class Item(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    completed: bool


def row_to_item(row: sqlite3.Row) -> Item:
    return Item(
        id=row["id"],
        title=row["title"],
        description=row["description"],
        completed=bool(row["completed"]),
    )


@app.post("/items", response_model=Item, status_code=201)
def create_item(item: ItemCreate):
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO items (title, description, completed) VALUES (?, ?, ?)",
        (item.title, item.description, int(item.completed)),
    )
    conn.commit()
    item_id = cur.lastrowid
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    conn.close()
    return row_to_item(row)


@app.get("/items", response_model=List[Item])
def list_items():
    conn = get_db()
    rows = conn.execute("SELECT * FROM items ORDER BY id").fetchall()
    conn.close()
    return [row_to_item(r) for r in rows]


@app.get("/items/{item_id}", response_model=Item)
def get_item(item_id: int):
    conn = get_db()
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return row_to_item(row)


@app.put("/items/{item_id}", response_model=Item)
def update_item(item_id: int, item: ItemUpdate):
    conn = get_db()
    existing = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if existing is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Item not found")

    data = item.model_dump(exclude_unset=True)
    if not data:
        conn.close()
        return row_to_item(existing)

    fields = []
    values = []
    for key, value in data.items():
        fields.append(f"{key} = ?")
        values.append(int(value) if key == "completed" else value)
    values.append(item_id)

    conn.execute(f"UPDATE items SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    conn.close()
    return row_to_item(row)


@app.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int):
    conn = get_db()
    cur = conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
    conn.commit()
    deleted = cur.rowcount
    conn.close()
    if deleted == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return Response(status_code=204)