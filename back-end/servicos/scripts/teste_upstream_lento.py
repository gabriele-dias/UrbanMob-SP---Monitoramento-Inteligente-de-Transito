"""Simula um Nominatim lento e mede o efeito na API.

Uso:
    python scripts/teste_upstream_lento.py <pasta back-end/servicos> [ATRASO_S]

O script sobe, no próprio processo:
  1. um falso Nominatim que demora ATRASO_S segundos (padrão 10) para responder;
  2. a API Flask (servidor threaded do Werkzeug) apontando para ele.

Depois dispara 5 buscas ao /buscar (todas vão esperar o falso Nominatim) e, ao
mesmo tempo, 50 requisições ao /traffic. Mostra:
  - se o /buscar devolve 502 perto do timeout de geocodificação (5 s);
  - se as rotas que não dependem do serviço externo continuam rápidas.
O limitador de taxa é desligado nesta execução (intervalo 0) para que as 5 buscas
cheguem ao serviço lento; o objetivo aqui é medir o timeout, não o limitador.
"""

import json
import logging
import os
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from werkzeug.serving import make_server


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    pasta = os.path.abspath(sys.argv[1])
    atraso = float(sys.argv[2]) if len(sys.argv) > 2 else 10.0
    sys.path.insert(0, pasta)
    os.chdir(pasta)

    os.environ["NOMINATIM_INTERVALO_MINIMO_SECONDS"] = "0"
    from configuracao import Config  # noqa: E402
    import app as modulo_app  # noqa: E402
    from services import busca  # noqa: E402

    logging.disable(logging.CRITICAL)  # sem log de acesso nem traceback dos 502 na saída

    class NominatimLento(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            time.sleep(atraso)
            corpo = json.dumps([{"display_name": "Lento", "lat": "-23.5", "lon": "-46.6"}]).encode()
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(corpo)
            except OSError:
                pass  # o cliente já desistiu por timeout

        def log_message(self, *args):
            pass

    falso = ThreadingHTTPServer(("127.0.0.1", 0), NominatimLento)
    falso.daemon_threads = True
    threading.Thread(target=falso.serve_forever, daemon=True).start()
    Config.NOMINATIM_URL = f"http://127.0.0.1:{falso.server_port}/search"
    busca.limitador = busca.LimitadorTaxa(0)
    busca.cache.limpar()

    servidor = make_server("127.0.0.1", 0, modulo_app.app, threaded=True)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{servidor.server_port}"

    def get(caminho):
        inicio = time.perf_counter()
        try:
            with urllib.request.urlopen(base + caminho, timeout=30) as r:
                r.read()
                status = r.status
        except urllib.error.HTTPError as erro:
            status = erro.code
        return status, (time.perf_counter() - inicio) * 1000

    print(f"# teste_upstream_lento | Nominatim simulado com atraso de {atraso:.0f} s")
    print(f"# timeout de geocodificação configurado: {Config.GEOCODING_TIMEOUT_SECONDS} s")

    base_traffic = [get("/traffic")[1] for _ in range(20)]
    print(f"\n/traffic sem carga (20 sequenciais): mediana {statistics.median(base_traffic):.1f} ms")

    with ThreadPoolExecutor(max_workers=60) as executor:
        buscas = [executor.submit(get, f"/buscar?endereco=lento+{i}") for i in range(5)]
        time.sleep(0.3)  # garante que as buscas já estão presas no serviço lento
        consultas = [executor.submit(get, "/traffic") for _ in range(50)]
        res_consultas = [f.result() for f in consultas]
        res_buscas = [f.result() for f in buscas]

    tempos = [ms for _, ms in res_consultas]
    ok = sum(1 for s, _ in res_consultas if s == 200)
    print(f"/traffic com 5 buscas presas (50 simultâneas): {ok}/50 com 200, "
          f"mediana {statistics.median(tempos):.1f} ms, máx {max(tempos):.1f} ms")
    print("\n/buscar contra o serviço lento:")
    for i, (status, ms) in enumerate(res_buscas, 1):
        print(f"  busca {i}: HTTP {status} em {ms / 1000:.2f} s")

    servidor.shutdown()
    falso.shutdown()


if __name__ == "__main__":
    main()
