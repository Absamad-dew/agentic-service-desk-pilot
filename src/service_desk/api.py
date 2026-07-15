"""FastAPI surface and minimal static UI."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .knowledge import KnowledgeBase
from .storage import SQLiteStore
from .workflow import ServiceDeskWorkflow

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class RunRequest(BaseModel):
    text: str = Field(min_length=3, max_length=4000)
    mode: Literal["scripted", "live"] = "scripted"


def create_app(
    *,
    db_path: Path | None = None,
    knowledge_path: Path | None = None,
) -> FastAPI:
    resolved_db = db_path or Path(
        os.environ.get("SERVICE_DESK_DB", PROJECT_ROOT / "service_desk.sqlite3")
    )
    resolved_knowledge = knowledge_path or PROJECT_ROOT / "data" / "knowledge-base.md"
    store = SQLiteStore(resolved_db)
    workflow = ServiceDeskWorkflow(store=store, knowledge=KnowledgeBase(resolved_knowledge))

    app = FastAPI(
        title="Agentic Service Desk Pilot",
        version="0.1.0",
        description=(
            "Synthetic local demo. It does not connect to a real CRM and never performs an "
            "external side effect."
        ),
    )
    app.state.store = store
    app.state.workflow = workflow
    static_dir = PROJECT_ROOT / "static"
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(static_dir / "index.html")

    @app.get("/healthz")
    async def health() -> dict[str, str]:
        return {"status": "ok", "mode": "synthetic_local"}

    @app.post("/v1/runs", status_code=201)
    async def create_run(payload: RunRequest) -> dict[str, object]:
        try:
            return await workflow.run(payload.text.strip(), mode=payload.mode)
        except RuntimeError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error

    @app.get("/v1/runs/{run_id}")
    async def get_run(run_id: str) -> dict[str, object]:
        run = store.get_run(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="run not found")
        return run

    @app.post("/v1/runs/{run_id}/approve")
    async def approve(run_id: str) -> dict[str, object]:
        try:
            return await workflow.approve(run_id)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="run not found") from error
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    return app


app = create_app()
