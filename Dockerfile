FROM postgres:15-bookworm

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV DB_NAME=lab_instrument
ENV DB_USER=lab_user
ENV DB_PASSWORD=lab_pass
ENV DB_HOST=localhost
ENV DB_PORT=5432
ENV PGDATA=/var/lib/postgresql/15/main

WORKDIR /app

RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    gcc \
    libpq-dev \
    git \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /venv
ENV PATH="/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN chmod +x /app/entrypoint.sh && \
    git config --global user.email "root@localhost" && \
    git config --global user.name "Root" && \
    git init && \
    git add . && \
    git commit -m "Initial baseline"

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
