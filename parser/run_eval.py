import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qa_loop import ask
from eval_set import EVAL_SET

def norm(s):
    # 去空格归一化（PDF 提取带“90 学时”这类空格，两头都去）
    return (s or "").replace(" ", "").replace("\u3000", "")

rows = []
for i, item in enumerate(EVAL_SET, 1):
    ans, hits, route = ask(item["q"])
    # ── 检索层：期望条款进没进 top-k（召回@10 / 命中@5） ──
    hit_ids = [norm(c["doc_no"] + " " + (c["clause"] or "前言")) for _, c in hits]
    n = len(item["expect"])
    recall = sum(1 for e in item["expect"] if norm(e) in hit_ids[:10]) / n
    hitr = sum(1 for e in item["expect"] if norm(e) in hit_ids[:5]) / n
    # ── 生成层：要点覆盖（忠实度 v0，子串粗筛，人工抽检兜底） ──
    ans_n = norm(ans)
    faith = sum(1 for p in item["points"] if norm(p) in ans_n) / len(item["points"])
    ok = recall >= 0.5 and hitr >= 0.5 and faith >= 0.75   # 阈值 v0，跑完看分布再调
    rows.append((i, item["note"], recall, hitr, faith, ok))
    print("Q%-2d [%s] 召回@10=%3.0f%% 命中@5=%3.0f%% 忠实=%3.0f%% %s | %s" % (
        i, item["note"], recall * 100, hitr * 100, faith * 100,
        "PASS" if ok else "FAIL", item["q"]))

# ── 汇总 ──
def avg(xs):
    return sum(xs) / len(xs) if xs else 0

print()
for g in ("常规", "跨文档", "精确路"):
    sel = [r for r in rows if r[1] == g]
    if sel:
        print("「%s」%d 问: 平均召回 %.0f%% | 平均命中 %.0f%% | 平均忠实 %.0f%% | PASS %d/%d" % (
            g, len(sel), avg([r[2] for r in sel]) * 100, avg([r[3] for r in sel]) * 100,
            avg([r[4] for r in sel]) * 100, sum(1 for r in sel if r[5]), len(sel)))
print()
print("总表: %d 问 | 平均召回 %.0f%% | 平均命中 %.0f%% | 平均忠实 %.0f%% | PASS %d/%d" % (
    len(rows), avg([r[2] for r in rows]) * 100, avg([r[3] for r in rows]) * 100,
    avg([r[4] for r in rows]) * 100, sum(1 for r in rows if r[5]), len(rows)))