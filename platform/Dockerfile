FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN groupadd -g 10001 app && useradd -u 10001 -g app -m app
COPY requirements.txt requirements-model.txt ./
RUN pip install --no-cache-dir -r requirements-model.txt
COPY . .
RUN mkdir -p /data && chown app:app /data
USER app
ENV FIFTEEN_MODEL_DIR=/models FIFTEEN_HISTORY_DB=/data/history.sqlite FIFTEEN_RESULTS_DB=/data/results.sqlite FIFTEEN_PUBLISH_DB=/data/publishing.sqlite FIFTEEN_MEMBERS_DB=/data/members.sqlite
EXPOSE 8000
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
