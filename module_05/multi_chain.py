import argparse
import re

from langchain_core.runnables import RunnableBranch, RunnableLambda
from langchain_core.output_parsers import StrOutputParser

from simple_chain import answer, make_llm, prompt, read


def norm(text):
    return text.upper().translate(str.maketrans("KMHTPAB", "КМНТРАВ"))


CODES = {norm(row["id"]) for row in read("equipment_registry.json")["equipment"]}


def classify(text):
    words = re.findall(r"[\w.-]+", text.lower())
    if any(w.startswith(("травм", "искр", "дым", "пожар", "утечк"))
           or w.rstrip(".") in {"газ", "газа", "газом", "газу"} for w in words):
        return "safety"
    if not any(c.isalpha() for c in text):
        return "уточнить"
    if any(norm(w.rstrip(".")) in CODES or w.startswith(
            ("датчик", "давлен", "mes", "вибрац", "станок", "насос", "пресс"))
           for w in words):
        return "technical"
    return "general"


def build_router_chain(model):
    general = prompt("Ответь кратко. Не придумывай внутренние правила предприятия.") | model | StrOutputParser()
    return RunnableBranch(
        (lambda x: x["route"] == "safety", RunnableLambda(lambda _: "Передать дежурному специалисту по безопасности.")),
        (lambda x: x["route"] == "уточнить", RunnableLambda(lambda _: "Опишите ситуацию подробнее.")),
        (lambda x: x["route"] == "technical", RunnableLambda(lambda x: answer(x["text"])["answer"])),
        general,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry", action="store_true")
    if parser.parse_args().dry:
        cases = read("routing_cases.json")["cases"]
        errors = [c for c in cases if classify(c["question"]) != c["route"]]
        print(f"{len(cases)-len(errors)}/{len(cases)}", errors)
    else:
        chain = build_router_chain(make_llm())
        while text := input("Обращение: ").strip():
            print(chain.invoke({"text": text, "route": classify(text)}))
