import os


class Config:
    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
    NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
    NOMINATIM_USER_AGENT = os.getenv(
        "NOMINATIM_USER_AGENT",
        "UrbanMobSP/1.0 (mobile urban mobility project)",
    )
    GEOCODING_TIMEOUT_SECONDS = 5
    # Cache das buscas de endereço (em memória, por processo).
    BUSCA_CACHE_TTL_SECONDS = int(os.getenv("BUSCA_CACHE_TTL_SECONDS", "600"))
    BUSCA_CACHE_MAX_ENTRADAS = int(os.getenv("BUSCA_CACHE_MAX_ENTRADAS", "500"))
    # Intervalo mínimo entre consultas ao Nominatim, por processo. A política do
    # Nominatim é de no máximo 1 requisição por segundo; com N processos do
    # Gunicorn, use N segundos aqui para manter a média total em 1 por segundo.
    NOMINATIM_INTERVALO_MINIMO_SECONDS = float(
        os.getenv("NOMINATIM_INTERVALO_MINIMO_SECONDS", "1.0")
    )
