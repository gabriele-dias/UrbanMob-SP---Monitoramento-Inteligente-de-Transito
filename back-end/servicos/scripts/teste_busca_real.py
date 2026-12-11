"""Consulta o /buscar de um servidor local real (que fala com o Nominatim de verdade).

Uso:
    python scripts/teste_busca_real.py [URL_BASE] [SAIDA_JSON]

Padrão: http://127.0.0.1:5000 e ../../evidencias/busca_real.json (raiz do repositório).
Respeita a política do Nominatim: espera pelo menos 1,1 s entre consultas (o
limitador do servidor também recusaria com 429 se fosse mais rápido). Se o arquivo
de saída já existir, as novas tentativas são ACRESCENTADAS, para guardar o
histórico de todas as execuções, inclusive as que falharam.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ENDERECOS = [
    "Praça da Sé, São Paulo",
    "Avenida Paulista, 1000",
    "Estação da Luz",
    "Parque Ibirapuera",
    "Mercado Municipal de São Paulo",
    "Rua inexistente xyzzy 99999",
]
INTERVALO_S = 1.1


def consultar(base, endereco):
    url = base + "/buscar?" + urllib.parse.urlencode({"endereco": endereco})
    instante = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            status, corpo = r.status, json.loads(r.read())
    except urllib.error.HTTPError as erro:
        status, corpo = erro.code, json.loads(erro.read() or b"{}")
    except Exception as erro:  # noqa: BLE001
        status, corpo = None, {"erro": repr(erro)}
    ms = round((time.perf_counter() - inicio) * 1000, 1)
    return {
        "endereco": endereco,
        "status": status,
        "tempo_ms": ms,
        "nome": corpo.get("nome"),
        "latitude": corpo.get("latitude"),
        "longitude": corpo.get("longitude"),
        "erro": corpo.get("erro"),
        "data_hora": instante,
    }


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000"
    raiz = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    saida = sys.argv[2] if len(sys.argv) > 2 else os.path.join(raiz, "evidencias", "busca_real.json")

    anteriores = []
    if os.path.exists(saida):
        with open(saida, encoding="utf-8") as f:
            anteriores = json.load(f)

    novas = []
    for i, endereco in enumerate(ENDERECOS):
        if i:
            time.sleep(INTERVALO_S)
        r = consultar(base, endereco)
        novas.append(r)
        print(f"{r['status']}  {r['tempo_ms']:>7.1f} ms  {endereco} -> {r['nome'] or r['erro']}")

    os.makedirs(os.path.dirname(saida), exist_ok=True)
    with open(saida, "w", encoding="utf-8") as f:
        json.dump(anteriores + novas, f, ensure_ascii=False, indent=2)
    print(f"\n{len(novas)} tentativas gravadas em {saida} (total no arquivo: {len(anteriores) + len(novas)})")


if __name__ == "__main__":
    main()
