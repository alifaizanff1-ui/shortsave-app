FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home appuser
COPY app.py .
USER appuser
ENV PYTHONUNBUFFERED=1 PORT=8000
CMD ["python", "app.py"]
