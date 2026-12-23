# Protocolo do piloto

**Versão 1, congelada em 22/12/2026, antes de qualquer coleta.** Mudança cria outra versão e recomeça a contagem.

**Pergunta:** com que frequência o conjunto agente mais PromoAudit classifica certo, e quantas vezes aponta problema onde não há?

**Amostra: 120 casos**

| Estrato | Casos | Origem |
|---|---|---|
| Reais que se espera regulares | 60 | Sorteio entre promoções encerradas do cadastro federal, por ano e modalidade |
| Reais com documento incompleto | 30 | Do mesmo sorteio, quando faltar ata, regulamento ou resultado |
| Inventados | 20 | `promoaudit benchmark`, semente sorteada depois do congelamento |
| Públicos já discutidos | 10 | Só com decisão ou resposta oficial |

Quem sorteia não escolhe por suspeita. Caso sem documento continua na amostra como dado ausente.

**Gabarito dos reais:** duas pessoas, em separado, sem ver a saída da ferramenta; uma terceira desempata.

**Medida principal:** falso alarme, isto é, caso regular classificado como `INCONSISTENT_RULE`. **Secundárias:** acerto da classe, acerto do número, casos sem conclusão, tempo e custo. Todas com intervalo de Wilson de 95%.

**Regra de decisão:** o limite superior do intervalo de falso alarme precisa ficar abaixo de 5%. Com 60 casos, isso não se alcança nem com zero erros (o limite seria 6%); por isso o piloto só autoriza dizer "não foram vistos falsos alarmes em N", nunca "a taxa é menor que 5%".

**Privacidade:** nenhum nome de empresa nos resultados publicados. Saem totais por estrato.

## Situação

Parte inventada: uma rodada com um agente Claude em 23/12/2026, com semente sorteada depois do congelamento. Resultado em `docs/TESTES.md`. Partes reais: não executadas.
