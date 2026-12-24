# Mural voluntário

Quem quiser aparecer manda um arquivo, criado assim:

```bash
promoaudit quest mural --participante "Apelido" --saida apelido.json
```

O arquivo tem apelido, nível, pontos, medalhas, uma chave pública e a assinatura. Se você quiser, a conta do GitHub (`--conta`). Nada de nome completo, e-mail, CPF ou empresa.

`python scripts/validar_mural.py` confere forma, contas e assinatura. Isso mostra que o arquivo não mudou, não que o percurso é verdadeiro: o mural é uma lista de presença, não um ranking. A ordem é alfabética.

Para sair, abra um pedido que apague o seu arquivo. Lembre que o histórico do Git guarda o que já foi publicado.

Hoje o mural está vazio.
