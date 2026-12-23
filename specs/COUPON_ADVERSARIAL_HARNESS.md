# Harness adversarial de cupons

Verifica o verificador: ele acha a falha plantada e cala quando a política está certa?

1. **Políticas corretas**, sorteadas: nenhuma pode gerar alarme.
2. **Políticas com uma falha plantada**, de cada tipo do catálogo: a falha certa precisa aparecer, com contraexemplo.
3. **Contraexemplo refeito** do zero pelo simulador: a violação tem de se repetir.
4. **Propriedades** em carrinhos sorteados: total nunca negativo, teto respeitado, mesma semente com mesmo resultado.
5. **Isolamento:** o módulo não importa rede.

```bash
python -m unittest tests.test_logica_comercial
```

Não mede loja real nem cobre falha que não está no catálogo.
