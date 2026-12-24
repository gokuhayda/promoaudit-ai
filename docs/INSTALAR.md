# Instalar em cada IA

[English](INSTALL.en.md) · [Guias com imagens](guias/LEIA.md) · [Testar no aplicativo](HOMOLOGAR.md)

O plugin fica na pasta `plugin/`. O resto do repositório (testes, site, laboratório) não é instalado. Baixe os arquivos prontos na página de versões e confira o hash em `SHA256SUMS`.

| Agente | O que instala | Situação do teste |
|---|---|---|
| Claude Code 2.1.357 | Plugin: 12 skills e 14 ferramentas | Instalado, servidor conectado e ferramentas listadas pelo próprio Claude Code |
| Codex CLI 0.179.0 | Plugin: 12 skills e 14 ferramentas | Instalado e ferramenta chamada pelo próprio Codex |
| Gemini CLI 0.74.1 | Extensão: 12 skills e 14 ferramentas | Instalada e servidor conectado |
| Claude no navegador e no celular | Plugin, pelo zip ou por marketplace: carrega as skills, não o servidor | Instalado na conta: 12 skills carregadas e 6 de 6 pedidos, com o motor da skill ([ressalvas](TESTES.md)). Celular não verificado |
| ChatGPT | Skill em `.zip` ou instruções | Funcionou no Plus com o pacote anexado à conversa, 6 de 6 pedidos. Projeto, skill e plugin instalados: não testados ([ressalvas](TESTES.md)) |
| Antigravity | Plugin: 12 skills, 14 ferramentas e uma regra | **Não homologado.** Segue a documentação oficial de dezembro de 2026; ninguém confirmou no aplicativo |
| Cursor, VS Code | Servidor MCP | Não testado no aplicativo; o servidor passa com o cliente oficial do protocolo |
| Modelos locais (Ollama e outros) | Instruções e terminal | Não testado |

"Não testado" quer dizer isso mesmo: a instrução segue a documentação ou o formato conhecido, mas ninguém confirmou no aplicativo. Se testar, conte numa issue.

Os testes acima foram feitos sem conta nem modelo: provam que o plugin instala e as ferramentas respondem. Não provam que cada IA escolhe a skill certa sozinha.

## Diretórios oficiais

**Hoje:** o PromoAudit se instala pelo marketplace `gokuhayda/promoaudit-ai` ou pelos arquivos da página de versões. **Ainda não está** nos diretórios. **Depois, se for aprovado:** [plugins do Claude](https://claude.ai/customize/plugins) e [plugins do ChatGPT](https://chatgpt.com/plugins).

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

```bash
gemini extensions install https://github.com/gokuhayda/promoaudit-ai
```

Ele baixa da página de versões o arquivo do seu sistema (`darwin`, `linux` ou `win32.promoaudit.zip`). Sem versão publicada, use o zip descompactado: `gemini extensions install ./pasta`.

## Claude no navegador, no computador e no celular

O bate-papo do Claude carrega as skills de um plugin e ignora o servidor local ([tabela oficial](https://claude.com/docs/plugins/platform-support)). Por isso o motor vai dentro da skill `promoaudit`, que o copia para a área de execução de código.

1. No navegador, abra [claude.ai/plugins](https://claude.ai/plugins), toque em Adicionar (Add), escolha Add marketplace, digite `gokuhayda/promoaudit-ai`, abra o PromoAudit AI e toque em Add. Se preferir arquivo, use Add > Upload plugin com `promoaudit-plugin-*.zip`. Precisa de execução de código ligada.
2. O plugin passa a valer na sua conta, também no celular.

O teste no aplicativo foi feito com o plugin enviado por arquivo. Pelo marketplace, o Claude no navegador leu o repositório e listou o PromoAudit AI (24/12/2026); o uso depois de instalar por esse caminho ainda não foi testado.

Se a sua conta só aceitar skill avulsa, envie `promoaudit-skill-*.zip`. O motor roda sem internet; a pesquisa fica com o Claude. O comando que consulta o cadastro oficial precisa de rede e pode falhar ali: peça ao Claude que abra a página.

O pacote `.mcpb` do Claude Desktop não é distribuído: o diretório da Anthropic deixou de aceitá-lo e ele nunca foi testado no aplicativo. `python scripts/empacotar.py` ainda o gera em `dist/candidatos`.

## ChatGPT

O ChatGPT só aceita servidor local de parceiros aprovados pela OpenAI, então ali vai só a skill, com o motor dentro.

- **No aplicativo do computador**, como plugin local: descompacte `promoaudit-openai-skills-*.zip` (gerado por `python scripts/empacotar.py` em `dist/candidatos`, fora da versão até ser homologado) em `~/.codex/plugins/promoaudit`, crie `~/.agents/plugins/marketplace.json` com o conteúdo abaixo, reinicie o aplicativo e instale pela tela de plugins.

```json
{"name": "meus-plugins", "plugins": [{"name": "promoaudit", "source": {"source": "local", "path": "./.codex/plugins/promoaudit"}, "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}, "category": "Research"}]}
```

- **Se a sua conta aceita skill própria**, envie `promoaudit-skill-*.zip`.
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
      "args": ["run", "--frozen", "--script", "CAMINHO/DO/promoaudit-ai/plugin/servidor.py"],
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

Extras, no Python 3.11 ou mais novo: `[midia]` lê texto em foto e PDF escaneado; `[fala]`, experimental, transcreve áudio e baixa um modelo na primeira vez. `pip install "promoaudit-ai[midia] @ git+https://github.com/gokuhayda/promoaudit-ai"`.

## Ajustes

| Variável | Para quê |
|---|---|
| `PROMOAUDIT_PASTA` | Pasta de trabalho. Padrão: `~/.promoaudit` |
| `PROMOAUDIT_DOMINIOS` | Domínios a mais que o leitor de regulamentos pode abrir, separados por vírgula |
| `PROMOAUDIT_EMBARGO` | Lista de termos que não podem sair em rascunho de divulgação |
| `PROMOAUDIT_CHAVE` | Outro lugar para a chave que sela as aprovações |
