"""Local web interface for the existing XML conversation library."""
import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from conversation_library.manager import ConversationManager

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"
DEFAULT_DATA = ROOT / "data" / "web_demo"


class TitleInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class MessageInput(BaseModel):
    role: Literal["user", "assistant"] = "user"
    content: str = Field(min_length=1, max_length=20000)


class RevisionInput(BaseModel):
    content: str = Field(min_length=1, max_length=20000)


class PinInput(BaseModel):
    pinned: bool


def summary(conversation):
    return {
        "id": conversation.conversation_id,
        "title": conversation.title,
        "updated_at": conversation.updated_at,
        "pinned": conversation.is_pinned,
        "message_count": len(conversation.messages),
    }


def detail(conversation):
    return {
        **summary(conversation),
        "created_at": conversation.created_at,
        "active_message_id": conversation.active_message_id,
        "active_history": [asdict(m) for m in conversation.active_history()],
        "messages": [asdict(m) for m in conversation.messages],
    }


def seed_demo(manager):
    examples = [
        ("N-gram search design", [
            ("user", "How does the N-gram index improve keyword search?"),
            ("assistant", "The search engine generates character N-grams and finds candidate conversation IDs through the SQLite inverted index. It then verifies exact matches against the original XML records."),
            ("user", "How do short keywords work?"),
            ("assistant", "Unigrams and bigrams support one- and two-character queries; longer queries use trigrams. Unindexed records still fall back to XML scanning."),
        ]),
        ("XML persistence", [
            ("user", "Why store each conversation in an independent XML file?"),
            ("assistant", "Independent files simplify persistence and conversation-level updates. The XSD schema validates the structure before each save."),
        ]),
        ("Concurrency and recovery", [
            ("user", "How can concurrent updates be protected?"),
            ("assistant", "A conversation-level file lock coordinates writes. A temporary file and atomic replacement protect the stored XML during updates."),
        ]),
        ("Benchmark notes", [
            ("user", "How should we evaluate indexed retrieval?"),
            ("assistant", "Compare full scan and indexed search with the same keyword on the same dataset. Check the returned IDs and measure elapsed time."),
        ]),
    ]
    for title, messages in examples:
        conversation = manager.create_conversation(title)
        for role, content in messages:
            manager.add_message(conversation.conversation_id, role, content)
        if title == examples[0][0]:
            manager.pin_conversation(conversation.conversation_id, True)


def create_app(data_dir=None, demo=None):
    data_dir = Path(data_dir or os.environ.get("CONVERSATION_DATA_DIR", DEFAULT_DATA))
    if demo is None:
        demo = data_dir.resolve() == DEFAULT_DATA.resolve()

    @asynccontextmanager
    async def lifespan(app):
        manager = ConversationManager(data_dir)
        app.state.manager = manager
        # Seed the separate demo directory just once; never seed custom storage.
        marker = data_dir / ".web_demo_initialized"
        if demo and not marker.exists():
            if not any(manager.storage.iter_ids()):
                seed_demo(manager)
            marker.touch()
        yield

    app = FastAPI(title="XML Conversation Search", lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=FRONTEND), name="static")

    @app.exception_handler(ValueError)
    def invalid_value(request: Request, exc: ValueError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(KeyError)
    def missing_message(request: Request, exc: KeyError):
        return JSONResponse(status_code=404, content={"detail": "Record not found."})

    def manager(request):
        return request.app.state.manager

    def checked(request, conversation_id):
        m = manager(request)
        if not m.storage.path_for(conversation_id).is_file():
            raise HTTPException(404, "Conversation not found.")
        return m

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(FRONTEND / "index.html")

    @app.get("/api/conversations")
    def list_conversations(request: Request):
        return [summary(c) for c in manager(request).list_conversations()]

    @app.post("/api/conversations", status_code=201)
    def create_conversation(request: Request, item: TitleInput):
        return detail(manager(request).create_conversation(item.title))

    @app.get("/api/conversations/{cid}")
    def get_conversation(request: Request, cid: str):
        return detail(checked(request, cid).get_conversation(cid))

    @app.patch("/api/conversations/{cid}")
    def rename_conversation(request: Request, cid: str, item: TitleInput):
        return detail(checked(request, cid).rename_conversation(cid, item.title))

    @app.patch("/api/conversations/{cid}/pin")
    def pin_conversation(request: Request, cid: str, item: PinInput):
        return detail(checked(request, cid).pin_conversation(cid, item.pinned))

    @app.delete("/api/conversations/{cid}", status_code=204)
    def delete_conversation(request: Request, cid: str):
        checked(request, cid).delete_conversation(cid)
        return Response(status_code=204)

    @app.post("/api/conversations/{cid}/messages", status_code=201)
    def add_message(request: Request, cid: str, item: MessageInput):
        m = checked(request, cid)
        m.add_message(cid, item.role, item.content)
        return detail(m.get_conversation(cid))

    @app.post("/api/conversations/{cid}/messages/{mid}/revise")
    def revise_message(request: Request, cid: str, mid: str, item: RevisionInput):
        m = checked(request, cid)
        m.revise_message(cid, mid, item.content)
        return detail(m.get_conversation(cid))

    @app.get("/api/conversations/{cid}/export")
    def export_conversation(request: Request, cid: str):
        data = checked(request, cid).export_conversation(cid)
        return Response(data, media_type="application/xml", headers={
            "Content-Disposition": f'attachment; filename="{cid}.xml"'
        })

    @app.get("/api/search")
    def search(request: Request,
               q: str = Query(min_length=1, max_length=200),
               mode: Literal["indexed", "scan", "compare"] = "compare"):
        q = q.strip()
        if not q:
            raise HTTPException(400, "Enter a keyword.")
        m = manager(request)
        timings = {}
        runs = {}
        for label in (["indexed", "scan"] if mode == "compare" else [mode]):
            start = perf_counter()
            runs[label] = m.search(q, use_index=label == "indexed")
            timings[label] = (perf_counter() - start) * 1000
        selected = runs.get("indexed", runs.get("scan", []))
        selected = sorted(selected, key=lambda c: (c.is_pinned, c.updated_at), reverse=True)
        results = []
        for c in selected:
            matches = [
                {"id": msg.message_id, "content": msg.content}
                for msg in c.messages if q.casefold() in msg.content.casefold()
            ]
            results.append({**summary(c), "matching_messages": len(matches),
                            "snippet": matches[0]["content"] if matches else c.title})
        consistent = None
        if mode == "compare":
            consistent = (
                {c.conversation_id for c in runs["indexed"]}
                == {c.conversation_id for c in runs["scan"]}
            )
        return {"query": q, "results": results, "timings_ms": timings,
                "consistent": consistent}

    return app


app = create_app()
