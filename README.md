# PromoAudit AI

![PromoAudit AI. Descubra. Cruze. Verifique. Sorteios, cupons, descontos e preços.](marca/banner.png)

*Question everything. Verify independently.*

**Um plugin que dá à sua IA o método e a calculadora para investigar promoções no Brasil.**

A IA que você já usa pesquisa, lê e conversa. O PromoAudit acrescenta roteiros de investigação, contas exatas, controle de evidências e os canais oficiais. Não há servidor, conta nem rastreamento.

[English](README.en.md) · [Instalar em cada IA](docs/INSTALAR.md) · [Tutorial](docs/TUTORIAL.md) · [Comandos](docs/COMANDOS.md) · [O que foi testado](docs/TESTES.md)

## Peça assim

| Você diz | O que acontece |
|---|---|
| "Confira se este sorteio está correto" | A IA lê a regra, o motor refaz a conta e compara com o divulgado |
| "Confira meus números da sorte" | Compara os seus números sem guardar nenhum |
| "O que teria de ser verdade para sair esse número?" | Deduz a condição exata, mostra as hipóteses que coexistem e o documento que decide |
| "Investigue as promoções dessa empresa nos últimos cinco anos" | Consulta o cadastro oficial e mostra o histórico |
| "Essa Black Friday é falsa?" | Compara a oferta com preços datados de antes |
| "Encontre cupons dessa pizzaria" | Procura cupons públicos e confere as condições |
| "Descubra falhas neste desconto" | Simula a regra do cupom, sem tocar na loja |
| "Esse vídeo se contradiz?" | Marca os números e datas da transcrição e compara cada afirmação com o regulamento e o carrinho |
| "Qual é o mínimo que preciso pedir à empresa?" | Aponta o dado mais barato que decide, muitas vezes um total, sem a lista |
| "Escreva para a empresa e acompanhe" | Confere o endereço, mostra a prévia e só segue com a sua aprovação; depois controla prazo e resposta |
| "Onde posso reclamar?" | Indica o canal certo e escreve um rascunho, que você envia |
| "Monte o dossiê e confira antes de eu protocolar" | Gera relatório, matriz, gráficos e programa que refaz a conta; aponta anexo que falta ou sobra |

## Instale

**Claude Code**

```text
/plugin install promoaudit --marketplace gokuhayda/promoaudit-ai
```

**Gemini CLI**

```bash
gemini extensions install https://github.com/gokuhayda/promoaudit-ai
```

**Codex**

```bash
codex plugin marketplace add gokuhayda/promoaudit-ai
codex plugin add promoaudit@promoaudit-ai
```

Os três usam o [uv](https://docs.astral.sh/uv/) para abrir o servidor local, com dependências em versão exata. Ele baixa o Python 3.11 se faltar. Sem o uv, ou no Claude do navegador e do celular, a skill roda o mesmo motor só com Python.

**Claude Desktop, ChatGPT, Antigravity, Cursor e modelos locais:** veja [docs/INSTALAR.md](docs/INSTALAR.md), que diz o que foi testado em cada um.

**Só o terminal**, com Python 3.10 ou mais novo e nenhuma dependência:

```bash
pip install git+https://github.com/gokuhayda/promoaudit-ai
promoaudit desafio
```

## Como funciona

![Fontes públicas, leitura, cálculo, refutação e relatório. Se a refutação acha erro na leitura, volta e refaz.](marca/fluxo.svg)

A IA pode errar a leitura, então cada decisão cita o item do regulamento. A conta é feita por código, que não erra a soma e não conhece empresa nenhuma. Antes de apontar uma diferença, o método manda procurar aditamento, desclassificação e erro próprio.

Uma diferença entre números não prova irregularidade. Uma coincidência também não prova que tudo correu bem.

## Antes de usar um resultado

- Esta ferramenta dá apoio à investigação e ao cálculo.
- Seus resultados não são decisão judicial nem declaração oficial de fraude.
- Divulgar um achado é decisão e responsabilidade de quem divulga, sem afastar as responsabilidades legais que caibam aos mantenedores.
- Possível irregularidade deve ser levada às autoridades competentes.
- Nenhuma denúncia ou acusação é publicada automaticamente.

Leia a [política de divulgação responsável](docs/politicas/RESPONSIBLE_DISCLOSURE_POLICY.md) e a [de privacidade](docs/politicas/PRIVACY_POLICY.md).

## Aprenda jogando

`promoaudit desafio` abre dez promoções inventadas. Metade está certa, e descobrir isso vale o mesmo. Há também uma trilha de enigmas em [quest/LEIA.md](quest/LEIA.md).

## Participe

Para usar, não precisa de fork. Para contribuir, faça um fork, teste uma ideia em [`lab/`](lab/LEIA.md) e abra um pedido de mudança. As regras estão em [CONTRIBUTING.md](CONTRIBUTING.md). Os limites e o que falta estão em [ROADMAP.md](ROADMAP.md).

Criado e mantido por Éric G. R. Sena ([GitHub](https://github.com/gokuhayda)). Código e textos próprios sob licença MIT. Marcas e regulamentos são dos seus donos.

O PromoAudit AI pode cometer erros. Verifique os resultados em fontes oficiais.

<!-- Toda urna precisa girar antes de falar. O programa também: experimente "promoaudit girar". Boa caçada. -->
