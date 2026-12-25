"""Objects shared by the routes and the background jobs."""
import threading
from collections import defaultdict
from functools import lru_cache
from . import config
from .store import SqliteStore
from .tms import TMS

store = SqliteStore(config.DB_PATH)
locks = defaultdict(threading.Lock)     # one message at a time per chat (single server process)

@lru_cache(maxsize=None)
def client_for(api_key):
    return TMS(config.TMS_URL, api_key)     # one client per key, so the rate limit is shared