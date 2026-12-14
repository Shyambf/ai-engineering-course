import argparse

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from simple_chain import answer, make_llm

WINDOW = 6


def trim_history(history, limit=WINDOW):
    return history[-limit:] if limit > 0 else []


def dialog_step(question, history, model):
    template = ChatPromptTemplate.from_messages([
        ("system", "Перепиши последнее сообщение в самостоятельный вопрос с учётом истории. Не отвечай."),
        MessagesPlaceholder("history"), ("human", "{question}")])
    query = (template | model | StrOutputParser()).invoke(
        {"history": trim_history(history), "question": question}) if history else question
    result = answer(query)
    history.extend([("human", question), ("ai", result["answer"])])
    history[:] = trim_history(history)
    return dict(result, query=query)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stats", action="store_true")
    history = []
    if parser.parse_args().stats:
        for i in range(1, 11):
            history.extend([("human", f"Вопрос {i}"), ("ai", f"Ответ {i}")])
            print(i, len(history), len(trim_history(history)))
    else:
        llm = make_llm()
        while question := input("Вопрос: ").strip():
            print(dialog_step(question, history, llm))
