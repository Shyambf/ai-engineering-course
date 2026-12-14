"""По умолчанию используется локальная учебная база."""
import os
import sys
from functools import lru_cache
from pathlib import Path


@lru_cache
def connect(folder):
    sys.path.insert(0, str(Path(folder).resolve()))
    import rag_assistant as rag
    client = rag.make_client(False, rag.DB_PATH)
    model = rag.SentenceTransformer(rag.MODEL_NAME)
    return rag, client, model, rag.load_manifest()["alias"]


def answer(question):
    if folder := os.getenv("MODULE_04_DIR"):
        rag, client, model, alias = connect(folder)
        return rag.answer(client, model, question, alias)
    text = question.lower()
    if "реле" in text and "нм-205" in text:
        return {"answer": "По журналу неисправность реле устранена.", "sources": ["Журнал НМ-205"]}
    if "насос" in text and "критич" in text:
        return {"answer": "До одного рабочего дня.", "sources": ["REGL-GEN-01"]}
    if "нм-205" in text:
        return {"answer": "НМ-205 — мембранный насос участка водоподготовки.", "sources": ["CARD-НМ-205"]}
    return {"answer": "В базе нет данных. Передать специалисту.", "sources": []}
