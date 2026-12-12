import json, os, sys, re
import numpy as np
from openai import OpenAI
from search.exact import exact_search
from search.bm25 import build_index, search as bm25_search
from search.rrf import rrf_fuse
RERANK = os.environ.get("RERANK", "bge")   # off / api / bge

client = OpenAI(api_key=os.environ["ZHIPUAI_API_KEY"],
                base_url="https://open.bigmodel.cn/api/paas/v4/",
                timeout=30, max_retries=1)

chunks = json.load(open("data/chunks_v0.json", encoding="utf-8"))
store = np.load("data/vec_store_v0.npz")["vectors"]
print(f"弹药库就位: {store.shape[0]} 条 / {store.shape[1]} 维")
bm25 = build_index(chunks)
print(f"BM25 索引就位: {len(chunks)} 块")

def retrieve(question, k=5):
    qv = np.array(client.embeddings.create(model="embedding-3", input=[question])
                  .data[0].embedding, dtype=np.float32)
    scores = (store @ qv) / (np.linalg.norm(store, axis=1) * np.linalg.norm(qv))
    top = np.argsort(scores)[::-1][:k]
    return [(float(scores[i]), chunks[i]) for i in top]

def build_prompt(question, hits):
    ctx = "\n\n".join(f"[{i}]【{c['doc_no']} {c['clause'] or '前言'}】{c['text']}" for i, (_, c) in enumerate(hits, 1))
    system = (
        "你是政务政策问答助手。只依据下面的检索条款回答；"
        "没有依据就回答'所给资料中未找到依据'，禁止编造。"
    )
    fmt = (
        "输出格式（必须严格遵守）：\n"
        "1. 先给答案，每条要点结尾标依据编号，如 [1] 或 [2][5]；无依据不标。\n"
        "2. 答完另起一行输出【引用】，只列答案标注过的编号，每行格式：[编号] “摘录”\n"
        "3. 摘录必须从对应编号条款原文逐字复制，禁止改写缩写，每条不超60字。\n"
        "示例：\n"
        "答：申请单位应当是在浙江省内注册的法人机构 [1]。\n"
        "【引用】\n"
        "[1] “申请单位应当是在浙江省内注册”"
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": f"检索到的条款：\n{ctx}\n\n问题：{question}\n\n{fmt}"}]

def ask(question, k=5):
    no, exact_hits = exact_search(question, chunks)
    if no and exact_hits:
        hits = [(1.0, c) for c in exact_hits]
        route = f"精确({len(exact_hits)}块)"
    else:
        vec_hits = retrieve(question, 15)
        bm_raw = bm25_search(question, chunks, bm25, topk=15)
        bm_hits = [(s, c) for c, s in bm_raw]
        # 前言块出池：融合前统一滤掉，两路都管
        vec_hits = [h for h in vec_hits if h[1].get("type") != "preamble"]
        bm_hits = [h for h in bm_hits if h[1].get("type") != "preamble"]

        fused10 = rrf_fuse(vec_hits, bm_hits, topk=10)      # 候选池扩到10
        route = f"RRF(向{len(vec_hits)}+BM{len(bm_hits)})|排:{RERANK}"
        if RERANK == "bge":
            from search.rerank_bge import rerank as do_rerank      # 懒加载：进分支才import
            hits = do_rerank(question, fused10)[:5]
        elif RERANK == "api":
            from search.rerank import rerank as do_rerank
            hits = do_rerank(question, fused10)[:5]
        else:
            hits = fused10[:5]

    resp = client.chat.completions.create(model="glm-4-flash", messages=build_prompt(question, hits), temperature=0.1, max_tokens=900)
    ans = resp.choices[0].message.content
    return assemble_citations(ans, hits), hits, route

def norm(s):
    return re.sub(r"\s+", "", s)

def find_source(quote, hits):
    """摘录反查：去空白后到当次命中块里找内容出处，
    命中返回那块；一块都不中返回 None"""
    q = norm(quote)
    if not q:
        return None
    for _, c in hits:
        if q in norm(c["text"]):
            return c
    return None

def assemble_citations(ans, hits):
    body, cites = [], []          # cites: [(编号, 引用行)]
    in_cite = False
    for line in ans.splitlines():
        if "【引用】" in line:
            in_cite = True
            continue
        if in_cite:
            m = re.match(r"\s*\[(\d+)\]\s*[“\"]?(.*?)[”\"]?\s*$", line)
            if m:
                n = int(m.group(1))
                quote = re.sub(r"[；。，、！？!?.,“”\"' ]+$", "", m.group(2).strip())
                c = find_source(quote, hits)  # 信内容不信行号
                if c is not None:
                    shown = quote if len(quote) <= 60 else quote[:60] + "…"
                    cites.append((n, f"[{n}] {c['doc_no']} {c['date']} | {c['clause'] or '前言'} | “{shown}”"))
                # 反查不中=模型改写/幻觉摘录 → 整条丢弃（消毒）
            # 不匹配的行直接丢弃
        else:
            body.append(line)
    # 编号一致性：只保留正文标注过的编号（未找到依据=零标注→引用区清空）
    used = {int(n) for n in re.findall(r"\[(\d+)\]", "\n".join(body))}
    cites = [ln for n, ln in cites if n in used]
    if cites:
        return "\n".join(body) + "\n【引用】\n" + "\n".join(cites)
    return "\n".join(body)

if __name__ == "__main__":
    while True:
        q = input("问（q 退出）: ")
        if q.strip().lower() in ("q", "quit", "exit", ""):
            break
        ans, hits, route = ask(q)
        print("路:", route)
        for rank, (s, c) in enumerate(hits, 1):
            print(f"{rank}. [{s:.3f}] {c['doc_no']} {c['clause'] or '前言'}")
        print(f"\n{ans}\n")