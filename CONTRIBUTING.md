# Como contribuir

1. Faça um fork e trabalhe em `lab/` ou no código.
2. Mostre um caso em que a mudança acerta e outro em que ela deve calar.
3. Rode os testes e o gate:

```bash
pip install -e ".[tudo]"
python -m unittest discover -s tests -t .
python scripts/gate_publicacao.py --modo ci
```

4. Abra o pedido de mudança e diga o que não conseguiu testar.

**Bom para começar:** testar o plugin num agente ainda não testado, conferir uma norma na fonte, criar um desafio com promoção inventada, melhorar uma frase confusa.

**Não aceitamos:** dado pessoal, acusação a empresa, cupom privado, prova de falha em loja real, mudança de critério junto com a mudança que ele avalia, dependência nova no núcleo sem conversa antes.

Critique o argumento, não a pessoa. Não procure ganhadores, funcionários ou empresas em nome do projeto.
