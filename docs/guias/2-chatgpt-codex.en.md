# 2. Install in ChatGPT and Codex

[Português](2-chatgpt-codex.md) · [All guides](README.en.md)

## Codex

```bash
codex plugin marketplace add gokuhayda/promoaudit-ai
codex plugin add promoaudit@promoaudit-ai
```

Tested: Codex installs it, starts the local server and calls a tool.

## ChatGPT

ChatGPT accepts local servers only from partners approved by OpenAI, so only the skill goes there, with the engine inside. In the desktop app it can be installed as a [local plugin](../INSTALAR.md#chatgpt) (steps in Portuguese). Otherwise:

1. **An account that takes your own skills:** send `promoaudit-skill-*.zip`.
2. **A project:** paste [`prompts/INSTRUCOES_CHAT.md`](../../prompts/INSTRUCOES_CHAT.md) into the instructions and attach the same zip. Data analysis runs the engine.

It worked on ChatGPT Plus with the package attached to the chat ([caveats](../TESTS.en.md)). A project and an installed plugin have not been tested yet.

PromoAudit is **not in** the plugin directory yet. If approved, it will be at https://chatgpt.com/plugins, also under Plugins in ChatGPT.
