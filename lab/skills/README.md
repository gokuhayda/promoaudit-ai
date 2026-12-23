# Skills do laboratório

Estas servem a estudos cegos e à manutenção do projeto. Não vão no plugin; as do plugin ficam em `/skills`.

Comece por `auditar-promocao`: ela conduz as fases e chama as demais quando precisar.

São instruções para agentes. Só `reproduce-draw`, `audit-eligibility`, `audit-precedence` e `benchmark-blind` têm cálculo automatizado por trás; as outras dependem do agente e de revisão humana.

| Skill | Quando | O que faz |
|---|---|---|
| `create-quest` | qualquer | Cria e valida enigmas com promoções inventadas |
| `collect-evidence` | qualquer | Registra documentos com origem, data e hash |
| `extract-regulation` | qualquer | Extrai cláusulas do regulamento com localizador, sem preencher lacunas |
| `compile-rules` | qualquer | Converte cláusulas em regra JSON executável |
| `reproduce-draw` | qualquer | Executa a regra declarada e obtém o número de referência |
| `audit-eligibility` | fase 2 | Separa número de referência, distribuído, elegível, desclassificado e contemplado |
| `audit-precedence` | fase 2 | Compara ordens de aproximação possíveis e diz o que refutaria cada uma |
| `reverse-engineering` | fase 2 | Testa se erros comuns ou leituras alternativas produziriam o número publicado |
| `audit-chronology` | qualquer | Confronta as datas previstas e ocorridas |
| `statistical-audit` | qualquer | Analisa padrões com hipóteses declaradas |
| `adversarial-review` | qualquer | Tenta derrubar a conclusão atual, inclusive a do organizador |
| `legal-source-check` | qualquer | Confere normas citadas em fonte oficial |
| `request-records` | qualquer | Redige pedidos de documentos existentes, sem dados pessoais |
| `pre-release-qa` | qualquer | Confere um material antes de publicar |
| `benchmark-blind` | qualquer | Conduz a fase cega com respostas seladas |
| `public-report` | qualquer | Prepara relatório público com contraditório |
