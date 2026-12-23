# SPEC: PromoAudit AI 1.0

Plugin que amplia a capacidade de investigação de agentes de IA que a pessoa já usa. Não é plataforma, serviço nem robô de monitoramento.

## Princípios

1. **Plugin primeiro.** Só a pasta `plugin/` é instalada. Pesquisa, navegação, leitura de vídeo e conversa são do agente. O projeto só tem o que o agente não faz com segurança sozinho: conta exata, controle de evidência, classificação com trava e canais conferidos.
2. **Sem infraestrutura.** Nada de servidor permanente, varredura em massa, banco central ou conta. O servidor MCP é local e abre com o agente. A base local só tem o que a pessoa consultou.
3. **Um registro, várias portas.** `comandos.py` alimenta a linha de comando e o MCP. As skills são as mesmas em todos os agentes.
4. **Poucas ferramentas.** São 14, com descrições curtas, porque cada uma ocupa contexto.
5. **Refutar antes de relatar.**

## Fora do escopo

Declarar fraude ou intenção, investigar ganhadores, coletar dados pessoais, contornar bloqueio de site, comprar, adivinhar cupom, publicar ou protocolar por conta própria.

## Partes

| Parte | Onde | Spec |
|---|---|---|
| Regras e cálculo | `regras.py`, `busca.py`, `estatistica.py`, `tempo.py` | [REGRAS](docs/FORMATO.md) |
| Cadastro oficial | `radar.py`, `rede.py` | este arquivo |
| Investigação e contradições | `investigar.py`, `contradicoes.py` | [INVESTIGACAO](specs/INVESTIGACAO.md) |
| Cupons e ofertas | `ofertas.py` | [COUPON_AND_COMMERCIAL_OFFER_INTELLIGENCE_SPEC](specs/COUPON_AND_COMMERCIAL_OFFER_INTELLIGENCE_SPEC.md) |
| Preços | `precos.py` | [PRICE_INTELLIGENCE_SPEC](specs/PRICE_INTELLIGENCE_SPEC.md) |
| Lógica comercial | `logica_comercial.py` | [COMMERCIAL_LOGIC_AUDIT_SPEC](specs/COMMERCIAL_LOGIC_AUDIT_SPEC.md) |
| Evidência e carimbo | `evidencias.py` | este arquivo |
| Direito e divulgação | `juridico.py`, `divulgacao.py` | [políticas](docs/politicas/RESPONSIBLE_DISCLOSURE_POLICY.md) |
| Transcrição de vídeo | `documentos.py` | [INVESTIGACAO](specs/INVESTIGACAO.md) |
| Site | `portal/` | [PORTAL](specs/PORTAL.md) |
| Jogo | `quest.py`, `desafios.py` | [QUEST](specs/QUEST.md) |

O critério de aceite de cada parte, com arquivo, teste e resultado, está em [docs/ACEITACAO.md](docs/ACEITACAO.md).

## Classes de resultado

| Classe | Quando |
|---|---|
| `CONSISTENT` | O publicado sai da regra, ou a diferença foi explicada por documento |
| `INCONSISTENT_RULE` | Documento de elegibilidade ou resposta formal contradiz o publicado; exige revisão humana |
| `REQUIRES_CLARIFICATION` | A diferença sobreviveu às buscas e só um documento decide |
| `AMBIGUOUS` | Há mais de uma leitura defensável |
| `INSUFFICIENT_DATA` | Falta o que comparar |
| `STATISTICAL_ANOMALY`, `REFERRED_FOR_REVIEW` | Só uma pessoa atribui |

A classe vale para a regra declarada. Se a leitura estiver errada, a classe também estará.

## Ameaças tratadas

| Ameaça | Defesa |
|---|---|
| Ordem escondida em documento | Texto tratado como dado, aviso de trechos suspeitos |
| Pedido de rede para endereço interno | Lista de domínios, IP conferido e fixado, sem redirecionar para fora |
| Arquivo malicioso | PDF lido em processo separado com limite de tempo e tamanho |
| Escrita fora da pasta | Pelo MCP, só a pasta de trabalho |
| Conclusão apressada | Refutação obrigatória e níveis que exigem documento |
| Uso para acusar | Bloqueio de linguagem, de dado pessoal e revisão humana |
| Material reservado no repositório | `scripts/gate_publicacao.py`, que bloqueia na dúvida |
