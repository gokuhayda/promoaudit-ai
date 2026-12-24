# Tutorial: sua primeira auditoria

Prefere ver com imagens? [Guia ilustrado](guias/4-primeira-auditoria.md). Quer aprender aos poucos? [Academia](academia/LEIA.md).

Usa a promoção inventada Lúmen, em `examples/ficticio-lumen`. Leva uns dez minutos.

## Com a sua IA

Instale o plugin, abra esta pasta e peça:

> Leia examples/ficticio-lumen/REGULAMENTO_FICTICIO.md, escreva a regra com o item de cada decisão e calcule o número de referência com os bilhetes do exemplo.

Compare com `examples/ficticio-lumen/resposta.json`. Depois peça:

> Agora tente provar que você errou.

## No terminal

Instale com `pip install .` nesta pasta.

```bash
promoaudit apurar examples/ficticio-lumen/resposta.json
promoaudit validar-resposta examples/ficticio-lumen/resposta.json
promoaudit interpretacoes examples/ficticio-lumen/resposta.json
```

## Preço

```bash
promoaudit desconto-real --habitual 100 --anunciado 250 --promocional 120
```

O anúncio diz 52% de desconto. Quem costumava pagar 100 vai pagar 20% a mais.

## O que fazer com uma diferença

1. Refaça a transcrição dos bilhetes.
2. Procure aditamento e errata.
3. Pergunte à empresa: `promoaudit esclarecimento --fatos "o que você viu"`.
4. Só depois decida se é o caso de levar a um órgão: `promoaudit denuncia divergencia_matematica`.
