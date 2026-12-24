# PromoAudit AI

*Question everything. Verify independently.*

Dá ao seu agente de IA o método e a calculadora para conferir promoções no Brasil: sorteios pela Loteria Federal, cupons, descontos, preços e Black Friday. A IA pesquisa e lê; o PromoAudit refaz a conta com exatidão, testa explicações regulares antes de apontar uma diferença e indica os canais oficiais. Não conclui fraude.

## Use

Peça em linguagem comum: "confira se este sorteio seguiu o regulamento", "essa Black Friday é de verdade?", "onde posso reclamar?". São 12 skills e 14 ferramentas.

## Instale no Claude

No navegador, abra [claude.ai/plugins](https://claude.ai/plugins), toque em Adicionar (Add), escolha Add marketplace, digite `gokuhayda/promoaudit-ai` e toque em Add no PromoAudit AI. No Claude Code:

```text
/plugin install promoaudit --marketplace gokuhayda/promoaudit-ai
```

## O que roda

- Um servidor MCP local, aberto pelo [uv](https://docs.astral.sh/uv/) a partir de `servidor.py`. As dependências têm versão exata e hash em `servidor.py.lock` e vêm do PyPI na primeira vez.
- Onde não há servidor local, como no Claude do navegador e do celular, a skill `promoaudit` roda o mesmo motor com `scripts/rodar.py`, só com Python, sem instalar nada.

Não há hooks, tarefas em segundo plano, código compactado nem atualização automática.

## O que sai do seu computador

Só consultas a fontes públicas, quando você pede: cadastro de promoções do Ministério da Fazenda (SCPC), Loterias CAIXA, Diário Oficial, Planalto, gov.br e Internet Archive. O nome da empresa ou o número do certificado pesquisado vai nessa consulta. Nenhum dado vai para o autor do plugin: não há servidor, conta, telemetria nem anúncio.

## O que fica guardado

Uma base de promoções públicas, casos que você abrir e relatórios, só na sua pasta `~/.promoaudit`. Apague a pasta para apagar tudo.

## O que ele não faz

Não publica, não compra, não protocola e não envia mensagem. Uma mensagem formal só é liberada depois de você ver e aprovar o texto inteiro, e quem envia é o seu próprio e-mail. CPF, telefone, e-mail e acusação bloqueiam o rascunho.

Precisa de Python 3.10 ou mais novo. Licença MIT. Código, testes, política de privacidade e limites: <https://github.com/gokuhayda/promoaudit-ai>.

O PromoAudit AI pode cometer erros. Verifique os resultados em fontes oficiais.
