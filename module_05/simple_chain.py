"""Занятие 9. Карточка обращения в LCEL."""
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.runnables import RunnableLambda, RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_gigachat import GigaChat

from rag_adapter import answer

DATA = Path(__file__).resolve().parent / "data"


def read(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def make_llm():
    load_dotenv(os.getenv("COURSE_ENV") or DATA.parents[1] / ".env")
    return GigaChat(credentials=os.environ["GIGACHAT_CREDENTIALS"],
                    scope=os.getenv("GIGACHAT_SCOPE", "GIGACHAT_API_PERS"),
                    ca_bundle_file=os.getenv("GIGACHAT_CA_BUNDLE_FILE"),
                    model="GigaChat-2", temperature=0.1)


def prompt(instruction):
    return ChatPromptTemplate.from_messages([("system", instruction), ("human", "{text}")])


def build_full_chain(model):
    labels = {"инцидент", "доступ", "регламент", "документация"}
    classify = (prompt("Верни одно слово: инцидент, доступ, регламент, документация. "
                       "Для прочих вопросов верни другое.") | model | StrOutputParser()
                | RunnableLambda(lambda s: s.strip().lower().strip(".")))
    generate = prompt("Напиши краткий ответ диспетчера. Не обещай выполненных действий.") | model | StrOutputParser()

    def route(card):
        label = card["category"]
        if label not in labels:
            return dict(card, answer="Передать специалисту", sources=[], handoff=True)
        if label in {"регламент", "документация"}:
            result = answer(card["text"])
            return dict(card, answer=result["answer"], sources=result["sources"],
                        handoff=not result["sources"])
        return dict(card, answer=generate.invoke(card), sources=[], handoff=False)

    return RunnablePassthrough.assign(category=classify) | RunnableLambda(route)


if __name__ == "__main__":
    chain = build_full_chain(make_llm())
    for item in read("requests.json")["requests"]:
        print(chain.invoke(item))
