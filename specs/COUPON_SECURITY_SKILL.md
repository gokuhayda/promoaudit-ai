# SPEC da skill `seguranca-comercial`

O texto que o agente usa está em [`skills/seguranca-comercial/SKILL.md`](../plugin/skills/seguranca-comercial/SKILL.md). Aqui fica o contrato dela.

- **Usar quando:** a pessoa quer achar falha em regra de desconto própria, ou entender uma incoerência pública.
- **Não usar para:** testar loja alheia, gerar código ou aproveitar erro.
- **Primeira pergunta:** de quem é a regra?
- **Entrada:** política de cupons. **Saída:** falha, contraexemplo, efeito em reais, correção e rascunho de aviso.
- **Parar quando:** não há autorização e o próximo passo tocaria um sistema real.
- **Ferramenta:** `commercial_logic_audit`, sem rede.
