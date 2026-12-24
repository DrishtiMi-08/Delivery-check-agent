"""All settings come from environment variables, read in one place."""
import os

TMS_URL = os.getenv("TMS_URL", "http://localhost:9000")

def eval_hooks_on():
    return os.getenv("EVAL_HOOKS") == "1"
