# SPEC: auditoria de lógica comercial

**Entrada:** uma política de descontos escrita em JSON. **Saída:** regras violadas e o menor carrinho que mostra cada uma.

O simulador calcula em centavos inteiros e não tem rede, por projeto. Um teste confirma que o módulo não importa biblioteca de conexão.

| ID | Requisito | Verificação |
|---|---|---|
| L1 | Acha a falha plantada em cada política com erro | `tests/test_logica_comercial.py` |
| L2 | Cada falha vem com contraexemplo que pode ser refeito | idem |
| L3 | Política correta não gera alarme | idem |
| L4 | Resultado repetível com a mesma semente | idem |
| L5 | Vetores saem marcados como próprios para ambiente autorizado | idem |

**Limite:** simulação limpa vale para a regra declarada. A loja pode ter outra implementação.

Tipos de falha: [COUPON_VULNERABILITY_SPEC](COUPON_VULNERABILITY_SPEC.md). Harness: [COUPON_ADVERSARIAL_HARNESS](COUPON_ADVERSARIAL_HARNESS.md).
