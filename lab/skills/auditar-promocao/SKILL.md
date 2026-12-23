---
name: auditar-promocao
description: Reproduz a apuração de uma promoção comercial a partir do regulamento e das extrações da Loteria Federal. Use para resolver a fase cega de um caso, comparar com o resultado divulgado na fase 2 ou preparar um caso novo. Não use para acusar empresas nem para investigar ganhadores.
---

# Auditar promoção

Você interpreta; o código calcula. Não faça contas de cabeça.

Apoio, se precisar: `extract-regulation`, `compile-rules` e `reproduce-draw` na fase 1; `audit-eligibility`, `audit-precedence` e `adversarial-review` na fase 2.

## Fase 1: cega

1. Abra o `caso.json` do estudo (modelo em `case_studies/_modelo`). Obtenha o regulamento pela URL listada, ou peça o arquivo ao humano. Registre o hash: `promoaudit hash arquivo.pdf`.
2. Leia o regulamento **inteiro**, inclusive quadros, anexos e termos. Não pare na primeira regra que parecer suficiente.
3. Para cada decisão, anote o item que a sustenta:
   - qual extração se aplica;
   - quais dígitos, de quais prêmios e em que ordem;
   - faixas válidas e o que fazer quando o valor não cabe;
   - o que fazer quando o número apurado não leva a um participante válido.
4. Procure outra leitura possível para cada decisão. Onde o texto permitir mais de uma, ou não disser nada, registre em `ambiguidades`. Não preencha lacuna com costume de mercado.
5. Escreva a resposta conforme `docs/FORMATO.md`, com a leitura que julgar mais bem sustentada. Se outra leitura mudar o número, entregue uma segunda resposta.
6. Rode `apurar`, copie o número para `numero_referencia` e rode `validar-resposta`.
7. Entregue ao humano para selar. Pare aqui: não busque o resultado divulgado.

Se o regulamento não permitir calcular, diga isso. É uma resposta válida.

## Fase 2: comparação

Só depois que as respostas estiverem seladas e o organizador abrir a fase.

1. Rode `promoaudit comparar resposta.json --publicado NUMERO`.
2. Se os números forem iguais, confira se a igualdade depende de alguma escolha ambígua.
3. Se forem diferentes, tente **derrubar a própria resposta** antes de qualquer outra explicação: extração, ordem, faixa, ajuste e transcrição.
4. Liste as explicações compatíveis com o regulamento e o documento que confirmaria cada uma.
5. Trate probabilidades como condicionais: elas dependem da quantidade distribuída e da forma de distribuição. Diga quais hipóteses usou.
6. Separe fato, cálculo, hipótese e o que não dá para saber.

## Caso novo

`promoaudit novo-caso NNN-nome`, preencha, rode `validar-repo`. Não antecipe dúvidas nem resultados no texto do caso.

## Limites

- Nunca escreva "fraude", "manipulação" ou "favorecimento" como conclusão.
- Não procure, nomeie nem registre ganhadores ou participantes.
- Concordância entre modelos não é prova: eles leem os mesmos documentos.
