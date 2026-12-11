# Experimentos não integrados

## google_maps.py

Primeira tentativa de obter tempo de viagem com trânsito pela Google Directions API.
O arquivo **não é usado por nenhuma rota** da API, não faz parte da imagem Docker e
não é coberto pelos testes. Ele imprime a resposta bruta com `print` e exige a
variável `GOOGLE_API_KEY`, que nunca deve ser versionada.

Fica guardado aqui só como registro da alternativa avaliada. Os indicadores de
trânsito da API continuam sendo dados demonstrativos (`back-end/servicos/services/`).

Para executar isoladamente, a partir de `back-end/servicos/` (para encontrar `configuracao.py`):

```
set GOOGLE_API_KEY=...   # Windows
python -c "import sys; sys.path.insert(0, '../../experimentos'); import google_maps; print(google_maps.obter_dados_trafego())"
```
