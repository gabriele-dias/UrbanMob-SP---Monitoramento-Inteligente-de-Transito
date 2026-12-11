import threading
import unittest
from unittest.mock import MagicMock, patch

import requests

from app import create_app
from services import busca
from services.busca import CacheBusca, GeocodingError, LimitadorTaxa


class UrbanMobApiTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_dashboard_returns_city_metrics(self):
        response = self.client.get("/traffic")

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["cidade"], "São Paulo")
        self.assertEqual(payload["regioes_monitoradas"], 5)
        self.assertIn("ultima_atualizacao", payload)

    def test_root_and_status_are_available(self):
        self.assertEqual(self.client.get("/").get_json()["api"], "UrbanMob SP")
        self.assertEqual(
            self.client.get("/status").get_json(),
            {"status": "online"},
        )

    def test_region_traffic_is_case_insensitive(self):
        response = self.client.get("/traffic/zOnA sUl")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["regiao"], "Zona Sul")

    def test_unknown_region_returns_json_not_found(self):
        response = self.client.get("/regioes/Regiao inexistente")

        self.assertEqual(response.status_code, 404)
        self.assertIn("erro", response.get_json())

    def test_regions_include_map_and_traffic_fields(self):
        response = self.client.get("/regioes")
        regions = response.get_json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(regions), 5)
        self.assertTrue(
            all(
                {"latitude", "longitude", "intensidade", "velocidade_media"}
                <= region.keys()
                for region in regions
            )
        )

    def test_map_endpoint_uses_native_maps_without_external_tiles(self):
        response = self.client.get("/mapa")
        payload = response.get_json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["provedor"], "nativo")
        self.assertFalse(payload["tiles_externos"])
        self.assertEqual(
            payload["provedores_por_plataforma"]["android"],
            "Google Maps",
        )

    def test_search_requires_an_address(self):
        response = self.client.get("/buscar")

        self.assertEqual(response.status_code, 400)
        self.assertIn("erro", response.get_json())

    @patch("rotas.buscar_endereco", return_value=None)
    def test_search_reports_no_result(self, buscar_endereco_mock):
        response = self.client.get("/buscar?endereco=rua+inexistente")

        self.assertEqual(response.status_code, 404)
        buscar_endereco_mock.assert_called_once_with("rua inexistente")

    @patch(
        "rotas.buscar_endereco",
        return_value={"nome": "Avenida Paulista", "latitude": -23.56, "longitude": -46.65},
    )
    def test_search_returns_coordinates(self, buscar_endereco_mock):
        response = self.client.get("/buscar?endereco=avenida+paulista")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["nome"], "Avenida Paulista")
        self.assertIn("latitude", response.get_json())
        buscar_endereco_mock.assert_called_once_with("avenida paulista")

    @patch("rotas.buscar_endereco", side_effect=GeocodingError("upstream"))
    def test_search_reports_upstream_failure(self, buscar_endereco_mock):
        response = self.client.get("/buscar?endereco=avenida+paulista")

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.get_json(), {"erro": "Serviço de busca indisponível"})



class RelogioFalso:
    def __init__(self):
        self.agora = 1000.0

    def __call__(self):
        return self.agora

    def avancar(self, segundos):
        self.agora += segundos


def resposta_nominatim(display_name="Avenida Paulista, São Paulo", lat="-23.56", lon="-46.65"):
    resposta = MagicMock()
    resposta.raise_for_status.return_value = None
    resposta.json.return_value = [
        {"display_name": display_name, "lat": lat, "lon": lon}
    ]
    return resposta


class BuscaCacheELimiteTests(unittest.TestCase):
    """Cache e limitador do /buscar, com o Nominatim simulado (requests.get)."""

    def setUp(self):
        self.relogio = RelogioFalso()
        cache = CacheBusca(ttl_segundos=600, max_entradas=500, relogio=self.relogio)
        limitador = LimitadorTaxa(intervalo_segundos=1.0, relogio=self.relogio)
        for alvo, valor in (("cache", cache), ("limitador", limitador)):
            patcher = patch.object(busca, alvo, valor)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = create_app().test_client()

    @patch("services.busca.requests.get")
    def test_cache_avoids_second_nominatim_call(self, get_mock):
        get_mock.return_value = resposta_nominatim()

        primeira = self.client.get("/buscar?endereco=Avenida+Paulista")
        self.relogio.avancar(0.1)
        segunda = self.client.get("/buscar?endereco=avenida%20%20PAULISTA")

        self.assertEqual(primeira.status_code, 200)
        self.assertEqual(segunda.status_code, 200)
        self.assertEqual(primeira.get_json(), segunda.get_json())
        self.assertEqual(get_mock.call_count, 1)

    @patch("services.busca.requests.get")
    def test_cache_expires_after_ttl(self, get_mock):
        get_mock.return_value = resposta_nominatim()

        self.client.get("/buscar?endereco=avenida+paulista")
        self.relogio.avancar(601)
        resposta = self.client.get("/buscar?endereco=avenida+paulista")

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(get_mock.call_count, 2)

    @patch("services.busca.requests.get")
    def test_rate_limit_returns_429_when_exceeded(self, get_mock):
        get_mock.return_value = resposta_nominatim()

        primeira = self.client.get("/buscar?endereco=avenida+paulista")
        self.relogio.avancar(0.5)
        segunda = self.client.get("/buscar?endereco=pra%C3%A7a+da+s%C3%A9")
        self.relogio.avancar(0.6)
        terceira = self.client.get("/buscar?endereco=pra%C3%A7a+da+s%C3%A9")

        self.assertEqual(primeira.status_code, 200)
        self.assertEqual(segunda.status_code, 429)
        self.assertEqual(
            segunda.get_json(),
            {"erro": "Muitas pesquisas em sequência. Tente novamente em instantes."},
        )
        self.assertEqual(segunda.headers["Retry-After"], "1")
        self.assertEqual(terceira.status_code, 200)
        self.assertEqual(get_mock.call_count, 2)

    @patch("services.busca.requests.get")
    def test_nominatim_error_is_not_cached(self, get_mock):
        get_mock.side_effect = [requests.Timeout("lento"), resposta_nominatim()]

        falha = self.client.get("/buscar?endereco=avenida+paulista")
        self.relogio.avancar(1.0)
        sucesso = self.client.get("/buscar?endereco=avenida+paulista")

        self.assertEqual(falha.status_code, 502)
        self.assertEqual(sucesso.status_code, 200)
        self.assertEqual(get_mock.call_count, 2)

    @patch("services.busca.requests.get")
    def test_not_found_is_cached(self, get_mock):
        vazio = MagicMock()
        vazio.raise_for_status.return_value = None
        vazio.json.return_value = []
        get_mock.return_value = vazio

        primeira = self.client.get("/buscar?endereco=rua+inexistente")
        self.relogio.avancar(0.1)
        segunda = self.client.get("/buscar?endereco=rua+inexistente")

        self.assertEqual(primeira.status_code, 404)
        self.assertEqual(segunda.status_code, 404)
        self.assertEqual(get_mock.call_count, 1)

    @patch("services.busca.requests.get")
    def test_rate_limit_holds_under_concurrency(self, get_mock):
        get_mock.return_value = resposta_nominatim()
        barreira = threading.Barrier(20)
        status = []
        status_lock = threading.Lock()

        def pesquisar(indice):
            cliente = create_app().test_client()
            barreira.wait()
            codigo = cliente.get(f"/buscar?endereco=endereco+{indice}").status_code
            with status_lock:
                status.append(codigo)

        threads = [threading.Thread(target=pesquisar, args=(i,)) for i in range(20)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(get_mock.call_count, 1)
        self.assertEqual(status.count(200), 1)
        self.assertEqual(status.count(429), 19)


if __name__ == "__main__":
    unittest.main()
