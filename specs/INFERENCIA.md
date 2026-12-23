# SPEC: raciocínio inverso, cenários e equidade

Código em `plugin/skills/promoaudit/scripts/promoaudit/mecanismo.py`. Comandos: `condicoes-necessarias`, `cenarios`, `documentos-necessarios`, `equidade`, `sensibilidade`. No agente: `reproduce_draw` com `analise`.

## Condições necessárias

Entrada: regra, bilhetes e número divulgado. Para a busca declarada, ou outra que a pessoa queira estudar, o motor calcula os intervalos examinados antes do divulgado.

- **Necessário:** nenhum número desses intervalos era elegível, e o divulgado era.
- **Suficiente:** as duas coisas juntas. Com elas, a busca para no divulgado. O teste confirma o "se e só se" em distribuições sorteadas.
- **Não responde:** por que a faixa estava vazia. Número não distribuído, inelegível desde o início e desclassificado depois dão a mesma conta.
- **Cobre:** crescente, decrescente, alternada com qualquer lado primeiro, duas etapas, com e sem volta, no número inteiro ou em uma parte, e regra própria para desclassificado. Em desclassificações sucessivas, cada eliminado é mais um número examinado sem êxito, na mesma busca.
- **Desempate:** em busca alternada, dois números à mesma distância se decidem pelo lado declarado em `primeiro`.

## Cenários

Uma linha por hipótese, para cada extração citada: regra declarada, leituras que mudam uma peça da regra, extração errada, outro divisor, entrega concentrada e intervenção deliberada. Cada linha traz condição, contraevidência, estado e documentos. Os estados são `compatível`, `compatível só se a condição for confirmada`, `incompatível`, `a esclarecer` e `não avaliável`.

Nenhuma hipótese recebe probabilidade de ser a verdadeira. Intervenção deliberada nunca é avaliada por cálculo.

## Equidade

Para uma distribuição informada, o motor soma quantas referências levam a cada número. Só a borda de cada bloco herda vazio, então a conta é exata em qualquer tamanho de universo.

| Medida | O que diz | Cuidado |
|---|---|---|
| Maior e menor chance, razão | Extremos | A razão cresce com o tamanho do universo |
| Variação total | Quanto da chance está fora do lugar | 0 a quase 1 |
| Gini e curva de Lorenz | Concentração | Com n participantes, o máximo é (n − 1)/n |
| Entropia e entropia normalizada | Incerteza sobre quem ganha | Pouco sensível a pequenas diferenças |
| Participantes efetivos | Quantos, com chances iguais, dariam a mesma incerteza | Há duas versões: pela entropia e por Simpson |
| Parte do 1% mais favorecido | Concentração no topo | Com menos de 100 participantes, é o primeiro |

Hipóteses sempre ditas: referência uniforme, distribuição informada e todos elegíveis. Se a formação do número é desigual, `formacao` mostra quanto.

Chance desigual não é, por si, irregularidade. Nenhuma medida é probabilidade de fraude.

## Validação

`python scripts/validar_matematica.py` compara com enumeração casa por casa, frações exatas e contagem de todas as referências. `--simulacoes` confere por sorteio, com outro algoritmo.
