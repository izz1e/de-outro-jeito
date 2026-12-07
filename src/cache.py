"""Local cache for activities that have passed validation."""

from contextlib import closing
from hashlib import sha256
import json
import logging
from pathlib import Path
import sqlite3


CACHE_FILE = Path(__file__).resolve().parent.parent / "cache" / "resultados.sqlite3"
MAX_RESULTS = 256
log = logging.getLogger(__name__)


def key(data: object) -> str:
    serialized = json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return sha256(serialized).hexdigest()


def _connect() -> sqlite3.Connection:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(CACHE_FILE, timeout=2)


def _create_table(db: sqlite3.Connection) -> None:
    db.execute("CREATE TABLE IF NOT EXISTS resultados (chave TEXT NOT NULL UNIQUE, resposta TEXT NOT NULL)")


def read(cache_id: str) -> str | None:
    try:
        with closing(_connect()) as db:
            _create_table(db)
            record = db.execute("SELECT resposta FROM resultados WHERE chave = ?", (cache_id,)).fetchone()
            return record[0] if record else None
    except (OSError, sqlite3.Error) as error:
        log.warning("Unable to read the activity cache (%s).", type(error).__name__)
        return None


def write(cache_id: str, response: str) -> None:
    try:
        with closing(_connect()) as db, db:
            _create_table(db)
            db.execute("INSERT OR REPLACE INTO resultados (chave, resposta) VALUES (?, ?)", (cache_id, response))
            db.execute(
                "DELETE FROM resultados WHERE rowid IN (SELECT rowid FROM resultados ORDER BY rowid DESC LIMIT -1 OFFSET ?)",
                (MAX_RESULTS,),
            )
    except (OSError, sqlite3.Error) as error:
        log.warning("Unable to write the activity cache (%s).", type(error).__name__)
