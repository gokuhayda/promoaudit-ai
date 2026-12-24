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

1. On the web, open [claude.ai/plugins](https://claude.ai/plugins), select Add, then Add marketplace, and type `gokuhayda/promoaudit-ai`.
2. Open PromoAudit AI in the list and select Add. If you prefer a file, use Add > Upload plugin with `promoaudit-plugin-*.zip`, from the releases page.
3. Keep code execution on. The plugin then applies to your account, on mobile too.

Chat loads the skills, not the server. The engine ships inside the `promoaudit` skill and runs there, offline.

The in-app test used the plugin sent as a file. Through the marketplace, Claude on the web read the repository and listed PromoAudit AI (2026-12-24); using it after installing that way has not been tested yet. See the [caveats](../TESTS.en.md).
