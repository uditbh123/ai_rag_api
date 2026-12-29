FROM python:3.11-slim
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
# Build the knowledge base now, so the API can search as soon as it starts
RUN python embed.py

# Ollama runs on the host, not in this container
ENV OLLAMA_HOST=host.docker.internal:11434
EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
