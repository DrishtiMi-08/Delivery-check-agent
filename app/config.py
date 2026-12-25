"""All settings come from environment variables, read in one place."""
import os

TMS_URL = os.getenv("TMS_URL", "http://localhost:9000")
DB_PATH = os.getenv("DB_PATH", "data/app.db")

def eval_hooks_on():
    return os.getenv("EVAL_HOOKS") == "1"

def console_token():
    return os.getenv("CONSOLE_TOKEN")