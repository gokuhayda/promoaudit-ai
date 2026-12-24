# 4. Sua primeira auditoria

[English](4-primeira-auditoria.en.md) · [Todos os guias](LEIA.md)

Dez minutos, com uma promoção inventada.

## A regra

> São 30 séries, de 00 a 29. A série usa a dezena do 1º e a do 2º prêmio; se passar de 29, subtrai-se 30 até caber. O cupom usa o último algarismo dos cinco prêmios, na ordem.

Bilhetes: 042046, 006564, 053708, 018061 e 000530. A loja divulgou 16.64902.

## No portal

Abra **Sorteio** e toque em **Preencher com exemplo inventado**.

![A página mostra o número de referência 16.64810 e diz que a diferença pode ser normal.](img/portal-sorteio-pt.png)

## No terminal

![O programa calcula 16.64810 e responde REQUIRES_CLARIFICATION.](img/terminal-auditoria.png)

## Como ler

1. **16.64810 é a referência**, o número que sai da conta.
2. **16.64902 foi o divulgado.** Diferente não quer dizer errado: pode ser que ninguém tivesse o 16.64810.
3. **REQUIRES_CLARIFICATION** quer dizer que falta documento. A ata ou o total de números entregues resolve.
4. **A emissão** mostra se a quantidade de bilhetes cria números que nunca saem. Aqui a regra usa só o final de cada bilhete, então quase nada muda.

## Depois

1. Refaça a transcrição dos bilhetes, com os zeros.
2. Procure aditamento e errata.
3. Pergunte à empresa: `promoaudit esclarecimento --fatos "o que você viu"`.
4. Só então decida se leva a um órgão. Quem envia é você.
