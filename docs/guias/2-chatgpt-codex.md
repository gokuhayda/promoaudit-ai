# 2. Instalar no ChatGPT e no Codex

[English](2-chatgpt-codex.en.md) · [Todos os guias](LEIA.md)

## Codex

```bash
codex plugin marketplace add gokuhayda/promoaudit-ai
codex plugin add promoaudit@promoaudit-ai
```

Testado: o Codex instala, abre o servidor local e chama uma ferramenta.

## ChatGPT

O ChatGPT só aceita servidor local de parceiros aprovados pela OpenAI, então ali vai só a skill, com o motor dentro. No aplicativo do computador dá para instalar como [plugin local](../INSTALAR.md#chatgpt). Nos demais:

1. **Conta que aceita skill própria:** envie `promoaudit-skill-*.zip`.
2. **Projeto:** cole [`prompts/INSTRUCOES_CHAT.md`](../../prompts/INSTRUCOES_CHAT.md) nas instruções e anexe o mesmo zip. A análise de dados roda o motor.

Funcionou no ChatGPT Plus com o pacote anexado à conversa ([ressalvas](../TESTES.md)). Projeto e plugin instalado ainda não foram testados.

O PromoAudit **ainda não está** no diretório de plugins. Se for aprovado, será encontrado em https://chatgpt.com/plugins, também pelo menu Plugins do ChatGPT.
