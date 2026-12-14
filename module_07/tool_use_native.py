"""Занятие 13. Агент с подтверждением записи."""
import json
import os
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_gigachat import GigaChat

from rag_adapter import answer

DATA = Path(__file__).parent / "data"
codes = {r["id"] for r in json.loads(
    (DATA / "equipment_registry.json").read_text(encoding="utf-8"))["equipment"]}


@tool
def get_equipment_status(equipment_id: str) -> dict:
    """Узнать статус оборудования по коду перед оформлением заявки."""
    if equipment_id not in codes:
        return {"error": "Код не найден в реестре"}
    status = {"НМ-205": "на ТО", "КМ-101": "нужна диагностика"}
    return {"id": equipment_id, "status": status.get(equipment_id, "неизвестно")}


@tool
def search_docs(question: str) -> dict:
    """Поиск по журналу инцидентов и документации. Сохрани код в вопросе."""
    return answer(question)


@tool
def create_ticket(equipment_id: str, problem: str, priority: str, reason: str) -> dict:
    """Создать заявку после проверки статуса. Приоритет low, medium или high."""
    if equipment_id not in codes or priority not in {"low", "medium", "high"}:
        return {"error": "Проверьте код и приоритет"}
    if not problem.strip() or not reason.strip():
        return {"error": "Нужны проблема и основание"}
    return dict(id=uuid4().hex, equipment_id=equipment_id, problem=problem,
                priority=priority, reason=reason)


TOOLS = {t.name: t for t in (get_equipment_status, search_docs, create_ticket)}
RULES = """Ты диспетчер ПромТеха. Отвечай кратко на русском языке.
Если код не указан для ремонта, уточни его. Не придумывай коды.
Перед заявкой запроси статус. Если требуется обслуживание и пользователь просит
заявку, вызови create_ticket, подтверждение запросит программа.
При неизвестном коде сообщи об ошибке. По документации и журналу используй
search_docs. Без источников передай вопрос специалисту. При конфликте журнала
и статуса укажи оба факта и оставь решение человеку. Не повторяй запись."""


def make_llm():
    load_dotenv(os.getenv("COURSE_ENV") or DATA.resolve().parents[1] / ".env")
    return GigaChat(model="GigaChat-2", credentials=os.environ["GIGACHAT_CREDENTIALS"],
                    ca_bundle_file=os.getenv("GIGACHAT_CA_BUNDLE_FILE"),
                    temperature=0.1).bind_tools(list(TOOLS.values()))


def ask(args):
    print(args)
    return input("Записать заявку? [да/нет] ").strip().lower() == "да"


def run_agent(task, model, confirm=ask, store=DATA):
    messages = [SystemMessage(content=RULES), HumanMessage(content=task)]
    trace = []
    checked = set()
    maintenance = set()
    resolved = set()
    for _ in range(7):
        msg = model.invoke(messages)
        messages.append(msg)
        if not msg.tool_calls:
            return msg.content, trace
        for call in msg.tool_calls:
            name, args = call["name"], call["args"]
            trace.append(name)
            if name not in TOOLS:
                return "Неизвестный инструмент", trace
            if name == "create_ticket":
                if args.get("equipment_id") not in checked:
                    return "Нужно проверить код и статус.", trace
                if not confirm(args):
                    return "Запись отменена.", trace
            result = TOOLS[name].invoke(args)
            if name == "get_equipment_status" and "id" in result:
                checked.add(result["id"])
                if result["status"] == "на ТО":
                    maintenance.add(result["id"])
            if name == "search_docs" and "устранена" in result["answer"]:
                resolved.update(s.removeprefix("Журнал ") for s in result["sources"]
                                if s.startswith("Журнал "))
            if maintenance & resolved:
                code = sorted(maintenance & resolved)[0]
                return (f"{code}: по журналу неисправность устранена, но статус «на ТО». "
                        "Источники расходятся. Решение о запуске принимает ответственный инженер."), trace
            if name == "create_ticket" and "id" in result:
                with (store / "tickets.jsonl").open("a", encoding="utf-8") as out:
                    print(json.dumps(result, ensure_ascii=False), file=out)
                return "Заявка создана: " + result["id"], trace
            messages.append(ToolMessage(content=json.dumps(result, ensure_ascii=False),
                                        tool_call_id=call["id"], name=name))
    return "Достигнут лимит шагов.", trace


if __name__ == "__main__":
    print(run_agent(input("Задача: "), make_llm()))
