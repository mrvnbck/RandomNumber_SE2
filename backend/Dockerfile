FROM python:3.12-slim
LABEL org.opencontainers.image.source=https://github.com/mrvnbck/RandomNumber_SE2

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

ENV PORT=8000
EXPOSE 8000
USER 1000

CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT}"]
