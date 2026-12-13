# zhengce-rag

基于 RAG 的政务政策问答系统，重点解决两件事：答得准（双路召回 + 精排）、答得有据（引用溯源 + 无据拒答）。

数据规模：13 份浙江科技政策文件（PDF/Word）→ 298 个条款级知识块；22 问评测集：召回 95%、命中 95%、忠实度 92%。

浙江省科技厅政策问答服务：双路召回（BM25+向量）+ RRF 融合 + bge 精排 + 摘录反查，FastAPI 提供 /health 与 /ask，Docker 一键起。

## 快速启动

1. 根目录建 .env，写入：ZHIPUAI_API_KEY=你的智谱Key
2. 启动：docker compose up -d --build
3. 浏览器打开 http://localhost:8000/ ——内置 Vue3 聊天页，答案+引用卡直接可视化
4. 验证：curl http://localhost:8000/health
5. 提问：curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" -d "{\"query\":\"专业技术人员的继续教育学时要求是什么\"}"

> 说明：bge 模型走宿主机 HF 缓存挂载（见 docker-compose.yml volumes）；首次 /ask 有十几秒模型冷加载；Windows 发中文 JSON 用 cmd + chcp 65001（PowerShell 的 curl 是别名，会炸）。

## 系统架构

### 离线建库线
PDF/Word 解析（PyMuPDF、python-docx）→ 清洗去噪（页码 / 红头 / 机关名行，削减率基线告警）→ 切分（条款式按第 X 条、大纲式按一二三级，共 298 块，每块带文号 / 日期 / 章 / 条款号元数据）→ 向量化（智谱 embedding-3、2048 维、numpy 存储余弦检索）+ BM25 索引

### 在线答题线
query → 发文字号抽取（含编号走精确路）→ 无编号走双路：向量 top10 + BM25 top10 → RRF 融合 → bge-reranker 精排取 top5 → 拼 prompt（system 约束只依据材料作答、无依据拒答）→ GLM 生成 → 引用行程序拼装（摘录反查挂条款）+ 出口消毒 → 返回答案