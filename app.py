import os
import json
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))
import httpx
from contextlib import asynccontextmanager
from tempfile import TemporaryDirectory
from typing import Literal
import database
from typing import Annotated
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from database import init_db, add_memory, get_memories, store_import
from retrieval import rank_memories
from connections import import_records
from seed import seed_demo
from places import PlacesRequest, NearbyRequest, demo_places, recommend_places, nearby_places


@asynccontextmanager
async def lifespan(app):
    if os.getenv("RECALL_DEMO_MODE") == "1":
        # A public demo must never open the private database.
        original_path = database.db_path
        with TemporaryDirectory() as folder:
            database.db_path = Path(folder) / "demo.db"
            try:
                seed_demo()
                yield
            finally:
                database.db_path = original_path
    else:
        init_db()
        yield


app = FastAPI(title="Recall", version="0.4.0", lifespan=lifespan)


class MemoryInput(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    source: str = Field(min_length=1, max_length=200)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).with_name("static") / "index.html")


@app.get("/memory", include_in_schema=False)
def memory_page():
    return FileResponse(Path(__file__).with_name("static") / "memory.html")


@app.get("/markets", include_in_schema=False)
def markets_page():
    return FileResponse(Path(__file__).with_name("static") / "markets.html")


Source = Literal["all", "chatgpt", "claude", "places", "markets", "notes"]


def memory_source(memory):
    source = memory["source"]
    for prefix, name in [("ChatGPT |", "chatgpt"), ("Claude |", "claude"),
                         ("Places |", "places"), ("Market journal:", "markets")]:
        if source.startswith(prefix):
            return name
    return "notes"


def memories_from(source):
    memories = get_memories()
    return [m for m in memories if source == "all" or memory_source(m) == source]


@app.get("/api/memories")
def list_memories(source: Source = "all",
                  limit: Annotated[int | None, Query(ge=1, le=500)] = None):
    memories = memories_from(source)
    return memories if limit is None else memories[-limit:][::-1]


@app.get("/api/memories/summary")
def memory_summary():
    counts = dict.fromkeys(["chatgpt", "claude", "places", "markets", "notes"], 0)
    for memory in get_memories():
        counts[memory_source(memory)] += 1
    return {"total": sum(counts.values()), "sources": counts}



@app.post("/api/memories", status_code=201)
def create_memory(memory: MemoryInput):
    if os.getenv("RECALL_DEMO_MODE") == "1":
        raise HTTPException(403, "Public demo is read-only.")
    try:
        return {"id": add_memory(memory.content, memory.source)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/search")
def search(q: Annotated[str, Query(min_length=1, max_length=500)],
           k: Annotated[int, Query(ge=1, le=20)] = 3, source: Source = "all"):
    if not q.strip():
        raise HTTPException(422, "Query cannot be blank.")
    return rank_memories(q, memories_from(source), k)


@app.get("/places", include_in_schema=False)
def places_page():
    return FileResponse(Path(__file__).with_name("static") / "places.html")


@app.get("/api/places/demo")
def places_demo():
    return demo_places()


@app.post("/api/places/recommend")
def places_recommend(request: PlacesRequest):
    return recommend_places(request)


@app.post("/api/places/nearby")
def places_nearby(request: NearbyRequest):
    return nearby_places(request)


class DestinationInput(BaseModel):
    address: str = Field(min_length=1, max_length=250)


@app.post("/api/places/geocode")
def geocode_destination(request: DestinationInput):
    # The key stays on the server. The public demo never spends the key's quota.
    key = os.getenv("GEOAPIFY_API_KEY")
    if not key or os.getenv("RECALL_DEMO_MODE") == "1":
        raise HTTPException(503, "Address search is not configured. Use coordinates or click the map.")
    address = request.address.strip()
    if not address:
        raise HTTPException(422, "Enter an address.")
    try:
        response = httpx.get("https://api.geoapify.com/v1/geocode/search", params={
            "text": address, "format": "json", "limit": 5, "apiKey": key
        }, timeout=8)
        response.raise_for_status()
        results = response.json()["results"]
        return [{"label": row["formatted"], "lat": row["lat"], "lng": row["lon"]}
                for row in results]
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise HTTPException(502, "Address lookup unavailable. Try coordinates or click the map.")


@app.get("/connections", include_in_schema=False)
def connections_page():
    return FileResponse(Path(__file__).with_name("static") / "connections.html")


@app.get("/api/connections")
def connection_status():
    keys = {"OpenAI": "OPENAI_API_KEY", "Anthropic": "ANTHROPIC_API_KEY",
            "Gemini": "GEMINI_API_KEY", "Geoapify": "GEOAPIFY_API_KEY",
            "Pinterest": "PINTEREST_ACCESS_TOKEN"}
    demo = os.getenv("RECALL_DEMO_MODE") == "1"
    return {"demo": demo, "configured": {name: bool(os.getenv(key)) and not demo
                                           for name, key in keys.items()}}


@app.post("/api/connections/import/{provider}")
async def import_history(provider: str, request: Request):
    if os.getenv("RECALL_DEMO_MODE") == "1":
        raise HTTPException(403, "Private history imports are disabled in the public demo.")
    # Limit uploads before parsing. Never send conversation contents to another provider.
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > 25 * 1024 * 1024:
            raise HTTPException(413, "Maximum file size is 25 MB.")
    try:
        chats = json.loads(body)
        records = import_records(provider, chats)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise HTTPException(422, "Invalid or unsupported conversation export.") from exc
    return store_import(records)
