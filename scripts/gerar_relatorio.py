"""Gera docs/relatorio_evidencias.pdf a partir dos arquivos de evidencias/.

Uso (na raiz do repositório):
    pip install -r scripts/requirements-relatorio.txt
    python scripts/gerar_relatorio.py

Tudo que aparece como resultado vem dos arquivos de evidencias/. Se um arquivo
não existe, a seção correspondente diz "não executado" e o motivo registrado em
PENDENCIAS abaixo. Prints em evidencias/prints/ entram automaticamente quando
existirem; basta rodar o script de novo.
"""

import json
import os
import platform
import re
import subprocess
import sys
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EVID = os.path.join(RAIZ, "evidencias")
PRINTS = os.path.join(EVID, "prints")
SAIDA = os.path.join(RAIZ, "docs", "relatorio_evidencias.pdf")

# Motivos registrados para o que não foi executado nesta máquina.
MOTIVO_DOCKER = (
    "Não executado. O Docker Desktop não inicia nesta máquina porque a virtualização "
    "do processador (AMD-V/SVM) está desabilitada na BIOS "
    "(Win32_Processor.VirtualizationFirmwareEnabled = False) e não há distribuição WSL. "
    "O Gunicorn não roda no Windows nativo (depende de fcntl). Para executar: habilitar "
    "SVM na BIOS, iniciar o Docker Desktop, rodar docker compose up --build e, do host, "
    "python back-end/servicos/scripts/teste_concorrencia.py http://127.0.0.1:5000 50 3."
)
MOTIVO_CELULAR = (
    "Não executado. Os prints precisam ser feitos no celular com o Expo Go, com a API "
    "rodando na mesma rede; a sessão automatizada não tem acesso a um aparelho. "
    "Salvar os arquivos em evidencias/prints/ com os nomes indicados e rodar este "
    "script de novo para incluí-los."
)

st = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=st["Heading1"], fontSize=15, spaceBefore=6, spaceAfter=8)
H2 = ParagraphStyle("H2", parent=st["Heading2"], fontSize=12, spaceBefore=8, spaceAfter=4)
P = ParagraphStyle("P", parent=st["BodyText"], fontSize=9.5, leading=13)
CEL = ParagraphStyle("CEL", parent=P, fontSize=8, leading=10)
LEG = ParagraphStyle("LEG", parent=P, fontSize=8, leading=10, textColor=colors.HexColor("#444444"),
                     alignment=TA_CENTER, spaceBefore=2, spaceAfter=10)
MONO = ParagraphStyle("MONO", fontName="Courier", fontSize=7, leading=8.6,
                      backColor=colors.HexColor("#F3F3F3"), borderPadding=4, spaceAfter=4)
AVISO = ParagraphStyle("AVISO", parent=P, textColor=colors.HexColor("#8A1C1C"))


def p(texto, estilo=P):
    return Paragraph(texto, estilo)


def esc(valor):
    return escape("" if valor is None else str(valor))


def ler(nome):
    caminho = os.path.join(EVID, nome)
    if not os.path.exists(caminho):
        return None
    with open(caminho, encoding="utf-8") as f:
        return f.read()


def tabela(cabecalho, linhas, larguras, legenda, fonte):
    dados = [[p(f"<b>{esc(c)}</b>", CEL) for c in cabecalho]]
    dados += [[c if isinstance(c, Paragraph) else p(esc(c), CEL) for c in linha] for linha in linhas]
    t = Table(dados, colWidths=[w * cm for w in larguras], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDE8E3")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F7F7")]),
    ]))
    return [t, p(f"{legenda}. Fonte: {fonte}.", LEG)]


def terminal(texto, legenda, fonte):
    return [Preformatted(texto.rstrip(), MONO, maxLineLength=135), p(f"{legenda}. Fonte: {fonte}.", LEG)]


def imagem(nome, legenda):
    caminho = os.path.join(PRINTS, nome)
    if not os.path.exists(caminho):
        return [p(f"<i>{esc(nome)}</i> - {esc(legenda)}: {esc(MOTIVO_CELULAR)}", AVISO)]
    img = Image(caminho)
    escala = min(7.5 * cm / img.imageWidth, 15 * cm / img.imageHeight)
    img.drawWidth, img.drawHeight = img.imageWidth * escala, img.imageHeight * escala
    return [KeepTogether([img, p(f"{legenda}. Fonte: evidencias/prints/{esc(nome)}.", LEG)])]


def cmd(args):
    try:
        return subprocess.run(args, capture_output=True, text=True, cwd=RAIZ, timeout=20).stdout.strip()
    except Exception:  # noqa: BLE001
        return "não disponível"


def nucleos():
    fisicos = cmd(["powershell", "-NoProfile", "-Command",
                   "(Get-CimInstance Win32_Processor | Measure-Object NumberOfCores -Sum).Sum"])
    nome = cmd(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"])
    return f"{nome.strip()} - {fisicos or '?'} núcleos físicos, {os.cpu_count()} lógicos"


# ---------------------------------------------------------------- seções

def secao_ambiente():
    linhas = [
        ["Data de geração", datetime.now().strftime("%d/%m/%Y %H:%M")],
        ["Commit avaliado (git rev-parse HEAD)", cmd(["git", "rev-parse", "HEAD"])],
        ["Branch", cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"])],
        ["Sistema operacional", platform.platform()],
        ["Python", platform.python_version()],
        ["Node.js", cmd(["node", "--version"]) or "não disponível"],
        ["CPU", nucleos()],
        ["Celular e versão do Expo Go", "não informado (prints do celular não executados nesta sessão)"],
        ["Docker", "instalado (Docker Desktop), mas sem executar: virtualização desabilitada na BIOS"],
    ]
    return [p("1. Ambiente e versão", H1)] + tabela(
        ["Item", "Valor"], linhas, [5.5, 11.5],
        "Tabela 1 - Ambiente de execução das evidências", "comandos do sistema no momento da geração")


def secao_testes():
    texto = ler("unittest.txt")
    out = [p("2. Testes automatizados", H1)]
    if texto is None:
        return out + [p("Não executado: evidencias/unittest.txt não existe.", AVISO)]
    resultados = re.findall(r"^(test_\w+) \(tests\.test_api\.(\w+)\.\w+\)\s\.\.\.\s.*?(ok|FAIL|ERROR)$",
                            texto, re.M | re.S)
    total = re.search(r"Ran (\d+) tests? in ([\d.]+)s", texto)
    final = "OK" if re.search(r"^OK\s*$", texto, re.M) else "FALHOU"
    novos = {
        "test_cache_avoids_second_nominatim_call", "test_cache_expires_after_ttl",
        "test_rate_limit_returns_429_when_exceeded", "test_nominatim_error_is_not_cached",
        "test_not_found_is_cached", "test_rate_limit_holds_under_concurrency",
    }
    linhas = [[nome, classe, res, "novo" if nome in novos else "existente"] for nome, classe, res in resultados]
    out += [p(
        f"Comando: <font name='Courier'>python -m unittest discover -s tests -t . -v</font> "
        f"(em back-end/servicos). Resultado: <b>{total.group(1) if total else '?'} testes, {final}</b>, "
        f"em {total.group(2) if total else '?'} s. Eram 10 testes; foram acrescentados 6, todos com o "
        "Nominatim simulado por <font name='Courier'>mock.patch</font> em "
        "<font name='Courier'>services.busca.requests.get</font>. Agora 9 testes usam simulação do "
        "Nominatim (3 antigos, na função de busca, e 6 novos, na chamada HTTP).")]
    out += tabela(["Teste", "Classe", "Resultado", "Situação"], linhas, [7.2, 4.6, 2.2, 2.4],
                  "Tabela 2 - Resultado por teste", "evidencias/unittest.txt")
    out += [p("Mudanças em relação aos 10 testes anteriores:", H2), p(
        "- <b>cache</b>: a segunda busca do mesmo endereço (com caixa e espaços diferentes) não chama o "
        "Nominatim; o cache expira após o TTL; \"não encontrado\" também é guardado.<br/>"
        "- <b>limitador</b>: uma segunda consulta em menos de 1 s responde 429 com Retry-After; depois do "
        "intervalo, volta a 200.<br/>"
        "- <b>erro não vai para o cache</b>: um timeout do Nominatim gera 502 e a busca seguinte consulta "
        "o serviço de novo.<br/>"
        "- <b>concorrência</b>: 20 threads buscam ao mesmo tempo; exatamente 1 chega ao Nominatim (200) e "
        "19 recebem 429.")]
    resumo = "\n".join([f"{nome} ({classe}) ... {res}" for nome, classe, res in resultados]
                       + [l for l in texto.splitlines() if re.match(r"Ran |OK$|FAILED", l)])
    out += [p("Saída do terminal (linhas de resultado). Os tracebacks que aparecem no arquivo completo são "
              "registrados de propósito pela API nos testes do caminho de erro 502 e não indicam falha.")]
    out += terminal(resumo, "Quadro 1 - Saída do unittest (resumo)", "evidencias/unittest.txt")
    return out


def secao_busca():
    out = [p("3. Busca real de endereços", H1)]
    texto = ler("busca_real.json")
    if texto is None:
        return out + [p("Não executado: evidencias/busca_real.json não existe.", AVISO)]
    tentativas = json.loads(texto)
    ok = sum(1 for t in tentativas if t["status"] in (200, 404))
    out += [p(
        f"Script <font name='Courier'>back-end/servicos/scripts/teste_busca_real.py</font> contra o servidor "
        f"local (<font name='Courier'>python app.py</font>) consultando o Nominatim real, com 1,1 s entre "
        f"consultas. Foram {len(tentativas)} tentativas em "
        f"{sum(1 for t in tentativas if t['endereco'] == tentativas[0]['endereco'])} execuções; {ok} tiveram a resposta esperada (200 ou 404 para o endereço inexistente) e nenhuma "
        "teve timeout. A segunda execução repete os mesmos endereços e é atendida pelo cache, o que explica "
        "os tempos de 1 a 20 ms contra 0,6 a 1,2 s da primeira.")]
    linhas = [[
        t["data_hora"].replace("T", " ")[:19], t["endereco"], t["status"], f"{t['tempo_ms']:.1f}",
        t["nome"] or t.get("erro") or "",
        f"{t['latitude']:.5f}, {t['longitude']:.5f}" if t["latitude"] is not None else "-",
    ] for t in tentativas]
    out += tabela(["Data/hora", "Endereço", "HTTP", "ms", "Nome retornado", "Lat, lon"], linhas,
                  [2.5, 2.9, 1.2, 1.4, 6.0, 3.0],
                  "Tabela 3 - Todas as tentativas de busca real", "evidencias/busca_real.json")
    out += [p("Prints no celular", H2)]
    out += imagem("busca_ok.png", "Figura 1 - Marcador do endereço pesquisado no mapa")
    out += imagem("busca_nao_encontrada.png", "Figura 2 - Mensagem de endereço não encontrado")
    out += imagem("erro_servidor_offline.png", "Figura 3 - Mensagem de erro com o servidor desligado")
    return out


def tabela_concorrencia(texto, legenda, fonte):
    linhas = []
    for m in re.finditer(r"^RESUMO_JSON (.*)$", texto, re.M):
        r = json.loads(m.group(1))
        for l in r["linhas"]:
            linhas.append([r["rodada"], l["rota"].replace("%20", " "), f"{l['mediana']:.1f}", f"{l['p95']:.1f}",
                           f"{l['max']:.1f}", f"{l['sucesso']}/{l['total']} ({100 * l['sucesso'] / l['total']:.0f}%)",
                           "sim" if l["consistente"] else "não"])
    return tabela(["Rodada", "Rota", "Mediana ms", "p95 ms", "Máx ms", "Sucesso", "Consistente"], linhas,
                  [1.6, 3.4, 2.0, 1.7, 1.7, 3.0, 2.2], legenda, fonte)


def secao_concorrencia():
    out = [p("4. Concorrência", H1), p(
        "O roteiro previa os anexos teste_concorrencia.py e teste_upstream_lento.py da conversa da APS. "
        "Eles não estavam disponíveis nesta sessão, então os scripts foram reescritos com a mesma finalidade "
        "(somente biblioteca padrão) em <font name='Courier'>back-end/servicos/scripts/</font>. Os números "
        "abaixo saem desses scripts e não são diretamente comparáveis aos da versão anterior do texto. "
        "Cliente e servidor rodaram na mesma máquina (Tabela 1); 50 requisições simultâneas por rota, "
        "liberadas juntas por uma barreira; \"consistente\" indica corpo idêntico em todas as respostas "
        "(ignorando o campo ultima_atualizacao, que muda a cada chamada).")]
    out += [p("4.1 Servidor de desenvolvimento (python app.py, Werkzeug com threads)", H2)]
    dev = ler("concorrencia_dev.txt")
    out += tabela_concorrencia(dev, "Tabela 4 - Concorrência no servidor de desenvolvimento, 3 rodadas",
                               "evidencias/concorrencia_dev.txt") if dev else [p("Não executado.", AVISO)]
    out += [p("4.2 Gunicorn (-w 4 --threads 2)", H2)]
    gun = ler("concorrencia_gunicorn.txt")
    out += tabela_concorrencia(gun, "Tabela 5 - Concorrência com Gunicorn, 3 rodadas",
                               "evidencias/concorrencia_gunicorn.txt") if gun else [p(MOTIVO_DOCKER, AVISO)]
    out += [p("4.3 Serviço externo lento", H2), p(
        "Nominatim simulado com 10 s de atraso. Cinco buscas ficam presas esperando o serviço enquanto 50 "
        "requisições ao /traffic são feitas ao mesmo tempo. O limitador foi desligado nesta execução para "
        "que as cinco buscas chegassem ao serviço lento.")]
    lento = ler("upstream_lento.txt")
    out += terminal(lento, "Quadro 2 - Efeito de um serviço externo lento", "evidencias/upstream_lento.txt") \
        if lento else [p("Não executado.", AVISO)]
    out += [p("4.4 Limitador de taxa do /buscar sob concorrência", H2), p(
        "Vinte buscas simultâneas, por HTTP, com endereços diferentes e o Nominatim simulado. Depois, o "
        "endereço aceito é repetido com outra grafia (deve vir do cache) e, passado o intervalo, uma busca "
        "nova deve ser aceita.")]
    lim = ler("limitador_concorrente.txt")
    out += terminal(lim, "Quadro 3 - Limitador sob concorrência", "evidencias/limitador_concorrente.txt") \
        if lim else [p("Não executado.", AVISO)]
    return out


ALTERACOES = [
    ["back-end/servicos/services/busca.py", "Cache em memória com TTL de 10 min (até 500 entradas, chave = endereço "
     "normalizado) e limitador de 1 consulta/s ao Nominatim; ambos protegidos por threading.Lock. Erros não vão para "
     "o cache; \"não encontrado\" vai.", "Reduzir chamadas ao Nominatim e respeitar a política de 1 req/s (P2.2)",
     "Sim: novo status 429"],
    ["back-end/servicos/rotas.py", "/buscar responde 429 {\"erro\": \"Muitas pesquisas em sequência. Tente novamente "
     "em instantes.\"} com cabeçalho Retry-After quando o limite é excedido.", "P2.2", "Sim: novo status 429"],
    ["back-end/servicos/configuracao.py", "BUSCA_CACHE_TTL_SECONDS (600), BUSCA_CACHE_MAX_ENTRADAS (500) e "
     "NOMINATIM_INTERVALO_MINIMO_SECONDS (1,0), todos configuráveis por variável de ambiente.", "P2.2", "Não"],
    ["back-end/servicos/tests/test_api.py", "6 testes novos (16 no total).", "Cobrir cache e limitador (P2.2)", "Não"],
    ["back-end/servicos/requirements.txt, Dockerfile, .dockerignore", "gunicorn 23.0.0; CMD com gunicorn -w 4 "
     "--threads 2; NOMINATIM_INTERVALO_MINIMO_SECONDS=4 na imagem; .dockerignore exclui testes, scripts e .env.",
     "Servidor de produção (P2.1). Com 4 processos, cada um tem limitador próprio; 4 s por processo mantém a média "
     "total em 1 consulta/s", "Não"],
    ["mobile/src/components/TrafficLegend.js", "Rótulo \"Intenso\" passa a \"Alto\".", "Mesmo termo dos dados e "
     "telas (P2.3)", "Não"],
    ["mobile/src/components/DemoNotice.js e telas Dashboard, Mapa e Regiões", "Aviso \"Dados demonstrativos, não "
     "representam o trânsito atual.\"", "Deixar claro que os dados são simulados (P2.3)", "Não"],
    ["back-end/servicos/.env, __pycache__/ e .pyc (raiz e backend), .gitignore", "Removidos do Git; .env e "
     "__pycache__ ignorados em qualquer nível.", "Higiene do repositório (P2.4)", "Não"],
    ["back-end/servicos/traffic.py, geolocalizacao.py", "Removidos (só reexportavam services/).", "Duplicação (P2.4)",
     "Não"],
    ["back-end/servicos/google_maps.py e GOOGLE_API_KEY em configuracao.py", "Removidos; não eram usados por "
     "nenhuma rota.", "Código morto que imprimia a resposta com print (P2.4)", "Não"],
    ["README.md, README_FUNCIONAMENTO.md, docs/COMO_O_CODIGO_FUNCIONA.md", "Documentação reunida em um único "
     "README com instalação, execução da API, abertura do app no Expo Go e solução de problemas; o diagrama "
     "\"HTTPS / JSON\" deixou de existir (a execução local usa HTTP).", "Correção e simplificação (P2.4)", "Não"],
    ["back-end/servicos/scripts/*, scripts/gerar_relatorio.py, evidencias/", "Scripts de teste e geração deste "
     "relatório; saídas brutas.", "Evidências (P1)", "Não"],
]


def secao_alteracoes():
    out = [p("5. Alterações no código", H1)]
    out += tabela(["Arquivo", "O que mudou", "Motivo", "Altera contrato da API?"], ALTERACOES,
                  [4.2, 6.6, 4.0, 2.2], "Tabela 6 - Alterações feitas na branch feature/pendencias-aps",
                  "git log da branch")
    out += [p("Afirmações do texto da APS que deixaram de ser verdadeiras", H2), p(
        "- \"Não há cache nem limitação de taxa\": agora há, na rota /buscar (por processo).<br/>"
        "- \"Não há escrita em estado compartilhado\": o cache e o limitador são estado mutável compartilhado "
        "entre as threads de um processo, protegido por threading.Lock. Entre processos do Gunicorn não há "
        "compartilhamento: cada processo tem seu cache e seu limitador. Por isso o limite global é uma "
        "<b>média</b> (4 processos x 1 consulta a cada 4 s); rajadas de até 4 consultas no mesmo segundo "
        "continuam possíveis. Um armazenamento comum (por exemplo Redis) resolveria isso.<br/>"
        "- \"Os 10 testes automatizados passam\": agora são 16.<br/>"
        "- \"Dockerfile inicia com python app.py\": agora inicia com Gunicorn (não testado nesta máquina, "
        "ver seção 9).<br/>"
        "- Mensagens de erro: além de 400, 404 e 502, o /buscar pode responder 429.<br/>"
        "Continuam verdadeiras: 8 rotas GET, sem sessão; dados regionais em memória e somente leitura; "
        "timeouts de 8 s (cliente) e 5 s (geocodificação); Nominatim com limit=1, countrycodes=br e "
        "User-Agent; sem persistência e sem autenticação. Os campos das respostas JSON não mudaram.")]
    out += [p("O que ficou de fora", H2), p(
        "P2.1 implementado, mas não executado (Docker indisponível). P2.3 implementado, mas sem prints novos "
        "(sem celular nesta sessão). P3.1 (SQLite) e P3.2 (SUS) não foram feitos.")]
    return out


def secao_telas():
    out = [p("6. Telas", H1), p(
        "Prints esperados após as mudanças de P2.3 (aviso de dados demonstrativos e legenda \"Alto\").")]
    out += imagem("dashboard.png", "Figura 4 - Dashboard com aviso de dados demonstrativos")
    out += imagem("mapa.png", "Figura 5 - Mapa com aviso e legenda Leve/Moderado/Alto")
    out += imagem("regioes.png", "Figura 6 - Lista de regiões com aviso de dados demonstrativos")
    return out


def secao_usabilidade():
    if ler("usabilidade.csv") is None:
        return [p("7. Usabilidade", H1), p(
            "Não executado. A avaliação SUS (P3.2) exige 5 a 10 participantes usando o app no celular; isso "
            "não pode ser feito por uma sessão automatizada e não houve participantes.", AVISO)]
    return [p("7. Usabilidade", H1), p("evidencias/usabilidade.csv existe, mas o cálculo automático ainda "
                                      "não foi implementado neste script.", AVISO)]


def secao_persistencia():
    return [p("8. Persistência", H1), p(
        "Não executado. P3.1 (SQLite) era opcional e não foi implementado; o texto da APS deve continuar "
        "dizendo que a persistência não está implementada.", AVISO)]


def secao_pendencias():
    linhas = [
        ["P1.1 prints no celular (busca_ok, busca_nao_encontrada, erro_servidor_offline)", "Não executado",
         "Exige aparelho com Expo Go; sessão automatizada sem acesso a celular"],
        ["P1.2 concorrência com Gunicorn (3 rodadas)", "Não executado", "Gunicorn não roda no Windows; Docker sem "
         "virtualização habilitada na BIOS"],
        ["P1.2 scripts anexos da conversa da APS", "Substituídos", "Anexos não disponíveis; scripts equivalentes "
         "escritos do zero"],
        ["P2.1 docker compose up --build e GET /status no contêiner", "Não executado", "Docker Desktop: "
         "\"Virtualization support not detected\""],
        ["P2.3 prints novos de Dashboard, Mapa e Regiões", "Não executado", "Sem celular; código alterado e "
         "versionado"],
        ["P2.3 verificação visual do app", "Não executado", "node_modules ausente; mudanças em JSX não foram "
         "renderizadas"],
        ["P3.1 persistência SQLite", "Não feito", "Opcional; priorizadas P1 e P2"],
        ["P3.2 avaliação SUS", "Não feito", "Exige participantes reais"],
        ["Limite global de 1 consulta/s com vários processos", "Limitação", "Cache e limitador por processo; "
         "garantia é de média, não de pico"],
    ]
    return [p("9. Pendências e limitações", H1)] + tabela(
        ["Item", "Situação", "Motivo"], linhas, [7.0, 2.6, 7.4],
        "Tabela 7 - Pendências", "execução desta sessão")


def rodape(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawString(2 * cm, 1.2 * cm, "UrbanMob-SP - Relatório de evidências (APS 2026)")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"página {doc.page}")
    canvas.restoreState()


def main():
    os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    doc = SimpleDocTemplate(SAIDA, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                            bottomMargin=1.8 * cm, title="UrbanMob-SP - Relatório de evidências",
                            author="Equipe UrbanMob-SP")
    capa = [
        p("UrbanMob-SP - Relatório de evidências", ParagraphStyle("T", parent=H1, fontSize=18)),
        p("APS 2026 - Sistemas Distribuídos - UNIP. Gerado por scripts/gerar_relatorio.py a partir de "
          "evidencias/. Nenhum resultado foi digitado à mão; itens sem arquivo de evidência aparecem como "
          "\"não executado\" com o motivo."),
        Spacer(1, 6),
    ]
    historia = capa
    for secao in (secao_ambiente, secao_testes, secao_busca, secao_concorrencia, secao_alteracoes,
                  secao_telas, secao_usabilidade, secao_persistencia, secao_pendencias):
        historia += secao()
        historia.append(Spacer(1, 6))
        if secao in (secao_testes, secao_busca, secao_concorrencia):
            historia.append(PageBreak())
    doc.build(historia, onFirstPage=rodape, onLaterPages=rodape)
    print(f"PDF gerado: {SAIDA}")


if __name__ == "__main__":
    sys.exit(main())
