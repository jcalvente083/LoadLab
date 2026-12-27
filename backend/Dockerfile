# API de LoadLab. Vale igual para un PC (amd64) que para una Raspberry Pi con sistema de 64 bits (arm64).
FROM ghcr.io/astral-sh/uv:bookworm-slim

# UV_PYTHON: la misma versión con la que se pasan los tests en local
ENV PYTHONUNBUFFERED=1 \
    UV_PYTHON=3.12 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_INSTALL_DIR=/opt/uv-python \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# 1) Dependencias primero: esta capa solo se reconstruye si cambian pyproject.toml o uv.lock
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache

# 2) Código y configuración. El código busca config/ junto a src/: por eso se usa desde aquí
#    (PYTHONPATH) en vez de instalarlo como paquete.
COPY src ./src
COPY config ./config
ENV PYTHONPATH=/app/src

# 3) Usuario sin privilegios. Solo puede escribir en /datos, donde se monta el volumen de la base de datos
RUN useradd --uid 1000 --create-home app && install -d -o app -g app /datos
USER app
ENV PANEL_BD=sqlite:////datos/panel.sqlite
VOLUME /datos

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/salud', timeout=4)"]

ENTRYPOINT []
CMD ["uvicorn", "panel.api:app", "--host", "0.0.0.0", "--port", "8000"]
