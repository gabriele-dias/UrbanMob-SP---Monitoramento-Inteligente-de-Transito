import threading
import time

import requests

from configuracao import Config


class GeocodingError(Exception):
    pass


class LimiteExcedido(Exception):
    """Uma nova consulta ao Nominatim agora violaria o intervalo mínimo."""


def normalizar_endereco(endereco):
    return " ".join(endereco.lower().split())


class CacheBusca:
    """Cache em memória com TTL, seguro para várias threads do mesmo processo.

    Guarda resultados encontrados e também "não encontrado" (None). Erros do
    serviço externo nunca chegam aqui, porque são exceções.
    """

    _AUSENTE = object()

    def __init__(self, ttl_segundos, max_entradas, relogio=time.monotonic):
        self._ttl = ttl_segundos
        self._max = max_entradas
        self._relogio = relogio
        self._lock = threading.Lock()
        self._itens = {}

    def obter(self, chave):
        """Devolve o valor guardado ou CacheBusca._AUSENTE."""
        with self._lock:
            item = self._itens.get(chave)
            if item is None:
                return self._AUSENTE
            expira_em, valor = item
            if self._relogio() >= expira_em:
                del self._itens[chave]
                return self._AUSENTE
            return valor

    def guardar(self, chave, valor):
        with self._lock:
            agora = self._relogio()
            if chave not in self._itens and len(self._itens) >= self._max:
                self._itens = {
                    k: v for k, v in self._itens.items() if v[0] > agora
                }
                if len(self._itens) >= self._max:
                    # Remove a entrada mais antiga (dict preserva a ordem de inserção).
                    del self._itens[next(iter(self._itens))]
            self._itens[chave] = (agora + self._ttl, valor)

    def limpar(self):
        with self._lock:
            self._itens.clear()

    def __len__(self):
        with self._lock:
            return len(self._itens)


class LimitadorTaxa:
    """Permite no máximo uma consulta a cada `intervalo_segundos` neste processo."""

    def __init__(self, intervalo_segundos, relogio=time.monotonic):
        self._intervalo = intervalo_segundos
        self._relogio = relogio
        self._lock = threading.Lock()
        self._ultima = None

    def tentar_reservar(self):
        with self._lock:
            agora = self._relogio()
            if self._ultima is not None and agora - self._ultima < self._intervalo:
                return False
            self._ultima = agora
            return True

    def reiniciar(self):
        with self._lock:
            self._ultima = None


cache = CacheBusca(Config.BUSCA_CACHE_TTL_SECONDS, Config.BUSCA_CACHE_MAX_ENTRADAS)
limitador = LimitadorTaxa(Config.NOMINATIM_INTERVALO_MINIMO_SECONDS)


def buscar_endereco(endereco):
    chave = normalizar_endereco(endereco)
    em_cache = cache.obter(chave)
    if em_cache is not CacheBusca._AUSENTE:
        return em_cache

    if not limitador.tentar_reservar():
        raise LimiteExcedido()

    resultado = _consultar_nominatim(endereco)
    cache.guardar(chave, resultado)
    return resultado


def _consultar_nominatim(endereco):
    try:
        response = requests.get(
            Config.NOMINATIM_URL,
            params={
                "q": endereco,
                "format": "jsonv2",
                "limit": 1,
                "countrycodes": "br",
                "accept-language": "pt-BR",
            },
            headers={"User-Agent": Config.NOMINATIM_USER_AGENT},
            timeout=Config.GEOCODING_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        resultados = response.json()
    except (requests.RequestException, ValueError) as error:
        raise GeocodingError("Serviço de busca indisponível") from error

    if not isinstance(resultados, list):
        raise GeocodingError("Resposta inválida do serviço de busca")
    if not resultados:
        return None

    resultado = resultados[0]
    try:
        return {
            "nome": resultado["display_name"],
            "latitude": float(resultado["lat"]),
            "longitude": float(resultado["lon"]),
        }
    except (KeyError, TypeError, ValueError) as error:
        raise GeocodingError("Resposta inválida do serviço de busca") from error
