FROM python:3.12-slim

WORKDIR /app
COPY server/ /app/server/
COPY bank/ /app/bank/
COPY content/ /app/content/
COPY firmware/main/content_builtin.h /app/firmware/main/content_builtin.h

ENV PYTHONUNBUFFERED=1 \
    GAOKAO_DATA_DIR=/data \
    GAOKAO_BIND=0.0.0.0 \
    GAOKAO_PORT=8765

VOLUME ["/data"]
EXPOSE 8765

CMD ["python", "server/serve.py"]
