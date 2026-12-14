"""Контроль смены через настоящий MCP-транспорт без вызовов LLM."""
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp_client_demo import connect


async def check(store):
    args = dict(equipment_id="PUMP-07", description="Повышенный шум", priority="high")
    async with connect("unknown", store) as client:
        assert len((await client.list_tools()).tools) == 3
        denied = await client.call_tool("create_incident", args)
        assert json.loads(denied.content[0].text)["error"] == "forbidden"
    async with connect("engineer", store) as client:
        async def submit(**changes):
            reply = await client.call_tool("create_incident", {**args, **changes})
            return json.loads(reply.content[0].text)

        assert (await submit(priority="urgent"))["error"] == "invalid_priority"
        assert (await submit(equipment_id="XX"))["error"] == "unknown_equipment"
        flag = store / "simulate_outage.flag"
        flag.touch()
        assert (await submit())["error"] == "unavailable"
        flag.unlink()
        assert (await submit())["id"]
    events = [json.loads(s) for s in (store / "audit_log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(events) == 5
    assert len((store / "incidents.jsonl").read_text(encoding="utf-8").splitlines()) == 1
    print([e["result"] for e in events])


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        asyncio.run(check(Path(tmp)))
