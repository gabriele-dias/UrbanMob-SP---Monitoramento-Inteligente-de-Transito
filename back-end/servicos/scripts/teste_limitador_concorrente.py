"""Prova o limitador do /buscar sob concorrência, por HTTP, com Nominatim simulado.

Uso:
    python scripts/teste_limitador_concorrente.py <pasta back-end/servicos> [N]

Sobe um falso Nominatim rápido que conta quantas consultas recebeu e a API Flask
(servidor threaded). Dispara N (padrão 20) buscas simultâneas com endereços
diferentes, depois repete o primeiro endereço (deve vir do cache) e espera o
intervalo para uma nova busca passar. Esperado: 1 consulta ao serviço externo,
1 resposta 200 e N-1 respostas 429 na rajada.
"""

import json
import logging
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from werkzeug.serving import make_server


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    pasta = os.path.abspath(sys.argv[1])
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    sys.path.insert(0, pasta)
    os.chdir(pasta)

    from configuracao import Config  # noqa: E402
    import app as modulo_app  # noqa: E402
    from services import busca  # noqa: E402

    logging.disable(logging.CRITICAL)  # sem log de acesso nem traceback dos 502 na saída

    consultas_externas = []
    trava = threading.Lock()

    class NominatimRapido(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            with trava:
                consultas_externas.append((time.monotonic(), self.path))
            corpo = json.dumps([{"display_name": "Simulado", "lat": "-23.5", "lon": "-46.6"}]).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(corpo)

        def log_message(self, *args):
            pass

    falso = ThreadingHTTPServer(("127.0.0.1", 0), NominatimRapido)
    threading.Thread(target=falso.serve_forever, daemon=True).start()
    Config.NOMINATIM_URL = f"http://127.0.0.1:{falso.server_port}/search"
    busca.cache.limpar()
    busca.limitador.reiniciar()

    servidor = make_server("127.0.0.1", 0, modulo_app.app, threaded=True)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{servidor.server_port}"

    def get(caminho, barreira=None):
        if barreira:
            barreira.wait()
        try:
            with urllib.request.urlopen(base + caminho, timeout=15) as r:
                r.read()
                return r.status, r.headers.get("Retry-After")
        except urllib.error.HTTPError as erro:
            return erro.code, erro.headers.get("Retry-After")

    print(f"# teste_limitador_concorrente | {n} buscas simultâneas, Nominatim simulado")
    print(f"# intervalo mínimo por processo: {Config.NOMINATIM_INTERVALO_MINIMO_SECONDS} s")

    barreira = threading.Barrier(n)
    with ThreadPoolExecutor(max_workers=n) as executor:
        futuros = [executor.submit(get, f"/buscar?endereco=endereco+{i}", barreira) for i in range(n)]
        resultados = [f.result() for f in futuros]
    contagem = Counter(s for s, _ in resultados)
    retry = {r for s, r in resultados if s == 429}
    print(f"\nRajada: {dict(sorted(contagem.items()))} | Retry-After nas 429: {sorted(retry)}")
    print(f"Consultas que chegaram ao Nominatim simulado: {len(consultas_externas)}")

    aprovado = next(i for i, (s, _) in enumerate(resultados) if s == 200)
    status_cache, _ = get(f"/buscar?endereco=ENDERECO%20%20{aprovado}")
    print(f"Repetição do endereço aprovado (variação de caixa/espaços): HTTP {status_cache}, "
          f"consultas externas = {len(consultas_externas)}")

    time.sleep(Config.NOMINATIM_INTERVALO_MINIMO_SECONDS + 0.1)
    status_depois, _ = get("/buscar?endereco=outro+endereco")
    print(f"Nova busca após o intervalo: HTTP {status_depois}, consultas externas = {len(consultas_externas)}")

    ok = (contagem.get(200) == 1 and contagem.get(429) == n - 1 and status_cache == 200
          and status_depois == 200 and len(consultas_externas) == 2)
    print(f"\nRESULTADO: {'APROVADO' if ok else 'REPROVADO'}")

    servidor.shutdown()
    falso.shutdown()


if __name__ == "__main__":
    main()
