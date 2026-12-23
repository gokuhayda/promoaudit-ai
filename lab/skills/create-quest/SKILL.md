---
name: create-quest
description: Cria, gera e valida etapas do PromoAudit Quest com promoções inventadas. Use para escrever novos enigmas ou ligar a trilha a um caso novo. Não use para divulgar resultado de caso real.
---

# create-quest

- **Entrada:** o que a etapa deve ensinar.
- **Saída:** fonte privada com respostas e `quest/trilha.json` gerada.
- **Pare se:** o enigma depender de caso real em fase cega.
- **Erros comuns:** enigma que imita a regra de um caso aberto; final em que a empresa sempre está errada; resposta deixada em teste ou commit.

## Passos

1. Escolha uma lição: ordem, faixa, aproximação, ambiguidade, aditamento ou elegibilidade.
2. Invente empresa, regulamento e bilhetes. Confira que a regra não lembra a de um caso aberto.
3. Calcule a resposta com o motor. Liste em `erradas` os erros que a etapa quer provocar.
4. Peça a alguém que resolva sem ajuda. Se houver duas respostas defensáveis, corrija o texto ou faça da ambiguidade a resposta.
5. Guarde a fonte **fora do repositório** e rode `python harness/quest.py gerar FONTE` e depois `jogar FONTE`.
6. Se criar um ovo de Páscoa, declare-o em `quest/LEIA.md`.

Não publique nada sem autorização humana.
