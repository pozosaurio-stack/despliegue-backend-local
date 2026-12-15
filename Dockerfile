# Etapa 1. Construimos un entorno aislado sin instalar pip dentro de él.
FROM python:3.12-bookworm AS construccion
WORKDIR /build
COPY requirements.txt .
RUN python -m venv --without-pip /opt/venv \
    && python -m pip --python /opt/venv install --no-cache-dir --no-compile \
       --only-binary=:all: -r requirements.txt \
    && /opt/venv/bin/python -c "import fastapi, fastapi_offline, psycopg, uvicorn"

# Etapa 2. El servidor solo recibe el entorno y el código que utiliza.
FROM python:3.12-slim-bookworm AS ejecucion
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /servicio
COPY --from=construccion /opt/venv /opt/venv
COPY app/ ./app/
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
