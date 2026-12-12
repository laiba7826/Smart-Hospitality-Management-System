"""
Application entry point: wires Models (init DB), Controllers (routers) and error -> JSON mapping.
Run:  uvicorn app.main:app --reload      then open http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import database
from app.controllers import booking_controller, room_controller
from app.models.errors import HotelError

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()
    yield


app = FastAPI(title="Smart Hospitality Management System", version="1.0.0", lifespan=lifespan)
# The static frontend can run from its own dev server or directly from file:// during demos.
# No credentials are used by this API, so wildcard origins are safe and avoid local-origin
# mismatches (localhost vs 127.0.0.1) while keeping the service easy to run.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)
app.include_router(room_controller.router)
app.include_router(booking_controller.router)

FRONTEND_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_PAGES = {"index", "login", "register", "dashboard"}


@app.get("/", include_in_schema=False)
def frontend_home():
    return FileResponse(FRONTEND_ROOT / "index.html")


@app.get("/{page}.html", include_in_schema=False)
def frontend_page(page: str):
    if page not in FRONTEND_PAGES:
        return JSONResponse(status_code=404, content={"detail": "Not found"})
    return FileResponse(FRONTEND_ROOT / f"{page}.html")


app.mount("/css", StaticFiles(directory=FRONTEND_ROOT / "css"), name="frontend-css")
app.mount("/js", StaticFiles(directory=FRONTEND_ROOT / "js"), name="frontend-js")


@app.exception_handler(HotelError)
async def hotel_error_handler(_: Request, exc: HotelError):
    """One place that maps domain errors (State/Strategy/Builder/Facade) to a uniform JSON error."""
    return JSONResponse(status_code=exc.status_code,
                        content={"error": {"type": type(exc).__name__, "message": exc.message}})


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"error": {
        "type": "RequestValidationError", "message": "Invalid request body or parameters",
        "details": jsonable_encoder(exc.errors())}})


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok"}
