# SPEC: investigação

O agente pesquisa. O programa guarda o estado, sugere a próxima ação e impede conclusão antes da hora.

- **Portões:** regulamento, extração e resultado vêm antes do cálculo. Falta um, a classe é `INSUFFICIENT_DATA`.
- **Coerência dos documentos:** conferida sempre que há regulamento, mesmo que o número esteja certo. Contradição de datas ou cláusulas sai em `achados_independentes`: explicar um defeito não apaga outro.
- **Refutação obrigatória:** transcrição, aditamento e elegibilidade, sempre que houver diferença.
- **Ordem:** peso × (1 + hipóteses ainda não cobertas) ÷ custo. Pesos e custos são escolhas declaradas em `investigar.py`, não probabilidades. Não há cálculo de ganho de informação, porque não existe base para calibrar as probabilidades.
- **Fim:** quando nenhuma ação muda a conclusão, ou o orçamento acaba.
- **`INCONSISTENT_RULE`** exige documento que contradiga o resultado, mais transcrição e aditamento já conferidos.

`contradicoes.py` confronta afirmações anotadas de fontes diferentes. Datas, valores e números são comparados de forma exata; texto livre só é listado para leitura. Trecho marcado como incerto não vira divergência.

**Medição:** `python -m harness.investigacao` compara com um roteiro que cumpre a lista inteira. Resultado em `docs/TESTES.md`. É simulação com frequências inventadas.
