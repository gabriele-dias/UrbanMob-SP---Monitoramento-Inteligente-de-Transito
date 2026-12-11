FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    NOMINATIM_INTERVALO_MINIMO_SECONDS=4

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && adduser --disabled-password --gecos "" --uid 10001 appuser

COPY --chown=appuser:appuser . .

USER appuser
EXPOSE 5000

# 4 processos x 2 threads. Cada processo tem cache e limitador próprios, por isso
# o intervalo mínimo por processo é 4 s (média total de 1 consulta/s ao Nominatim).
CMD ["gunicorn", "-w", "4", "--threads", "2", "-b", "0.0.0.0:5000", "--access-logfile", "-", "app:app"]
