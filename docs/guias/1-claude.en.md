# 1. Install in Claude

[Português](1-claude.md) · [All guides](README.en.md)

## Claude Code

1. Install [uv](https://docs.astral.sh/uv/), which starts the local server.
2. In Claude Code, type:

```text
/plugin install promoaudit --marketplace gokuhayda/promoaudit-ai
```

3. Ask "Did this prize draw follow its rules?" and paste the rules.

Tested: Claude Code installs it, lists 12 skills, connects the server and uninstalls it.

## Web, desktop and mobile

1. On the web, open Customize > Plugins > Add > Upload plugin.
2. Send `promoaudit-plugin-*.zip` from the releases page.
3. Keep code execution on. The plugin then applies to your account, on mobile too.

Chat loads the skills, not the server. The engine ships inside the `promoaudit` skill and runs there, offline.

**Not yet tested in the app.** The steps follow Anthropic's documentation, so there is no screenshot here.
