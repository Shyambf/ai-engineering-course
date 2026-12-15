"""Полнотекстовый индекс по разделам. Фильтры кода и типа обязательны."""
import json
import re
import sqlite3
from pathlib import Path

CORPUS = Path(__file__).parent / "data" / "corpus"


class Index:
    def __init__(self, path=CORPUS):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE VIRTUAL TABLE docs USING fts5(title, body, kind UNINDEXED, "
                        "code UNINDEXED, source UNINDEXED, stamp UNINDEXED)")
        for file in sorted(path.glob("*.json")):
            d = json.loads(file.read_text(encoding="utf-8"))
            kind = d["doc_id"].split("-")[0]
            for part in d["records"]:
                section = part["section"] or ""
                if kind == "REGL" and (not re.match(r"^\d", section)
                                       or re.search("останов|пуск установ", section.lower())):
                    continue
                source = d["doc_id"] + (" § " + section.split()[0].rstrip(".") if kind == "REGL" else "")
                for code in d["equipment"] or [""]:
                    self.db.execute("INSERT INTO docs VALUES (?,?,?,?,?,?)",
                                    (d["title"], part["text"], kind, code, source, d["date"]))

    def search(self, kind, code, question):
        if kind == "REGL":
            terms = re.findall(r"[а-яё]{4,}", question.lower())
            roots = {w[:5] for w in terms if not w.startswith(
                ("лист", "смен", "регламент", "какой", "проверь", "оборуд", "заяв", "статус"))}
            expr = " OR ".join(f'"{w}"*' for w in sorted(roots))
            if "срок" in roots:
                # Не смешиваем сроки отчётности со сроком ремонта насоса.
                pump = "насос" in roots or code == "НМ-205"
                if not pump and not re.search("отч[её]т|инцидент|корректир", question.lower()):
                    return []
                expr = ('title:насос*' if pump else 'title:инцидент*') + ' AND body:срок* AND (' + expr + ')'
            code = ""
        else:
            expr = '"' + code.replace('"', '""') + '"'
        if not expr:
            return []
        rows = self.db.execute(
            "SELECT source, stamp, body, bm25(docs,0.3,1) FROM docs "
            "WHERE docs MATCH ? AND kind=? AND code=? ORDER BY 4 LIMIT 1", (expr, kind, code))
        return [dict(source=s, date=d, text=t, rank=round(-r, 4)) for s, d, t, r in rows]
