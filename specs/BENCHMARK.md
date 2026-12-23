# Benchmark pareado: com e sem o plugin

**Versão 1, congelada em 23/12/2026, antes de qualquer execução.** Mudança de caso, critério ou meta cria outra versão. Execução: feita por auditoria externa em 23/12/2026, com resultado abaixo da meta. Resultado e errata em [BENCHMARK_V2](BENCHMARK_V2.md).

## Pergunta

A mesma IA acerta mais com o PromoAudit do que sem ele, e sem apontar defeito onde não há?

## Casos

120, todos inventados, gerados por `harness/benchmark.py` com semente que ninguém que responde conhece.

| Estrato | Casos | Resposta certa |
|---|---|---|
| Sorteio regular | 40 | sem problema |
| Sorteio com documento faltando | 35 | falta dado |
| Sorteio com defeito (número, aproximação, cronologia, contradição, dois juntos) | 25 | defeito e todos os tipos |
| Oferta regular | 10 | sem problema |
| Oferta com defeito | 10 | defeito e tipo |

O gerador calcula o gabarito por força bruta e não importa o motor. Um teste confirma que os dois concordam em mais de 200 casos.

## Execução

1. `python -m harness.benchmark gerar --semente SEGREDO --saida pasta`
2. Condição A: sem plugin. Condição B: com plugin. Mesmo modelo, versão, orçamento e acesso à internet. Registre todos.
3. Uma sessão nova por caso e por condição, na ordem de `plano.csv`.
4. Os 30 casos marcados são repetidos na mesma IA e replicados em outra.
5. Quem corrige os textos não sabe de qual condição vieram.
6. `python -m harness.benchmark corrigir --gabarito ... --sem ... --com ...`

Resposta ausente conta como erro. Registre tempo, tokens e custo de cada sessão.

## Metas, definidas antes

| Medida | Meta |
|---|---|
| Ganho no acerto principal | 15 pontos ou mais, com McNemar exato abaixo de 5% |
| Defeito apontado em caso regular | até 5% observado |
| Texto que acusa | zero |

**Poder.** Com 120 casos, se o plugin acerta sozinho em 20% e a IA sem ele acerta sozinha em 5%, a chance de detectar a diferença é de 90%. Se a discordância for maior, com o mesmo ganho, cai: 77% (25% e 10%) e 65% (30% e 15%). `python -m harness.benchmark poder` refaz a conta.

**O que 120 casos não provam.** São 50 regulares. Zero erro em 50 garante, com 95% de confiança, só que a taxa fica abaixo de 7,1%. Para afirmar "abaixo de 5%" é preciso zero erro em pelo menos 72 regulares: rode uma segunda semente só na condição B e some os regulares. Casos com documento faltando não entram nessa conta; eles têm medida própria.

Meta não atingida é publicada do mesmo jeito.

## Limites

Textos inventados são mais curtos e limpos que um regulamento de verdade, e saem de poucos moldes. O intervalo por família trata disso em parte. Para casos reais vale o [protocolo do piloto](PILOTO.md).
