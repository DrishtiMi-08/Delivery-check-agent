"""Builds the app. New groups of routes are plugged in here."""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from . import jobs
from .api import chat_routes, console_routes, eval_routes, timeline_routes

@asynccontextmanager
async def lifespan(app):
    jobs.start()
    yield

app = FastAPI(lifespan=lifespan)
app.include_router(eval_routes.router)
app.include_router(timeline_routes.router)
app.include_router(chat_routes.router)
app.include_router(console_routes.page)
app.include_router(console_routes.router)

@app.api_route("/", methods=["GET", "HEAD"])
def home():
    return RedirectResponse("/console")
