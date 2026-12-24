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

1. No navegador, abra [claude.ai/plugins](https://claude.ai/plugins), toque em Adicionar (Add), escolha Add marketplace e digite `gokuhayda/promoaudit-ai`.
2. Abra o PromoAudit AI na lista e toque em Add. Se preferir arquivo, use Add > Upload plugin com `promoaudit-plugin-*.zip`, da página de versões.
3. Deixe ligada a execução de código. O plugin passa a valer na sua conta, também no celular.

O bate-papo carrega as skills, não o servidor. O motor vai junto da skill `promoaudit` e roda ali, sem internet.

O teste no aplicativo foi feito com o plugin enviado por arquivo. Pelo marketplace, o Claude no navegador leu o repositório e listou o PromoAudit AI (24/12/2026); o uso depois de instalar por esse caminho ainda não foi testado. Veja as [ressalvas](../TESTES.md).

## Deu errado?

| O que aparece | O que fazer |
|---|---|
| "uv não encontrado" | Instale o uv e reabra o Claude Code |
| As ferramentas não aparecem | A skill `promoaudit` usa o mesmo motor com Python |
| A consulta ao cadastro falha | Peça ao Claude que abra a página oficial |
