# SPEC: contradições dentro do regulamento

Código em `documentos.py`, função `contradicoes`. Comando: `contradicoes regulamento.pdf`.

| Procura | Como |
|---|---|
| Extrações com datas diferentes | data logo depois de "Loteria Federal" ou "extração" |
| Data que não existe, período invertido, etapas fora de ordem | datas ligadas a participação, extração, apuração e divulgação |
| Apuração antes do sorteio do mesmo dia | hora da apuração anterior às 19h |
| Mais de uma busca para a mesma situação | sentido da busca em cada frase; "nos termos do item X" herda a regra do item X |
| Remissão a item que não existe | itens citados e itens presentes |
| Endereço ou prazo de entrega com valores diferentes | mesma rua, outro número; prazos contados de marcos diferentes |

Cada achado guarda as duas leituras, a pergunta a fazer e uma explicação possível. Nenhuma leitura é escolhida.

**Dependências entre itens.** Só a remissão é seguida. Um grafo completo foi avaliado e deixado de fora: nos textos de teste, não achou nada além do que a remissão já mostra.

**Limites.** São padrões de texto. Não achar não prova coerência. Quadro com campos soltos, tabela e texto escaneado escapam.
