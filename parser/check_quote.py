import re
from parser.qa_loop import ask

norm = lambda s: re.sub(r"\s+", "", s)

# 8 题种子跑批（W5-D5 种子集 6→8）
QUESTIONS = [
    "学时要求是多少",
    "专家库入库条件",
    "不予受理的情形",
    "科学数据官的职责",
    "创新券的支持开销范围",
    "尖兵领雁支持方式",
    "浙科发才〔2026〕14 号 学时要求是多少",
    "专家库入库条件和基金申报不予受理的情形各是什么",
]

for q in QUESTIONS:
    ans, hits, route = ask(q)
    print("=" * 40)
    print("问:", q, "| 路:", route)
    print(ans)
    print("-- 摘录反查核对（当次命中块口径）--")
    ok_n = bad_n = 0
    for line in ans.splitlines():
        s = line.strip()
        if s.startswith("[") and "|" in s:
            parts = [p.strip() for p in s.split("|")]
            if len(parts) < 3:
                continue
            clause, quote = parts[1], parts[2].strip("“”\"' ")
            src = next((c for _, c in hits if norm(quote) in norm(c["text"])), None)
            if src is not None and (src["clause"] or "前言") == clause:
                tag, ok_n = "PASS", ok_n + 1
            else:
                tag, bad_n = "FAIL", bad_n + 1
            print(f"{tag} | {quote[:40]}")
    print(f"合计: {ok_n} 过 / {bad_n} 挂\n")