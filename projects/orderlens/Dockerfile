FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir -r /tmp/requirements.lock
COPY alembic.ini /app/
COPY migrations /app/migrations
COPY orderlens /app/orderlens
USER 10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "orderlens.main:app", "--host", "0.0.0.0", "--port", "8000"]
