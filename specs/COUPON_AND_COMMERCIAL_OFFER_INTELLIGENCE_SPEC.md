# SPEC: cupons e ofertas

**Objetivo:** ajudar a pessoa a achar oferta pública, entender a condição e saber o preço final.

O agente procura na web. O programa registra a fonte, confere a regra e faz a conta em centavos.

| ID | Requisito | Verificação |
|---|---|---|
| O1 | Cupom registrado tem fonte pública e data | `tests/test_ofertas.py` |
| O2 | Validade, mínimo, teto e acúmulo são conferidos separadamente | idem |
| O3 | Acúmulo não declarado aparece como incerto, não como permitido | idem |
| O4 | A melhor combinação é a ótima entre as permitidas | idem, contra força bruta |
| O5 | O programa não acessa loja, não gera código e não compra | não há rede em `ofertas.py`; `tests/test_ofertas.py` |
| O6 | Conferir a regra não é confirmar que a loja aceita | texto da saída |

**Fora:** adivinhar código, teste em massa, cupom privado, compra, conta de outra pessoa.

**Falha encontrada:** segue a política de testes autorizados.
