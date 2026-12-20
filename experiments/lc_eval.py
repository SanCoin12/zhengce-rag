"""LangChain 对比实验 · 块2 跑批版：22 问全量 vs 手写版 95/95/92"""
import json
import os

from openai import OpenAI
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore

from parser.eval_set import EVAL_SET

chunks = json.load(open('data/chunks_v0.json', encoding='utf-8'))
print('块数:', len(chunks), '| 评测集:', len(EVAL_SET), '问')

zhipu = OpenAI(api_key=os.environ['ZHIPUAI_API_KEY'],
               base_url='https://open.bigmodel.cn/api/paas/v4/',
               timeout=30, max_retries=1)


def _embed(texts):
    # 撞 400 自动对半劈；单条还超就截前 2000 字（照搬 build_store.py）
    if len(texts) == 1:
        try:
            return [d.embedding for d in zhipu.embeddings.create(model='embedding-3', input=texts).data]
        except Exception:
            return [d.embedding for d in zhipu.embeddings.create(model='embedding-3', input=[texts[0][:2000]]).data]
    try:
        return [d.embedding for d in zhipu.embeddings.create(model='embedding-3', input=texts).data]
    except Exception:
        mid = len(texts) // 2
        return _embed(texts[:mid]) + _embed(texts[mid:])


class ZhipuEmbeddings(Embeddings):
    # 自家 embedding-3 包成 LangChain 接口——同模型是公平的根
    def embed_documents(self, texts):
        out = []
        for i in range(0, len(texts), 16):
            out += _embed(texts[i:i + 16])
        return out

    def embed_query(self, text):
        return _embed([text])[0]


docs = [Document(page_content=c['text'],
                 metadata={'doc_no': c['doc_no'], 'clause': c['clause']})
        for c in chunks]
store = InMemoryVectorStore(embedding=ZhipuEmbeddings())
store.add_documents(docs)
print('向量库就位:', len(docs), '块')

# 冒烟：Q1 学时（块1 已验 vanilla 能满分，前 5 应见 14号第四条）
q = EVAL_SET[0]['q']
hits = store.similarity_search(q, k=10)
print('冒烟问:', q)
for i, h in enumerate(hits[:5], 1):
    print('[%d] %s %s' % (i, h.metadata['doc_no'], h.metadata['clause']))

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(
    model='glm-4-flash',
    api_key=os.environ['ZHIPUAI_API_KEY'],
    base_url='https://open.bigmodel.cn/api/paas/v4/',
    temperature=0.1,
    max_tokens=900,
)

NL = chr(10)

prompt = ChatPromptTemplate.from_messages([
    ('system', '你是政务政策问答助手。只依据检索到的条款回答；没有依据就回答“所给资料中未找到依据”，禁止编造。'),
    ('user', '检索到的条款：' + NL + NL + '{context}' + NL + NL + '问题：{question}'),
])

chain = prompt | llm


def norm(s):
    # 去空格归一化（run_eval 同款；chr(0x3000)=全角空格）
    return (s or '').replace(' ', '').replace(chr(0x3000), '')


rows = []
for i, item in enumerate(EVAL_SET, 1):
    q = item['q']
    hits = store.similarity_search(q, k=10)
    # 检索层：期望条款进没进 top-k（run_eval 同公式）
    hit_ids = [norm(h.metadata['doc_no'] + ' ' + (h.metadata['clause'] or '前言')) for h in hits]
    n = len(item['expect'])
    recall = sum(1 for e in item['expect'] if norm(e) in hit_ids[:10]) / n
    hitr = sum(1 for e in item['expect'] if norm(e) in hit_ids[:5]) / n
    # 生成层：top5 拼 context 喂 LLM（与手写版同 top5 口径）
    parts = []
    for j, d in enumerate(hits[:5], 1):
        parts.append('[%d]【%s %s】%s' % (j, d.metadata['doc_no'], d.metadata['clause'] or '前言', d.page_content))
    context = (NL + NL).join(parts)
    ans = chain.invoke({'context': context, 'question': q}).content
    ans_n = norm(ans)
    faith = sum(1 for p in item['points'] if norm(p) in ans_n) / len(item['points'])
    ok = recall >= 0.5 and hitr >= 0.5 and faith >= 0.75  # 阈值与 run_eval 同款
    rows.append((i, item['note'], recall, hitr, faith, ok))
    print('Q%-2d [%s] 召回@10=%3.0f%% 命中@5=%3.0f%% 忠实=%3.0f%% %s | %s' % (
        i, item['note'], recall * 100, hitr * 100, faith * 100,
        'PASS' if ok else 'FAIL', q))

# ── 汇总（run_eval 同款）──
def avg(xs):
    return sum(xs) / len(xs) if xs else 0

print()
for g in ('常规', '跨文档', '精确路'):
    sel = [r for r in rows if r[1] == g]
    if sel:
        print('「%s」%d 问: 平均召回 %.0f%% | 平均命中 %.0f%% | 平均忠实 %.0f%% | PASS %d/%d' % (
            g, len(sel), avg([r[2] for r in sel]) * 100, avg([r[3] for r in sel]) * 100,
            avg([r[4] for r in sel]) * 100, sum(1 for r in sel if r[5]), len(sel)))
print()
print('总表: %d 问 | 平均召回 %.0f%% | 平均命中 %.0f%% | 平均忠实 %.0f%% | PASS %d/%d' % (
    len(rows), avg([r[2] for r in rows]) * 100, avg([r[3] for r in rows]) * 100,
    avg([r[4] for r in rows]) * 100, sum(1 for r in rows if r[5]), len(rows)))