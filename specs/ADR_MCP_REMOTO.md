# Decisão: sem servidor MCP remoto na versão 1.0

**Estado:** proposta para o mantenedor decidir. Regras oficiais lidas em 23/12/2026.

## A pergunta

Para alcançar quem usa a IA no navegador e no celular, o PromoAudit precisa de um servidor na internet?

## O que as plataformas aceitam

| Onde | Servidor local | Servidor remoto | Skill com código |
|---|---|---|---|
| Claude, bate-papo (web, computador, celular) | Ignorado | Aceito | Aceita; só a pasta da skill é copiada |
| Claude Cowork | Aceito quando a sessão roda no computador da pessoa | Aceito | Aceita |
| Claude Code, Codex, Gemini CLI | Aceito | Aceito | Aceita |
| ChatGPT | Só parceiro aprovado pela OpenAI | Aceito, com endereço público, domínio verificado e política de privacidade | Aceita no envio “só skills” |

Fontes: [componentes por aplicativo](https://claude.com/docs/plugins/platform-support), [skills com código](https://claude.com/docs/skills/how-to), [envio à OpenAI](https://developers.openai.com/plugins/deploy/submission) e [plugin só de computador](https://developers.openai.com/plugins/deploy/desktop-only).

## Opções

| | Alcance | Privacidade | Custo e manutenção | Limite |
|---|---|---|---|---|
| 1. Local mais skill com o motor | Todos os da tabela, menos servidor local no ChatGPT | Nada passa pelo mantenedor | Nenhum | Consulta ao cadastro oficial pode falhar onde a área de código não tem rede |
| 2. Só skill | Igual ao da opção 1 | Igual | Nenhum | Perde aprovação em janela, base local e ferramentas |
| 3. Remoto mínimo, só cálculo | Igual ao da opção 1, com ferramentas no ChatGPT e no bate-papo | Regras e números passam por um servidor do mantenedor | Hospedagem, domínio, vigilância, incidentes | Não guarda caso nem mensagem |
| 4. Remoto completo | Igual | Casos, protocolos e contatos de terceiros num servidor | Alto, com deveres da LGPD | Contraria o desenho do produto |

## Decisão

**Opção 1.** O que faltava no navegador e no celular não era servidor: era o motor estar dentro da skill. Na rc.4 ele está, e a mesma pasta serve a todos.

A opção 3 só volta à mesa se um teste real mostrar que o modelo não consegue rodar a skill nesses aplicativos, ou se a OpenAI recusar o envio só com skills.

## Se um dia houver remoto

- Só funções puras: calcular, conferir desconto e carrinho, deduzir condições. Nada que leia arquivo, consulte endereço dado pela pessoa, guarde caso ou redija mensagem.
- Sem conta, banco, cookie nem registro do conteúdo. Só contagem de pedidos e erros.
- Teto de tamanho, tempo e pedidos por minuto; um processo por pedido; sem saída de rede.
- O pacote local continua completo e não depende dele.
- Antes de ligar: autorização do mantenedor, custo mensal com teto, política de privacidade revista e teste de abuso.

## Consequências

O PromoAudit não aparece como aplicativo com ferramentas no ChatGPT. A consulta ao cadastro oficial, no navegador e no celular, fica com a busca da própria IA. Se o código e a skill mudarem de lugar, `tests/test_distribuicao.py` avisa.
