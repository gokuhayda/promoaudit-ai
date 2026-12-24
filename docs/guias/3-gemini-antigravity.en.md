# 3. Install in Gemini CLI and Antigravity

[Português](3-gemini-antigravity.md) · [All guides](README.en.md)

## Gemini CLI

```bash
gemini extensions install https://github.com/gokuhayda/promoaudit-ai
gemini extensions list
```

Tested: it installs from the release zip, lists the skills and connects the server.

## Antigravity

Download `promoaudit-plugin-*.zip`, unzip it and run:

```bash
agy plugin validate ./promoaudit
agy plugin install ./promoaudit
```

Without the command line, copy the folder to `~/.gemini/config/plugins/promoaudit`.

**Not confirmed in the app.** The files follow the documentation; nobody has checked the screen.
