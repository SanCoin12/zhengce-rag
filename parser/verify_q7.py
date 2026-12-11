import json
from parser.quote_locate import locate

chunks = json.load(open("data/chunks_v0.json", encoding="utf-8"))
print("总块数:", len(chunks))
print("字段名:", list(chunks[0].keys()))

a, b = chunks[40], chunks[41]
raw = b["text"].strip()
quote = raw[5:25]
print("候选两块:", a.get("doc_no"), a.get("clause"), "vs", b.get("doc_no"), b.get("clause"))
print("quote 原样:", repr(quote))
hit = locate(quote, [a, b])
print("反查挂回:", hit.get("doc_no"), hit.get("clause") if hit else "没命中")