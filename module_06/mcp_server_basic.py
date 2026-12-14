"""Учебный MCP-сервер. Роль задаёт процесс запуска, а не модель."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from mcp.server import MCPServer

server = MCPServer("ПромТех")
DATA = Path(__file__).parent / "data"
STORE = Path(os.getenv("SHIFT_STORE", DATA))
ROLE = os.getenv("SHIFT_ROLE", "viewer")
registry = {r["id"]: r for r in json.loads(
    (DATA / "equipment_registry.json").read_text(encoding="utf-8"))["equipment"]}


def record(file, row):
    with (STORE / file).open("a", encoding="utf-8") as stream:
        print(json.dumps(row, ensure_ascii=False), file=stream)


def audit(action, code, result):
    record("audit_log.jsonl", {"time": datetime.now(timezone.utc).isoformat(),
           "role": ROLE, "action": action, "equipment": code,
           "result": result.get("error", "ok"), "id": result.get("id")})
    return result


@server.tool()
def list_equipment() -> dict:
    """Список кодов и наименований оборудования."""
    return audit("list", "", {"equipment": {k: v["name"] for k, v in registry.items()}})


def lookup(code):
    if (STORE / "simulate_outage.flag").exists():
        return {"error": "unavailable"}
    return registry.get(code, {"error": "unknown_equipment"})


@server.tool()
def get_equipment_status(equipment_id: str) -> dict:
    """Проверить состояние по точному коду из реестра."""
    return audit("status", equipment_id, lookup(equipment_id))


@server.tool()
def create_incident(equipment_id: str, description: str, priority: str) -> dict:
    """Зарегистрировать инцидент. Приоритет low, medium, high или critical."""
    if ROLE not in {"engineer", "admin"}:
        result = {"error": "forbidden"}
    elif priority not in {"low", "medium", "high", "critical"}:
        result = {"error": "invalid_priority"}
    elif not description.strip():
        result = {"error": "empty_description"}
    else:
        result = lookup(equipment_id)
        if "error" not in result:
            result = {"id": uuid4().hex, "equipment": equipment_id,
                      "description": description.strip(), "priority": priority}
            record("incidents.jsonl", result)
    return audit("create", equipment_id, result)


if __name__ == "__main__":
    server.run()
