# 3. Instalar no Gemini CLI e no Antigravity

[English](3-gemini-antigravity.en.md) · [Todos os guias](LEIA.md)

## Gemini CLI

```bash
gemini extensions install https://github.com/gokuhayda/promoaudit-ai
gemini extensions list
```

Testado: instala a partir do zip da versão, lista as skills e conecta o servidor.

## Antigravity

Baixe `promoaudit-plugin-*.zip`, descompacte e rode:

```bash
agy plugin validate ./promoaudit
agy plugin install ./promoaudit
```

Sem a linha de comando, copie a pasta para `~/.gemini/config/plugins/promoaudit`.

**Não homologado no aplicativo.** Os arquivos seguem a documentação; ninguém confirmou a tela.
