FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir requests
COPY seed_init.py .
CMD ["python", "-u", "seed_init.py"]
