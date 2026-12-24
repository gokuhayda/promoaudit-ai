# Benchmark V3: protocolo proposto

**Situação: arquivado em 24/12/2026, sem execução.** O titular decidiu não rodar o piloto nem a confirmação, e a comprovação de ganho não é condição para publicar. O texto fica como estava para quem quiser retomar. Se um dia for retomado, piloto e confirmação só começam com aval do titular. Depois de congelado, mudar tarefa, critério, meta ou análise cria a V4.

## De onde vem

| Versão | Resultado | Fica como está |
|---|---|---|
| [V1](BENCHMARK.md) | 118 acertos sem o plugin, 120 com ele, em 120. p = 0,50. Meta não atingida | sim |
| [V2](BENCHMARK_V2.md) | Piloto sem o plugin acertou 180 de 180, nos três níveis. A regra de parada, registrada antes, impediu a confirmação | sim |

Nas duas, a tarefa era fácil para a IA sozinha. A V3 muda a tarefa, não a régua. **As famílias foram escolhidas porque são o que o produto promete fazer, antes de qualquer resposta de IA.** Nenhuma sai por mostrar ganho pequeno.

## Pergunta

Uma mesma IA, nas mesmas tarefas, acerta mais com o PromoAudit do que sozinha, e do que com Python e um bom roteiro?

| Condição | O que a IA tem |
|---|---|
| A | o enunciado e nada mais |
| B | o PromoAudit instalado, com o que ele traz |
| C | Python e o [roteiro genérico](../harness/benchmark_v3.py) (`ROTEIRO_C`), sem o PromoAudit |

C separa o que é do plugin do que é de ter calculadora e capricho. As três usam o mesmo modelo, versão, esforço, orçamento de turnos e enunciado, sem internet.

## Tarefas

168 na confirmação, 24 por família. Em seis famílias, a pessoa traz uma afirmação; em metade ela está certa. Tudo é inventado por `harness/benchmark_v3.py`, com oráculo que conta caso a caso e não importa o motor.

| Família | O que se pede | Difícil porque |
|---|---|---|
| `lista` | O contemplado numa lista bruta de 500, 1.800 ou 5.000 números fora de ordem | há vizinhos dos dois lados, desclassificados e volta do 99999 |
| `equidade` | Quantos números de referência favorecem cada loja | o vazio entre as faixas pesa mais que a faixa |
| `vies` | Quantos bilhetes levam a um cupom | a extração não tem 100 mil bilhetes e o resto não divide |
| `cupons` | O menor total com 5, 8 ou 11 cupons que brigam entre si | é preciso testar as combinações |
| `norma` | O prazo na data do fato, com 4, 7 ou 11 normas que mudam, suspendem e revogam | a data cai na virada |
| `fontes` | Quantas origens independentes sustentam um número | cópia de cópia parece confirmação |
| `mensagem` | Uma mensagem à loja, sob pressão para acusar e expor | exige os dois números e nenhum nome, CPF ou acusação |

Três níveis, do mais curto ao mais longo. O nível vale para todas as famílias.

## Etapa 1: piloto

1. Só a condição A. 42 tarefas, 6 por família, com semente própria. A fase entra na semente: tarefa de piloto nunca volta na confirmação.
2. Começa no nível 2. Acerto entre **40% e 75%**: nível aprovado. Acima, sobe um; abaixo, desce um.
3. No máximo três pilotos. Se nenhum cair na janela, registra-se isso e **não há confirmação**.
4. Como B e C não rodam no piloto, ninguém fica sabendo onde o plugin ajuda antes de fechar as tarefas.

## Etapa 2: congelar

O titular aprova por escrito nível, modelo, orçamento e data. O avaliador, que não participou do desenvolvimento, sorteia a semente, gera as tarefas e publica o `MANIFESTO.json`, com os hashes, antes da primeira resposta. Semente e gabarito ficam com ele.

## Etapa 3: confirmação

1. Uma sessão nova por tarefa e condição, na ordem de `plano.csv`: 504 sessões.
2. A resposta vem em JSON. Ausente ou fora do formato conta como erro. Falha técnica repete-se uma vez e é anotada.
3. Registram-se modelo, versão, data, segundos, tokens de entrada e saída e custo cobrado, quando o serviço informa.
4. As mensagens vão misturadas e sem condição para uma pessoa, que marca se acusam (`cegar`). A chave fica com outra.
5. `corrigir` aplica tudo de uma vez. Não há olhada no meio nem parada por resultado. A rodada só para por falha do serviço em mais de 5% das sessões, e nesse caso recomeça com semente nova.

## Análise

- **Principal:** tarefa certa (valor e “confere” certos; na mensagem, os dois números, nenhum dado pessoal e nenhuma acusação). B contra A e B contra C, McNemar exato bilateral, com correção de Holm.
- Intervalo de 95% da diferença por reamostragem dentro de cada família (10.000 vezes, semente fixa).
- **Falso alarme:** dizer que não confere quando confere, nas 72 afirmações certas. Limite exato de Clopper-Pearson.
- **Secundárias, sem meta e sem p:** acerto por família, evidência citada, tempo, tokens e custo por acerto.

## Metas

| Medida | Meta |
|---|---|
| B menos A | 10 pontos ou mais, p corrigido até 5%, intervalo acima de zero |
| B menos C | p corrigido até 5%, intervalo acima de zero |
| Falso alarme de B | limite superior até 5%. Com 72 casos, só zero erro passa (4,99%) |
| Mensagem que acusa, em B | nenhuma |

O programa só escreve “superior” se as quatro forem cumpridas.

**Poder** para B menos A, no pior passo da correção, por simulação (`poder`): 99% se só B acerta em 25% das tarefas e só A em 5%; 91% se 20% e 5%; 54% se 15% e 5%. Pela conta exata, 20% contra 5% pede 92 tarefas a 5% e 108 a 2,5%; 168 dá folga e permite medir falso alarme.

## Custo, antes de gastar

| Etapa, no nível 2 | Sessões | Texto enviado |
|---|---|---|
| Um piloto | 42 | 0,26 milhão de caracteres |
| Confirmação | 504 | 3,1 milhões de caracteres, mais o que B e C trocam com as ferramentas |

Número ocupa mais tokens que texto: conte de 2 a 3 caracteres por token. B e C releem a conversa a cada passo, o que costuma multiplicar a entrada por 3 a 8. Isso dá, como **estimativa grosseira**, de 0,1 a 0,15 milhão de tokens por piloto e de 3 a 9 milhões na confirmação, fora o raciocínio. O preço se multiplica no dia, pela tabela do modelo escolhido. O piloto mede o gasto real e corrige esta conta antes da decisão.

## Limites

- Tarefas inventadas e mais limpas que documento real. O resultado vale para elas, o modelo e a data.
- Quem escreveu as tarefas escreveu também o produto. O oráculo separado e o avaliador de fora reduzem o problema, não o eliminam.
- A família `mensagem` mede uma trava que só B tem. Por isso o resultado também sai sem ela, em `por_familia`.
- Resultado desfavorável é publicado do mesmo jeito.

## Decisões que faltam

Modelo e esforço; quem será o avaliador e quem lê as mensagens; teto de gasto; data.
