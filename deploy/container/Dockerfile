# strata-match 官方 Docker 镜像
#
# 构建：
#   docker build -f deploy/container/Dockerfile -t strata-match:latest .
#
# 运行（数据外挂）：
#   docker run -d -p 13156:13156 \
#     -v /host/path/to/data:/app/src/data \
#     -e OPENAI_API_KEY=sk-xxx \
#     strata-match:latest

FROM python:3.13-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl && rm -rf /var/lib/apt/lists/*

COPY src/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY src/ /app/src/
WORKDIR /app/src

ENV PYTHONPATH=/app/src
ENV PYTHONUNBUFFERED=1

RUN mkdir -p /app/src/data
VOLUME ["/app/src/data"]

EXPOSE 13156

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD curl -f http://localhost:13156/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "13156"]
