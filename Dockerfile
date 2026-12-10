FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8765 \
    WERKRAUM_DB=/data/werkraum.sqlite3

WORKDIR /app

RUN addgroup --system app \
    && adduser --system --ingroup app app \
    && mkdir -p /data \
    && chown app:app /data

COPY --chown=app:app server.py catalog.py ./
COPY --chown=app:app werkraum/ werkraum/
COPY --chown=app:app public/ public/
COPY --chown=app:app templates/ templates/

USER app

EXPOSE 8765
VOLUME ["/data"]

CMD ["python", "server.py"]
