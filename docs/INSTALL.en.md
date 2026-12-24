# Install in each AI

[Português](INSTALAR.md) · [Illustrated guides](guias/README.en.md)

The plugin lives in `plugin/`. Tests, site and lab are not installed. Download the ready-made files from the releases page and check their hash in `SHA256SUMS`.

| Agent | What it installs | Test status |
|---|---|---|
| Claude Code, Codex CLI, Gemini CLI | 12 skills and 14 tools | Installed, server connected, tools listed by the app itself |
| Claude on the web and on mobile | Skills, with the engine inside `promoaudit`; no server | Installed on an account: 12 skills loaded and 6 of 6 requests, using the engine inside the skill ([caveats](TESTS.en.md)). Phone not checked |
| ChatGPT | A skill zip, or instructions in a project | Worked on Plus with the package attached to the chat, 6 of 6 requests. Project, skill and installed plugin: not tested ([caveats](TESTS.en.md)) |
| Antigravity | 12 skills, 14 tools and one rule | Not confirmed in the app |
| Cursor, VS Code | MCP server | Not tested in the app |
| Local models | Instructions and terminal | Not tested |

"Not tested" means just that: the steps follow the documentation, but nobody has confirmed them in the app. If you do, tell us in an issue.

**Official directories.** Today, install from the `gokuhayda/promoaudit-ai` marketplace (in Claude: [claude.ai/plugins](https://claude.ai/plugins), Add, Add marketplace) or from the files on the releases page: PromoAudit is **not listed yet**. Later, if approved: [Claude plugins](https://claude.ai/customize/plugins) and [ChatGPT plugins](https://chatgpt.com/plugins).

Step by step: [Claude](guias/1-claude.en.md) · [ChatGPT and Codex](guias/2-chatgpt-codex.en.md) · [Gemini CLI and Antigravity](guias/3-gemini-antigravity.en.md)

## Cursor, VS Code and other MCP clients

```json
{
  "mcpServers": {
    "promoaudit": {
      "command": "uv",
      "args": ["run", "--frozen", "--script", "PATH/TO/promoaudit-ai/plugin/servidor.py"],
      "env": {"PROMOAUDIT_PASTA": "PATH/TO/A/FOLDER/OF/YOURS"}
    }
  }
}
```

## Terminal only

```bash
pip install git+https://github.com/gokuhayda/promoaudit-ai
promoaudit help
```

Optional extras, on Python 3.11 or newer: `[midia]` reads text in photos and scanned PDFs, `[fala]`, experimental, transcribes speech and downloads a model on first use.

## Settings

| Variable | What for |
|---|---|
| `PROMOAUDIT_PASTA` | Working folder. Default: `~/.promoaudit` |
| `PROMOAUDIT_DOMINIOS` | Extra domains the rules reader may open, comma separated |
| `PROMOAUDIT_EMBARGO` | List of terms that must not appear in a draft |
| `PROMOAUDIT_CHAVE` | Another place for the key that seals approvals |

The program and most documents are in Portuguese.
