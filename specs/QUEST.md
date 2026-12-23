# SPEC: PromoAudit Quest

**Objetivo:** atrair pela curiosidade e treinar o raciocínio que a fase cega exige, sem influenciar a resposta de casos reais.

| ID | Requisito | Verificação |
|---|---|---|
| Q1 | Etapas com gabarito usam só promoções inventadas | inspeção |
| Q2 | Cada resposta abre a etapa seguinte; as erradas previstas não abrem | `harness/quest.py jogar` |
| Q3 | Respostas não aparecem no repositório | `harness/quest.py jogar` |
| Q4 | Trilha bem formada | `harness/quest.py validar`, no CI |
| Q5 | A trilha contém finais diferentes: calculado sem disputa, substituição regular, indeterminado e erro de quem audita | inspeção |
| Q6 | Texto sobre caso real não antecipa resultado, extração nem diferença | revisão humana |
| Q7 | Ovos declarados em `quest/LEIA.md`, sem rede, sem escrita e sem instrução para IA | inspeção |
| Q8 | Conquista não premia achar irregularidade | inspeção |

**Limite conhecido:** respostas curtas podem ser descobertas por tentativa. A cifra evita spoiler, não protege segredo.

**Depois da abertura de um caso:** ele pode virar etapa com gabarito, desde que o relatório tenha passado pelo contraditório.
