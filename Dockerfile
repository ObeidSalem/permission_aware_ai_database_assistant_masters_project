FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client socat && rm -rf /var/lib/apt/lists/*
WORKDIR /project
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY code code
COPY data data
ENV LOCALAPPDATA=/state PSQL=psql DEMO_HOST=0.0.0.0 PYTHONUTF8=1 PYTHONUNBUFFERED=1
RUN mkdir -p /state/minor_project_mongo
# socat passes requests for the AI model to Ollama on the computer itself
CMD ["sh", "-c", "socat TCP-LISTEN:11434,fork,reuseaddr TCP:host.docker.internal:11434 & exec python -B code/review.py all"]
