"""Startkonfiguration aus der Prozessumgebung."""

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    port: int = 8765
    model: str = "ai/gemma4"
    model_base_url: str = "http://127.0.0.1:12434/engines/v1"
    database: Path = ROOT / ".werkraum.sqlite3"
    host: str = "127.0.0.1"

    @classmethod
    def from_env(cls):
        try:
            port = int(os.getenv("PORT", str(cls.port)))
        except ValueError as exc:
            raise ValueError("PORT muss eine ganze Zahl zwischen 0 und 65535 sein.") from exc
        if not 0 <= port <= 65535:
            raise ValueError("PORT muss eine ganze Zahl zwischen 0 und 65535 sein.")
        host = os.getenv("HOST", cls.host).strip()
        if not host:
            raise ValueError("HOST darf nicht leer sein.")
        return cls(
            port=port,
            model=os.getenv("MODEL", cls.model),
            model_base_url=os.getenv("MODEL_BASE_URL", cls.model_base_url),
            database=Path(os.getenv("WERKRAUM_DB", str(cls.database))),
            host=host,
        )
