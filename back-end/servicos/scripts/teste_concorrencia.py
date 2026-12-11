"""Dispara requisições simultâneas às rotas de consulta e mede latência.

Uso:
    python scripts/teste_concorrencia.py [URL_BASE] [CONCORRENCIA] [RODADAS]

Padrão: http://127.0.0.1:5000, 50 requisições simultâneas por rota, 1 rodada.
Para cada rota, verifica se todas as respostas foram 200 e se o corpo foi igual
em todas (os dados regionais são somente leitura, então devem coincidir).
Só usa a biblioteca padrão; não consulta o /buscar (que depende do Nominatim).
"""

import json
import platform
import statistics
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROTAS = ["/status", "/traffic", "/traffic/Zona%20Sul", "/regioes", "/regioes/Centro", "/mapa"]


def normalizar(corpo):
    dados = json.loads(corpo)
    if isinstance(dados, dict):
        dados.pop("ultima_atualizacao", None)  # muda a cada chamada por desenho
    return json.dumps(dados, sort_keys=True)


def requisitar(url, barreira):
    barreira.wait()
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=15) as resposta:
            corpo = resposta.read()
            status = resposta.status
    except Exception as erro:  # noqa: BLE001 - registra qualquer falha
        return {"ok": False, "ms": (time.perf_counter() - inicio) * 1000, "erro": repr(erro)}
    return {
        "ok": status == 200,
        "ms": (time.perf_counter() - inicio) * 1000,
        "corpo": normalizar(corpo),
    }


def percentil(valores, p):
    ordenados = sorted(valores)
    indice = max(0, min(len(ordenados) - 1, round(p / 100 * len(ordenados)) - 1))
    return ordenados[indice]


def rodar(base, concorrencia):
    linhas = []
    for rota in ROTAS:
        barreira = threading.Barrier(concorrencia)
        with ThreadPoolExecutor(max_workers=concorrencia) as executor:
            futuros = [executor.submit(requisitar, base + rota, barreira) for _ in range(concorrencia)]
            resultados = [f.result() for f in futuros]
        tempos = [r["ms"] for r in resultados]
        sucesso = sum(r["ok"] for r in resultados)
        corpos = {r.get("corpo") for r in resultados if r["ok"]}
        erros = [r["erro"] for r in resultados if "erro" in r]
        linhas.append({
            "rota": rota,
            "sucesso": sucesso,
            "total": concorrencia,
            "mediana": statistics.median(tempos),
            "p95": percentil(tempos, 95),
            "max": max(tempos),
            "consistente": len(corpos) <= 1,
            "erros": erros[:3],
        })
    return linhas


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000"
    concorrencia = int(sys.argv[2]) if len(sys.argv) > 2 else 50
    rodadas = int(sys.argv[3]) if len(sys.argv) > 3 else 1

    print(f"# teste_concorrencia | alvo={base} | {concorrencia} simultâneas por rota")
    print(f"# cliente: {platform.platform()} | Python {platform.python_version()}")
    with urllib.request.urlopen(base + "/status", timeout=5) as r:  # aquecimento
        r.read()
    for n in range(1, rodadas + 1):
        print(f"\n## rodada {n} | {time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'rota':<22}{'sucesso':>9}{'mediana_ms':>12}{'p95_ms':>9}{'max_ms':>9}  consistente")
        linhas = rodar(base, concorrencia)
        for l in linhas:
            print(
                f"{l['rota']:<22}{l['sucesso']:>4}/{l['total']:<4}{l['mediana']:>12.1f}"
                f"{l['p95']:>9.1f}{l['max']:>9.1f}  {'sim' if l['consistente'] else 'NÃO'}"
            )
            for erro in l["erros"]:
                print(f"    erro: {erro}")
        todos = [l for l in linhas]
        total_ok = sum(l["sucesso"] for l in todos)
        total = sum(l["total"] for l in todos)
        print(f"TOTAL rodada {n}: {total_ok}/{total} com sucesso ({100 * total_ok / total:.1f}%)")
        print("RESUMO_JSON " + json.dumps({"rodada": n, "linhas": linhas}, ensure_ascii=False))


if __name__ == "__main__":
    main()
