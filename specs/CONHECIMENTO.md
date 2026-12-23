# SPEC: do caso real à capacidade reutilizável

Investigar ensina. Este é o caminho para o que se aprende virar ferramenta sem que um caso vire regra.

**Caso real → evidências → conhecimento → generalização → implementação → testes independentes → validação → capacidade.**

1. O caso fica fora do repositório, com seus documentos. Nada dele entra em texto, teste, número de exemplo, imagem ou histórico.
2. O que se aprendeu é escrito sem o caso, em uma frase que valha para outra promoção.
3. A frase recebe um tipo em `lab/conhecimento.json`: confirmado, método validado, heurística, regra temporal ou hipótese. O que só vale para o caso é `especifico_de_caso` e não entra.
4. O código vem com um exemplo inventado em que acerta e outro em que deve calar.
5. O caso que inspirou serve de desenvolvimento ou regressão, e só no material privado. A prova de que generaliza vem de casos que o autor não usou.
6. O mantenedor aprova.

O teste `tests/test_conhecimento.py` reprova item sem código e sem teste que exista, tipo desconhecido, heurística ou regra temporal sem limite declarado e hipótese que já esteja no plugin.

Não há aprendizado automático: nenhuma investigação altera regra, critério de aceitação ou gabarito.
