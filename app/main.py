"""Builds the app. New groups of routes are plugged in here."""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from . import jobs
from .api import eval_routes, timeline_routes

@asynccontextmanager
async def lifespan(app):
    jobs.start()
    yield

app = FastAPI(lifespan=lifespan)
app.include_router(eval_routes.router)
app.include_router(timeline_routes.router)

@app.api_route("/", methods=["GET", "HEAD"])
def home():
    return {"service": "Delivery check agent", "status": "running"}