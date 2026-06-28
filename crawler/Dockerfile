FROM python:3.11-slim

WORKDIR /opt/crawler
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# по умолчанию образ используется как exporter метрик
CMD ["python", "-u", "exporter.py"]
