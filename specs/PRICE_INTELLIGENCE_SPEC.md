# SPEC: preços e falsas promoções

**Objetivo:** dizer se o desconto anunciado existe para quem já acompanhava o preço, ou dizer que não há dados.

| ID | Requisito | Verificação |
|---|---|---|
| P1 | Toda observação tem data, valor e fonte | `tests/test_precos.py` |
| P2 | Vendedor, região, frete e pagamento diferentes não se misturam | idem |
| P3 | Poucas observações dão `dados_insuficientes` | idem |
| P4 | O preço de comparação é anterior ao evento | idem |
| P5 | A saída traz explicações possíveis e não acusa | idem |
| P6 | A conta do site é igual à do programa | `tests/test_portal.py` |

**Tipos de alegação:** `fake-promocao` diz o que reunir para cada uma, de preço "de" a estoque e contador.

**Histórico.** Na pesquisa feita em dezembro de 2026 não foi encontrada fonte brasileira aberta e gratuita para uso por programas. Por isso o agente lê páginas públicas, uma a uma, e a pessoa registra. O projeto não mantém coletor.
