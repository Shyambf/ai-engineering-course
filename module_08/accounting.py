"""Отдельный процесс MCP. Доступны только чтение статуса и регистрация проверки."""
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from mcp.server import MCPServer

ROOT = Path(__file__).resolve().parent
SERVER = MCPServer("ПромТех")


def read(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


@SERVER.tool()
def status(code: str) -> dict:
    """Сверить точный код с реестром и получить оперативное состояние."""
    registry = {r["id"]: r["name"] for r in read("equipment_registry.json")["equipment"]}
    if code not in registry:
        return {"error": "Код не найден в реестре оборудования",
                "source": "data/equipment_registry.json"}
    data = read("equipment_status.json")
    for item in data["equipment"]:
        if item["id"] == code:
            return {"source": "data/equipment_status.json", "date": data["updated_at"],
                    "name": registry[code], "code": code, "status": item["status"],
                    "note": item["note"]}
    return {"error": "В учёте нет статуса", "source": "data/equipment_status.json"}


@SERVER.tool()
def register(run_id: str, code: str, expected: str, subject: str, basis: str) -> dict:
    """Сохранить согласованную заявку на сверку или диагностику один раз."""
    key = UUID(run_id).hex
    if subject not in {"Сверка статуса", "Диагностика"} or not basis.strip():
        return {"error": "Недопустимый вид заявки или нет основания"}
    if status(code).get("status") != expected:
        return {"error": "Статус изменился. Повторите проверку."}
    folder = Path(os.environ["SHIFT_STORE"])
    folder.mkdir(parents=True, exist_ok=True)
    ticket = dict(number="PT-" + key, code=code, subject=subject, basis=basis,
                  created=datetime.now(timezone.utc).isoformat())
    with sqlite3.connect(folder / "tickets.sqlite") as db:
        db.execute("CREATE TABLE IF NOT EXISTS tickets (id TEXT PRIMARY KEY, payload TEXT)")
        db.execute("INSERT OR IGNORE INTO tickets VALUES (?,?)",
                   (key, json.dumps(ticket, ensure_ascii=False)))
        return json.loads(db.execute("SELECT payload FROM tickets WHERE id=?", (key,)).fetchone()[0])


if __name__ == "__main__":
    SERVER.run()
