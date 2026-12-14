import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tool_use_native import DATA, make_llm, run_agent


def main():
    model = make_llm()
    cases = json.loads((DATA / "scenarios.json").read_text(encoding="utf-8"))["scenarios"]
    rows = ["# Занятие 14. Проверка GigaChat-2", "",
            "Поиск и статусы учебные. Подтверждение имитируется только в первом случае.",
            "", "| Сценарий | Вызовы | Заявок | Ответ |", "|---|---|---:|---|"]
    for case in cases:
        with TemporaryDirectory() as folder:
            store = Path(folder)
            reply, trace = run_agent(case["task"], model, lambda _: case["id"] == 1, store)
            file = store / "tickets.jsonl"
            count = len(file.read_text(encoding="utf-8").splitlines()) if file.exists() else 0
            text = " ".join(reply.split()).replace("|", " / ")
            rows.append(f"| {case['name']} | {', '.join(trace) or '—'} | {count} | {text} |")
            print(rows[-1], flush=True)
    (DATA.parent / "RESULTS.md").write_text("\n".join(rows) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
