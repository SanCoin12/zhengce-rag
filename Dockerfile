FROM python:3.12-slim
# 基础镜像，和 pyproject 的 requires-python>=3.12 对齐

WORKDIR /app

# 先装 torch 的 CPU 版（约200MB）——必须第一个装，
# 否则 sentence-transformers 会连带拉 2GB+ 的 CUDA 版
RUN pip install --no-cache-dir https://mirrors.aliyun.com/pytorch-wheels/cpu/torch-2.15.0%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl -i https://pypi.tuna.tsinghua.edu.cn/simple

# 其余依赖：numpy 和 sentence-transformers 是 /ask 真正要的，
# pyproject 里没登记，镜像里必须显式装
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple fastapi uvicorn python-dotenv pymupdf numpy sentence-transformers openai jieba rank_bm25

# 离线模式：和 rerank_bge.py 的硬编码保持一致，容器运行时不许联网拉模型
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONUNBUFFERED=1

# 整仓拷进镜像：代码 + chunks_v0.json + vec_store_v0.npz
#（COPY 不看 .gitignore，npz 直接入镜；.env 被 .dockerignore 挡住，密钥绝不进镜像，运行时由 compose 注入）
COPY . .

EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]