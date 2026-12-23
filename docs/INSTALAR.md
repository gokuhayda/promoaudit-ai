# Instalar em cada IA

O plugin fica na pasta `plugin/`. O resto do repositório (testes, site, laboratório) não é instalado. Baixe os arquivos prontos na página de versões e confira o hash em `SHA256SUMS`.

| Agente | O que instala | Situação do teste |
|---|---|---|
| Claude Code 2.1.357 | Plugin: 10 skills e 14 ferramentas | Instalado, servidor conectado e ferramentas listadas pelo próprio Claude Code |
| Codex CLI 0.179.0 | Plugin: 10 skills e 14 ferramentas | Instalado e ferramenta chamada pelo próprio Codex |
| Gemini CLI 0.74.1 | Extensão: 10 skills e 14 ferramentas | Instalada e servidor conectado |
| Claude Desktop | Pacote `.mcpb` | **Não distribuído.** Falta testar no aplicativo |
| Claude no navegador e celular | Skill em `.zip` com o motor | Motor testado a partir do zip. Não testado no aplicativo |
| ChatGPT | Skill em `.zip` ou instruções | Não testado |
| Antigravity | Plugin: 10 skills, 14 ferramentas e uma regra | **Não homologado.** Segue a documentação oficial de dezembro de 2026; ninguém confirmou no aplicativo |
| Cursor, VS Code | Servidor MCP | Não testado no aplicativo; o servidor passa com o cliente oficial do protocolo |
| Modelos locais (Ollama e outros) | Instruções e terminal | Não testado |

"Não testado" quer dizer isso mesmo: a instrução segue a documentação ou o formato conhecido, mas ninguém confirmou no aplicativo. Se testar, conte numa issue.

Os testes acima foram feitos sem conta nem modelo: provam que o plugin instala e as ferramentas respondem. Não provam que cada IA escolhe a skill certa sozinha.

## Claude Code

```text
/plugin install promoaudit --marketplace gokuhayda/promoaudit-ai
```

## Codex

```bash
codex plugin marketplace add gokuhayda/promoaudit-ai
codex plugin add promoaudit@promoaudit-ai
```

## Gemini CLI

Baixe `promoaudit-plugin-*.zip`, descompacte e rode:

```bash
gemini extensions install ./promoaudit
```

## Claude Desktop

O pacote `.mcpb` existe, passa no validador oficial e responde quando aberto pelo uv, mas nunca foi testado no aplicativo. Por isso não entra na versão. Quem quiser testar gera com `python scripts/empacotar.py`; ele sai em `dist/candidatos`. Exige que o Claude Desktop encontre o uv; o aplicativo não traz Python.

## Claude no navegador e no celular

Baixe `promoaudit-skill-*.zip` e envie nas configurações de skills. Precisa de execução de código ligada. O motor vai junto e roda sem internet; a pesquisa fica com o Claude.

## ChatGPT

O ChatGPT não abre servidor MCP local. Duas saídas:

- **Se a sua conta aceita skills**, envie `promoaudit-skill-*.zip`.
- **Em um projeto ou GPT próprio**, cole o texto de [`prompts/INSTRUCOES_CHAT.md`](../prompts/INSTRUCOES_CHAT.md) nas instruções e anexe o mesmo zip, para a análise de dados rodar o motor.

## Antigravity

Baixe `promoaudit-plugin-*.zip`, descompacte e rode:

```bash
agy plugin validate ./promoaudit
agy plugin install ./promoaudit
agy plugin list
```

Sem a linha de comando, copie a pasta para `~/.gemini/config/plugins/promoaudit` ou, só no projeto, para `.agents/plugins/promoaudit`. Para tirar: `agy plugin uninstall promoaudit`, ou apague a pasta. Precisa do `uv` instalado.

O plugin usa `plugin.json`, `mcp_config.json`, `rules/AGENTS.md` e `skills/`. Os arquivos foram conferidos com a documentação, não com o aplicativo.

## Cursor, VS Code e outros com MCP

```json
{
  "mcpServers": {
    "promoaudit": {
      "command": "uv",
      "args": ["run", "--no-project", "--python", ">=3.11", "--with", "mcp>=2.4,<3", "--with", "pypdf>=7.3,<8", "python", "CAMINHO/DO/promoaudit-ai/plugin/servidor.py"],
      "env": {"PROMOAUDIT_PASTA": "CAMINHO/DE/UMA/PASTA/SUA"}
    }
  }
}
```

No Cursor, o arquivo é `.cursor/mcp.json`. No VS Code, a chave principal é `servers`.

## Modelos locais

Cole `prompts/INSTRUCOES_CHAT.md` como instrução do modelo e rode os comandos no terminal. Modelos pequenos erram a leitura do regulamento com mais frequência: confira cada item.

## Só o terminal

```bash
pip install git+https://github.com/gokuhayda/promoaudit-ai
promoaudit ajuda
```

## Ajustes

| Variável | Para quê |
|---|---|
| `PROMOAUDIT_PASTA` | Pasta de trabalho. Padrão: `~/.promoaudit` |
| `PROMOAUDIT_DOMINIOS` | Domínios a mais que o leitor de regulamentos pode abrir, separados por vírgula |
| `PROMOAUDIT_EMBARGO` | Lista de termos que não podem sair em rascunho de divulgação |
