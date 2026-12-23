FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install --no-cache-dir gunicorn

COPY . .

# Make the Celery health script executable
RUN chmod +x start_celery_with_health.py

EXPOSE 80
# CMD ["gunicorn", "--bind", "0.0.0.0:80", "main:app", "-k", "uvicorn.workers.UvicornWorker"]
# CMD ["gunicorn", "main:app", "--bind", "0.0.0.0:80", "--worker-class", "uvicorn.workers.UvicornWorker", "--forwarded-allow-ips", "*"]
CMD ["gunicorn","main:app","--bind","0.0.0.0:80","--worker-class","uvicorn.workers.UvicornWorker","--workers","2","--timeout","300","--graceful-timeout","300","--keep-alive","5","--forwarded-allow-ips","*"]