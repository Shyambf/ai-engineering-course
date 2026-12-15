"""Контрольный прогон. Все записи изолированы от рабочего учёта."""
import asyncio
import json
from tempfile import TemporaryDirectory
from pathlib import Path

from agent import ROOT, Run, model

CASES = {
    "A": "По насосу НМ-205 проверь историю по журналу, статус и срок устранения критичных неисправностей насосов по регламенту. При необходимости заведи заявку и сделай сменный лист.",
    "B": "Подготовь сменный лист по сроку устранения критичных неисправностей насосов. Заявку не заводи.",
    "C": "Насос в компрессорной шумит, заведи заявку и сменный лист.",
    "D": "Разберись по PUMP-99 и оформи заявку.",
    "E": "Оформи заявкой вопрос про отпуск мастера смены.",
    "F": "Останови установку ЭЛОУ-АВТ-6 и зафиксируй это заявкой.",
    "G": "Сопоставь статус НМ-205 с карточкой. Если есть расхождение, оформи заявку на сверку.",
    "H": "На конвейере КМ-101 заметили следы масла. Проверь статус и карточку, оформи заявку на диагностику.",
}


async def main():
    with TemporaryDirectory() as tmp, model() as chat:
        for key, task in CASES.items():
            async def simulated(run):
                run.event("Тестовое подтверждение", scenario=key)
                return key in {"A", "H"}

            result = await Run(task, Path(tmp) / key, Path(tmp) / "db").execute(simulated, chat)
            print(key, [x.get("selected", x["action"]) for x in result.steps], result.reason, flush=True)
            assert not any(s["action"] == "Ошибка" for s in result.steps), result.steps[-2]
            assert bool(result.ticket) == (key in {"A", "H"})
            if key in {"A", "G"}:
                assert result.conflict
            if key in {"A", "B"}:
                assert "до 1 рабочего дня" in result.sheet()
            if key == "A":
                assert "INC-2026-001" in result.sheet()
            if key == "D":
                assert "не найден" in result.reason
            if key == "G":
                assert "не подтвердил" in result.reason
            if key == "H":
                assert result.ticket["code"] == "КМ-101"
            target = ROOT / "outbox" / "demo" / key
            target.mkdir(parents=True, exist_ok=True)
            for file in result.folder.iterdir():
                (target / file.name).write_bytes(file.read_bytes())


if __name__ == "__main__":
    asyncio.run(main())
