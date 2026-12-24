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
| Q8 | Conquista não premia achar irregularidade | `tests/test_rc5_quest.py` |
| Q9 | Cinco níveis, 12 medalhas, 15 figurinhas, 5 troféus, 5 conquistas ocultas, 12 ovos em superfícies diferentes, academia em cinco níveis | `tests/test_rc5_quest.py` |
| Q10 | Percurso guardado reabre; alterado por fora não conta e o original é preservado | `tests/test_rc5_quest.py`, `scripts/testar_portal.py` |
| Q11 | Certificado assinado (Open Badges 3.0, Ed25519) confere no terminal e no portal, e qualquer campo mudado derruba | os mesmos |
| Q12 | Cópia exportada entra em outro lugar; etapa que não existe não entra, mesmo assinada | `tests/test_rc5_quest.py` |
| Q13 | Mural voluntário: só apelido e contagem, por pedido de mudança | `scripts/validar_mural.py` |
| Q14 | Desenhos gerados por código, sem script nem endereço externo, iguais aos que o programa gera | `scripts/gerar_marca.py conferir` |

**O certificado é emitido pela própria pessoa.** Não é avaliação de terceiro, e o texto dele diz isso. A forma segue o Open Badges 3.0, mas nenhum validador externo foi usado.

**Limite conhecido:** respostas curtas podem ser descobertas por tentativa. A cifra evita spoiler, não protege segredo.

**Depois da abertura de um caso:** ele pode virar etapa com gabarito, desde que o relatório tenha passado pelo contraditório.
