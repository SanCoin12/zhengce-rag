import sys, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]   # 定位仓库根目录
for p in [ROOT, ROOT / "parser", ROOT / "search"]:
    sys.path.insert(0, str(p))               # 让 parser/、search/ 的模块能被 import

import numpy as np

# 启动时一次性加载弹药库（qa_loop 用的那两份，先原样读进来）
chunks = json.load(open(ROOT / "data" / "chunks_v0.json", encoding="utf-8"))
store = np.load(ROOT / "data" / "vec_store_v0.npz")["vectors"]

from fastapi import FastAPI
from openai import APIError

APP_VERSION = "0.1.0"
app = FastAPI(title="zhengce-rag", version=APP_VERSION)

@app.get("/health")
def health():
    # 状态接口：版本 + 库内块数，验收/运维探活用
    return {
        "status": "ok",
        "version": APP_VERSION,
        "chunks": int(store.shape[0]),
        "dim": int(store.shape[1]),
    }

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")   # 启动时读根目录 .env 的 key；已有系统环境变量不受影响

from pydantic import BaseModel, Field

class AskRequest(BaseModel):
    # 请求体校验模板：query 必须非空字符串，空/缺失直接 422
    query: str = Field(min_length=1)

from fastapi.responses import JSONResponse

@app.post("/ask")
def ask_endpoint(req: AskRequest):
    from qa_loop import ask
    try:
        ans, hits, route = ask(req.query)
    except APIError:
        return JSONResponse(
            status_code=502,
            media_type="application/json; charset=utf-8",
            content={"query": req.query,
                     "answer": "上游模型暂时不可用（超时或连接失败），请稍后重试",
                     "citations": []},
        )
    return JSONResponse(
        media_type="application/json; charset=utf-8",
        content={
            "query": req.query,
            "answer": ans,
            "route": route,
            "citations": [
                {
                    "doc_no": c["doc_no"],
                    "date": c.get("date"),
                    "clause": c.get("clause") or "前言",
                    "score": round(float(s), 4),
                }
                for s, c in hits
            ],
        },
    )