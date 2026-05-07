from __future__ import annotations

import math
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from . import queries
from .db import connect, init_annotations_db
from .export import stream_csv
from .models import (
    CATEGORY_OPTIONS,
    Filters,
    AnnotationIn,
    RELEVANCE_OPTIONS,
    TYPE_OF_ACT_OPTIONS,
)

PKG_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = PKG_DIR / "templates"
STATIC_DIR = PKG_DIR / "static"

templates = Jinja2Templates(directory=str(TEMPLATE_DIR))


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_annotations_db()
    yield


app = FastAPI(title="Diavgeia Evia · Annotation UI", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def _split_keywords(matched: str | None) -> list[str]:
    if not matched:
        return []
    seen: dict[str, None] = {}
    for chunk in matched.split("|"):
        c = chunk.strip()
        if c and c not in seen:
            seen[c] = None
    return list(seen)


templates.env.filters["split_keywords"] = _split_keywords


@app.get("/healthz")
def healthz() -> JSONResponse:
    return JSONResponse({"ok": True})


@app.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    q: str | None = Query(None),
    org: str | None = Query(None),
    type: str | None = Query(None),
    relevance: str | None = Query(None),
    category: str | None = Query(None),
    unannotated_only: bool = Query(False),
    page: int = Query(1, ge=1),
):
    filters = Filters(
        q=q or None,
        org=org or None,
        type=type or None,
        relevance=relevance or None,
        category=category or None,
        unannotated_only=unannotated_only,
        page=page,
    )
    conn = connect()
    try:
        rows, total = queries.list_decisions(conn, filters)
        orgs = queries.distinct_orgs(conn)
        types_ = queries.distinct_types(conn)
    finally:
        conn.close()

    pages = max(1, math.ceil(total / queries.PAGE_SIZE))
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "rows": rows,
            "total": total,
            "page": filters.page,
            "pages": pages,
            "filters": filters,
            "orgs": orgs,
            "types": types_,
            "categories": CATEGORY_OPTIONS,
            "relevances": RELEVANCE_OPTIONS,
            "types_of_act": TYPE_OF_ACT_OPTIONS,
        },
    )


@app.post("/annotations/{ada}", response_class=HTMLResponse)
def save_annotation(
    request: Request,
    ada: str,
    category: str | None = Form(default=None),
    relevance: str | None = Form(default=None),
    type_of_act: str | None = Form(default=None),
    notes: str | None = Form(default=None),
):
    # Pydantic enum validation: empty strings → None.
    try:
        payload = AnnotationIn(
            category=category or None,
            relevance=relevance or None,
            type_of_act=type_of_act or None,
            notes=notes or None,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors())
    conn = connect()
    try:
        if not queries.ada_exists(conn, ada):
            raise HTTPException(status_code=404, detail="Unknown ADA")
        queries.upsert_annotation(conn, ada, payload)
        ann = queries.get_annotation(conn, ada)
    finally:
        conn.close()

    return templates.TemplateResponse(
        request,
        "_saved_badge.html",
        {"ada": ada, "annotation": ann, "saved_now": True},
    )


@app.get("/export.csv")
def export_csv():
    conn = connect()

    def gen():
        try:
            yield from stream_csv(conn)
        finally:
            conn.close()

    headers = {"Content-Disposition": 'attachment; filename="diavgeia_annotations.csv"'}
    return StreamingResponse(gen(), media_type="text/csv; charset=utf-8", headers=headers)
