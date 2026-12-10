# zhengce-rag

浙江省科技厅政策问答服务：双路召回（BM25+向量）+ RRF 融合 + bge 精排 + 摘录反查，FastAPI 提供 /health 与 /ask，Docker 一键起。

## 快速启动

1. 根目录建 .env，写入：ZHIPUAI_API_KEY=你的智谱Key
2. 启动：docker compose up -d --build
3. 验证：curl http://localhost:8000/health
4. 提问：curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" -d "{\"query\":\"专业技术人员的继续教育学时要求是什么\"}"

> 说明：bge 模型走宿主机 HF 缓存挂载（见 docker-compose.yml volumes）；首次 /ask 有十几秒模型冷加载；Windows 发中文 JSON 用 cmd + chcp 65001（PowerShell 的 curl 是别名，会炸）。