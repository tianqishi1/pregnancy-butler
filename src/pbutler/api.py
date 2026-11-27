"""Business API (FastAPI): wraps the base agent /chat via ChatService.

TODO before production: API-key middleware on the base server + WeChat login
session -> user_id mapping here. The MVP skeleton accepts user_id directly and
must NOT be exposed publicly as-is.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from . import db, scheduler
from .chat_service import ChatService
from .report_pipeline import MockExtractor, interpretation_message, process_report


class ProfileReq(BaseModel):
    user_id: str
    due_date: str
    lmp: str = ""
    conditions: list[str] = []


class ChatReq(BaseModel):
    user_id: str
    message: str


class ReportReq(BaseModel):
    user_id: str
    report_type: str
    exam_date: str
    image_path: str = ""
    interpret: bool = False


def create_app(db_path: str | Path, spec_yaml: str | Path, provider=None,
               extractor=None, data_dir: str | Path | None = None) -> FastAPI:
    app = FastAPI(title="pregnancy-butler", version="0.1.0")
    service = ChatService.from_yaml(spec_yaml, db_path, provider=provider, data_dir=data_dir)
    extractor = extractor if extractor is not None else MockExtractor()

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    @app.post("/api/profile")
    def create_profile(req: ProfileReq) -> dict:
        conn = db.connect(db_path)
        return db.create_profile(conn, req.user_id, req.due_date, req.lmp, req.conditions)

    @app.post("/api/chat")
    def chat(req: ChatReq) -> dict:
        return service.chat(req.user_id, req.message)

    @app.post("/api/report")
    def report(req: ReportReq) -> dict:
        conn = db.connect(db_path)
        try:
            result = process_report(conn, req.user_id, req.report_type, req.exam_date,
                                    req.image_path, extractor)
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        if req.interpret:
            result["interpretation"] = service.chat(req.user_id,
                                                    interpretation_message(result))
        return result

    @app.get("/api/tasks")
    def tasks(user_id: str) -> list[dict]:
        conn = db.connect(db_path)
        return db.open_tasks(conn, user_id)

    @app.post("/api/scheduler/tick")
    def tick() -> list[dict]:
        conn = db.connect(db_path)
        return scheduler.tick(conn)

    return app
