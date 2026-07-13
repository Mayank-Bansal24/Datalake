FROM python:3.11-slim
WORKDIR /app
RUN pip install requests
COPY register_connectors.py .
CMD ["python", "register_connectors.py"]
