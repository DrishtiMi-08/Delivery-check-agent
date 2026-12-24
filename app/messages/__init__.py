"""Loads one JSON file of fixed sentences per language."""
import json
from pathlib import Path

MESSAGES = {p.stem: json.loads(p.read_text(encoding="utf-8"))
            for p in (Path(__file__).parent / "locales").glob("*.json")}