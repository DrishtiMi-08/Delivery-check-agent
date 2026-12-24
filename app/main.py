"""Builds the app. New groups of routes are plugged in here."""
from fastapi import FastAPI
from .api import eval_routes

app = FastAPI()
app.include_router(eval_routes.router)
