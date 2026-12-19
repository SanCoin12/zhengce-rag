"""LangChain 对比实验 · 块1 mini 版：同数据/同模型，只换编排层"""
import json

from importlib.metadata import version

from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import ChatOpenAI

from langchain_core.prompts import ChatPromptTemplate

chunks = json.load(open("data/chunks_v0.json", encoding="utf-8"))

print("块数:", len(chunks))
print("langchain_core:", version("langchain-core"))
c = chunks[3]
print("样例:", c["doc_no"], "|", c["clause"])

import os

from openai import OpenAI
from langchain_core.documents import Document

zhipu = OpenAI(api_key=os.environ["ZHIPUAI_API_KEY"],
               base_url="https://open.bigmodel.cn/api/paas/v4/",
               timeout=30, max_retries=1)


def _embed(texts):
    """撞 400 自动对半劈重试；单条还超就截前 2000 字（照搬 build_store.py）"""
    if len(texts) == 1:
        try:
            return [d.embedding for d in zhipu.embeddings.create(model="embedding-3", input=texts).data]
        except Exception:
            return [d.embedding for d in zhipu.embeddings.create(model="embedding-3", input=[texts[0][:2000]]).data]
    try:
        return [d.embedding for d in zhipu.embeddings.create(model="embedding-3", input=texts).data]
    except Exception:
        mid = len(texts) // 2
        return _embed(texts[:mid]) + _embed(texts[mid:])


class ZhipuEmbeddings(Embeddings):
    """把自家 embedding-3 包成 LangChain 接口——同模型是公平的根"""

    def embed_documents(self, texts):
        out = []
        for i in range(0, len(texts), 16):
            out += _embed(texts[i:i + 16])
        return out

    def embed_query(self, text):
        return _embed([text])[0]


docs = [Document(page_content=c["text"],
                 metadata={"doc_no": c["doc_no"], "clause": c["clause"]})
        for c in chunks]

emb = ZhipuEmbeddings()
store = InMemoryVectorStore(embedding=emb)
store.add_documents(docs)
print("向量库就位:", len(docs), "块")

q = "学时要求是多少"
hits = store.similarity_search(q, k=5)
print("问:", q)
for i, h in enumerate(hits, 1):
    print(f"[{i}] {h.metadata['doc_no']} {h.metadata['clause']}")

    llm = ChatOpenAI(
    model="glm-4-flash",
    api_key=os.environ["ZHIPUAI_API_KEY"],
    base_url="https://open.bigmodel.cn/api/paas/v4/",
    temperature=0.1,
    max_tokens=900,
)

prompt = ChatPromptTemplate.from_messages([
    ("system",
     "你是政务政策问答助手。只依据检索到的条款回答；没有依据就回答'所给资料中未找到依据'，禁止编造。"),
    ("user",
     """检索到的条款：

     {context}

    问题：{question}"""),
])

chain = prompt | llm

NL = chr(10)


def rag_answer(question, k=5):
    docs = store.similarity_search(question, k=k)
    parts = [f"[{i}]【{d.metadata['doc_no']} {d.metadata['clause']}】{d.page_content}"
             for i, d in enumerate(docs, 1)]
    context = (NL + NL).join(parts)
    ans = chain.invoke({"context": context, "question": question}).content
    hits = [f"[{i}] {d.metadata['doc_no']} {d.metadata['clause']}"
            for i, d in enumerate(docs, 1)]
    return ans, hits


SEEDS = [
    "学时要求是多少",
    "自然科研继续教育年度学时要求和创新券重点支持范围分别是什么",
]

for q in SEEDS:
    ans, hits = rag_answer(q)
    print("=" * 40)
    print("问:", q)
    print("-- 命中 --")
    for h in hits:
        print(" ", h)
    print("-- 答案 --")
    print(ans)