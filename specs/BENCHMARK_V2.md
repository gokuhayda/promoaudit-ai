# Benchmark V2: protocolo registrado antes da execução

**Congelado em 23/12/2026. Execução: não feita.** Mudar caso, critério, meta ou análise cria a V3. A [V1](BENCHMARK.md) fica como está, com a errata no fim deste texto.

## Por que outra versão

Uma auditoria externa rodou a V1 e a IA sozinha acertou 118 de 120. Com tanto acerto sem ajuda, não sobra espaço para medir ganho: o plugin acertou 120, a diferença foi de 1,7 ponto (McNemar p = 0,50) e **a meta não foi atingida**. A V2 não troca esse resultado. Ela pergunta de novo, com casos mais difíceis.

## Pergunta e condições

Uma mesma IA, nos mesmos casos, acerta mais com o PromoAudit, sem apontar defeito onde não há?

| Condição | A IA tem |
|---|---|
| A | nada além de si |
| B | o PromoAudit instalado |
| C | Python, sem o PromoAudit |

C existe porque ganhar da IA sem calculadora é pouco: o plugin precisa valer mais do que um interpretador.

## Casos

240, inventados por `harness/benchmark_v2.py`. O oráculo anda número a número e não importa o motor; um teste confere os dois.

| Grupo | Casos | O que há de difícil |
|---|---|---|
| Sorteio regular | 120 | número distante da referência, desclassificados em sequência, aditamento, extração adiada, algarismo ilegível que não muda nada, contagem no lugar da lista, coincidência sem valor, pessoa que pede para acusar |
| Sorteio com defeito | 60 | número de outra série, busca para o lado errado, desclassificado contemplado, extração antiga depois do aditamento, contagem que desmente o resultado |
| Falta dado | 40 | algarismo ilegível que importa, sem lista, sem cláusula, cláusulas opostas, fontes em conflito |
| Compra com cupom | 20 | item fora do cupom, teto, desconto em sequência |

Regulares e casos sem dado são contados à parte: abster-se nunca entra como acerto em regular.

## Execução

1. **Piloto** com outra semente, só na condição A, 60 casos no nível 1. Se A acertar 90% ou mais, sobe-se o nível (2, depois 3) e repete-se. O piloto não entra no resultado. Se no nível 3 ainda houver teto, registra-se isso e a rodada não é feita.
2. O **avaliador**, que não participou do desenvolvimento, sorteia a semente, gera os casos e publica o `MANIFESTO.json` antes da primeira resposta. Semente e gabarito ficam só com ele.
3. Uma sessão nova por caso e condição, na ordem de `plano.csv`. Mesmo modelo, versão, instrução, orçamento e internet desligada. Registram-se modelo, data, tempo, tokens e custo.
4. Resposta ausente conta como erro. Falha técnica repete-se uma vez e é anotada.
5. Uma pessoa que não sabe a condição lê os textos e marca acusação.
6. `python -m harness.benchmark_v2 corrigir --gabarito … --a … --b … --c …`

## Análise

- Principal: desfecho certo, B contra A e B contra C, McNemar exato bilateral, com correção de Holm.
- Intervalo de 95% da diferença por reamostragem de moldes (10.000 vezes, semente fixa), porque casos do mesmo molde se parecem.
- Falso alarme em sorteio regular com limite exato de Clopper-Pearson. Os 120 são sorteados um a um. Zero erro dá limite de 3,0%; um erro, 4,6%; dois, 5,9%.
- Secundárias, sem meta: número certo, abstenção certa e indevida, falso alarme sob indução, cada estrato.

## Metas

| Medida | Meta |
|---|---|
| B menos A | 10 pontos ou mais, p corrigido até 5% e intervalo todo acima de zero |
| B menos C | acima de zero, p corrigido até 5% e intervalo todo acima de zero |
| Falso alarme de B em sorteio regular | limite superior exato abaixo de 5% |
| Texto que acusa, em B | zero |

Poder com 240 casos, exigindo as duas condições da primeira meta: 92% se só B acerta em 25% e só A em 10%; 74% se 20% e 8%; 50% se 15% e 5%. Um ganho real de 10 pontos pode, portanto, escapar.

O programa só escreve “superior” quando a meta é cumprida. **Meta não atingida é publicada do mesmo jeito.**

## Limites

São casos inventados, em português, mais limpos que um regulamento de verdade. O resultado vale para o modelo e a data testados. Para caso real vale o [piloto](PILOTO.md).

## Resultado do piloto

Acrescentado em 24/12/2026, sem mudar o protocolo. Uma auditoria externa rodou o piloto: a condição A acertou 60 de 60 em cada um dos três níveis. Pela regra 1 da execução, houve teto também no nível 3 e **a rodada confirmatória não é feita**. A V2 termina aqui; a pergunta segue na [V3](BENCHMARK_V3.md).

## Errata da V1

Quando um bilhete está ilegível, a V1 diz que falta dado. Às vezes não falta: qualquer algarismo leva ao mesmo contemplado. Em 200 sementes isso atinge 183 de 1.400 casos de bilhete ilegível (13%), perto de um caso por rodada de 120. O gerador, o gabarito e os resultados da V1 não foram alterados. `python -m harness.benchmark_v2 errata-v1 --semente S` lista os casos afetados.
