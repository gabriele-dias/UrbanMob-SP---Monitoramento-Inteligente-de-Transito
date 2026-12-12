# UrbanMob SP

Aplicativo móvel de consulta de trânsito em São Paulo (APS 2026 – Sistemas Distribuídos, UNIP).
O projeto tem duas partes, que rodam no computador e se comunicam pela rede local:

- **API** em Python/Flask (`back-end/servicos/`), porta `5000`.
- **App** em React Native/Expo (`mobile/`), aberto no celular pelo **Expo Go**.

Os indicadores de trânsito são **dados demonstrativos**. A busca de endereços consulta o serviço público Nominatim (OpenStreetMap).

---

## 1. O que instalar

**No computador**

| Programa | Versão | Download |
|---|---|---|
| Python | 3.13 ou superior | https://www.python.org/downloads/ (no instalador, marque **Add python.exe to PATH**) |
| Node.js | LTS atual (inclui o npm) | https://nodejs.org/ |
| Git (opcional, para clonar) | qualquer | https://git-scm.com/ |

**No celular: o app Expo Go**

| Sistema | Link |
|---|---|
| Android | https://play.google.com/store/apps/details?id=host.exp.exponent |
| iPhone | https://apps.apple.com/app/expo-go/id982107779 |

O celular e o computador precisam estar **na mesma rede Wi-Fi**. Algumas redes (de visitantes, de universidades) bloqueiam a comunicação entre aparelhos. Nesse caso, use o roteador do celular ou uma rede doméstica.

## 2. Baixar o código

```powershell
git clone https://github.com/gabriele-dias/UrbanMob-SP---Monitoramento-Inteligente-de-Transito.git
cd UrbanMob-SP---Monitoramento-Inteligente-de-Transito
```

Também é possível baixar pelo botão **Code → Download ZIP** no GitHub e extrair a pasta.

Os comandos abaixo são para o **PowerShell do Windows**, executados a partir da pasta raiz do projeto. No macOS/Linux, veja a observação no fim de cada passo.

## 3. Ligar o servidor (API)

Na primeira vez, crie o ambiente Python e instale as dependências:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r back-end\servicos\requirements.txt
```

Para ligar o servidor (deixe este terminal aberto):

```powershell
cd back-end\servicos
..\..\.venv\Scripts\python.exe app.py
```

Confira no navegador do computador: `http://localhost:5000/status` deve mostrar `{"status":"online"}`.

> macOS/Linux: `python3 -m venv .venv`, `.venv/bin/pip install -r back-end/servicos/requirements.txt` e, dentro de `back-end/servicos`, `../../.venv/bin/python app.py`.

## 4. Descobrir o IP do computador

```powershell
ipconfig
```

Anote o **Endereço IPv4** do adaptador Wi-Fi, por exemplo `192.168.0.15`. O celular vai usar esse endereço para falar com a API. `localhost` não funciona no celular, porque nele aponta para o próprio celular.

Teste no **navegador do celular**: `http://192.168.0.15:5000/status` (com o seu IP) deve mostrar `{"status":"online"}`. Se não abrir, veja a seção 7.

## 5. Abrir o app no celular

Em **outro** terminal, na pasta raiz do projeto:

```powershell
cd mobile
npm ci
$env:EXPO_PUBLIC_API_URL = "http://192.168.0.15:5000"
npx expo start --lan
```

Troque `192.168.0.15` pelo IP da seção 4. O `npm ci` só é necessário na primeira vez.

O terminal vai mostrar um **QR code**:

- **Android:** abra o Expo Go e toque em **Scan QR code**.
- **iPhone:** aponte a câmera para o QR code e toque no aviso do Expo Go.

O app abre com três abas: **Dashboard**, **Mapa** e **Regiões**.

> macOS/Linux: use `export EXPO_PUBLIC_API_URL=http://192.168.0.15:5000` em vez da linha `$env:...`.

Se a rede bloquear a conexão direta entre celular e computador, rode `npx expo start --tunnel`. Isso resolve o carregamento do app, mas a API continua precisando ser alcançável pelo IP da seção 4.

## 6. Desligar

Pressione `Ctrl+C` nos dois terminais. Para usar de novo, repita só os comandos de "ligar" das seções 3 e 5 (sem `py -m venv`, `pip install` e `npm ci`).

## 7. Se algo não funcionar

| Sintoma | O que fazer |
|---|---|
| O app abre, mas mostra erro de conexão | Confira se a API está ligada e se `EXPO_PUBLIC_API_URL` tem o IP correto (não `localhost`). Depois de mudar, pare o Expo e rode `npx expo start --lan` de novo. |
| `http://<IP>:5000/status` não abre no celular | Na primeira execução, o Windows pergunta se Python e Node.js podem usar a rede: permita em **Redes privadas**. Confira se o Wi-Fi do PC está como rede **privada**. |
| O QR code não conecta | Confira a mesma rede Wi-Fi ou use `npx expo start --tunnel`. |
| Expo Go diz que o SDK é incompatível | Atualize o Expo Go pela loja e leia o QR code de novo. O projeto usa Expo SDK 58. |
| `node`, `npm` ou `py` não são reconhecidos | Feche e reabra o terminal depois de instalar. No Python, reinstale marcando **Add python.exe to PATH**. |
| Porta 8081 ou 5000 já em uso | Feche o Expo ou a API que ficou aberta em outro terminal. |
| A busca de endereço responde "Muitas pesquisas em sequência" | A API limita as consultas ao Nominatim (1 por segundo). Espere um instante e busque de novo. |

Para usar o **emulador Android** em vez de um celular, defina `EXPO_PUBLIC_API_URL=http://10.0.2.2:5000` e pressione `a` no terminal do Expo.

## 8. Testes automatizados (opcional)

```powershell
cd back-end\servicos
..\..\.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
```

São 16 testes. Eles não precisam de internet, porque o Nominatim é simulado.

## 9. Docker (opcional, só a API)

Com o Docker Desktop instalado e funcionando:

```powershell
docker compose up --build
```

A API sobe na porta `5000` com Gunicorn. O app continua sendo aberto pelo Expo, como na seção 5.

## API

Base: `http://<IP-do-computador>:5000`. Todas as rotas são `GET` e respondem JSON. Os erros vêm como `{"erro": "mensagem"}`.

| Rota | Respostas | Descrição |
|---|---|---|
| `/` | 200 | Nome e versão da API |
| `/status` | 200 | Saúde da aplicação |
| `/traffic` | 200 | Indicadores gerais da cidade |
| `/traffic/<regiao>` | 200, 404 | Indicadores de uma região |
| `/regioes` | 200 | Regiões, coordenadas e intensidade |
| `/regioes/<nome>` | 200, 404 | Detalhes de uma região |
| `/buscar?endereco=<texto>` | 200, 400, 404, 429, 502 | Coordenadas de um endereço (Nominatim, com cache de 10 min) |
| `/mapa` | 200 | Configuração do mapa e legenda |
