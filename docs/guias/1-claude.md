# 1. Instalar no Claude

[English](1-claude.en.md) · [Todos os guias](LEIA.md)

## Claude Code

1. Instale o [uv](https://docs.astral.sh/uv/), que abre o servidor local.
2. No Claude Code, digite:

```text
/plugin install promoaudit --marketplace gokuhayda/promoaudit-ai
```

3. Peça: "Confira se este sorteio está correto" e cole o regulamento.

Testado: o Claude Code instala, lista as 12 skills, conecta o servidor e desinstala.

## Navegador, computador e celular

1. No navegador, abra Customize > Plugins > Add > Upload plugin.
2. Envie o arquivo `promoaudit-plugin-*.zip` da página de versões.
3. Deixe ligada a execução de código. O plugin passa a valer na sua conta, também no celular.

O bate-papo carrega as skills, não o servidor. O motor vai junto da skill `promoaudit` e roda ali, sem internet.

**Ainda não testado no aplicativo.** A instrução segue a documentação da Anthropic; por isso não há tela aqui.

## Deu errado?

| O que aparece | O que fazer |
|---|---|
| "uv não encontrado" | Instale o uv e reabra o Claude Code |
| As ferramentas não aparecem | A skill `promoaudit` usa o mesmo motor com Python |
| A consulta ao cadastro falha | Peça ao Claude que abra a página oficial |
