# Cambiamos alpine por python3.12-bookworm-slim para mayor compatibilidad
FROM ghcr.io/astral-sh/uv:0.11.6-python3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV UV_SYSTEM_PYTHON=1

WORKDIR /app

# Copiamos archivos de dependencias
# El asterisco en README.md* evita que falle si el archivo no existe
COPY pyproject.toml README.md* ./

# Instalamos las dependencias
RUN uv pip install --no-cache .

# Copiamos el código
COPY app.py ./

EXPOSE 8080

# Recomendado para AWS: Añadir --server.enableCORS=false y --server.enableXsrfProtection=false
CMD ["streamlit", "run", "app.py", \
     "--server.port=8080", \
     "--server.address=0.0.0.0", \
     "--server.enableCORS=false", \
     "--server.enableXsrfProtection=false"]
