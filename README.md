# PromoAudit AI

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="marca/banner-pt-escuro.svg">
  <img src="marca/banner-pt-claro.svg" width="100%" alt="PromoAudit AI. Descubra. Cruze. Verifique. Sorteios, cupons, descontos e preços.">
</picture>

*Question everything. Verify independently.*

**Um plugin que dá à sua IA o método e a calculadora para investigar promoções no Brasil.**

A IA que você já usa pesquisa, lê e conversa. O PromoAudit acrescenta roteiros de investigação, contas exatas, controle de evidências e os canais oficiais. Não há servidor, conta nem rastreamento.

**[Abrir o site e jogar](https://gokuhayda.github.io/promoaudit-ai/)** · [English](README.en.md) · [Instalar em cada IA](docs/INSTALAR.md) · [Guias ilustrados](docs/guias/LEIA.md) · [Academia](docs/academia/LEIA.md) · [Quest](quest/LEIA.md) · [Comandos](docs/COMANDOS.md) · [O que foi testado](docs/TESTES.md)

<details open>
<summary>Veja rodando, em 33 segundos (recolha para parar a animação)</summary>

![O programa refaz a conta de um sorteio inventado, mostra números que nunca saem, lista explicações para a diferença, barra uma acusação e abre a Quest.](marca/demo/demo-pt.gif)

Gravação real, com promoção inventada. Passo a passo com imagens paradas: [primeira auditoria](docs/guias/4-primeira-auditoria.md).
</details>

## Peça assim

| Você diz | O que acontece |
|---|---|
| "Confira se este sorteio está correto" | A IA lê a regra, o motor refaz a conta e compara com o divulgado |
| "Confira meus números da sorte" | Compara os seus números sem guardar nenhum, ou usa o cofre que fica só no seu computador |
| "Qual é a minha chance de verdade?" | Conta exata com a emissão da extração, e um intervalo quando falta o dado |
| "O que teria de ser verdade para sair esse número?" | Deduz a condição exata, mostra as hipóteses que coexistem e o documento que decide |
| "Investigue as promoções dessa empresa nos últimos cinco anos" | Consulta o cadastro oficial e mostra o histórico |
| "Essa Black Friday é falsa?" | Compara a oferta com preços datados de antes |
| "Encontre cupons dessa pizzaria" | Procura cupons públicos e confere as condições |
| "Descubra falhas neste desconto" | Simula a regra do cupom, sem tocar na loja |
| "Leia esta foto do regulamento" | Lê no seu computador, oculta CPF e pede que você confira cada algarismo |
| "Esse vídeo se contradiz?" | Marca os números e datas da transcrição e compara cada afirmação com o regulamento e o carrinho |
| "Qual é o mínimo que preciso pedir à empresa?" | Aponta o dado mais barato que decide, muitas vezes um total, sem a lista |
| "Escreva para a empresa e acompanhe" | Confere o endereço, mostra a prévia e só segue com a sua aprovação; depois controla prazo e resposta |
| "Onde posso reclamar?" | Indica o canal certo e escreve um rascunho, que você envia |
| "Monte o dossiê e confira antes de eu protocolar" | Gera relatório, matriz, gráficos e programa que refaz a conta; aponta anexo que falta ou sobra |

## Instale

**Claude, no navegador e no celular:** abra [claude.ai/plugins](https://claude.ai/plugins), toque em Adicionar (Add), escolha **Add marketplace**, digite `gokuhayda/promoaudit-ai`, abra o PromoAudit AI e toque em **Add**. Depois vale no celular, na mesma conta. Se preferir arquivo, use Upload plugin com `promoaudit-plugin`, da [página de versões](https://github.com/gokuhayda/promoaudit-ai/releases/latest).

**ChatGPT:** num projeto, cole estas [instruções](prompts/INSTRUCOES_CHAT.md) e anexe `promoaudit-skill`, da mesma página. O PromoAudit ainda não está no [diretório de plugins](https://chatgpt.com/plugins); se for aprovado, também poderá ser instalado por lá.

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

**Antigravity, Cursor e modelos locais:** veja [docs/INSTALAR.md](docs/INSTALAR.md), que diz o que foi testado em cada um.

**Só o terminal**, com Python 3.10 ou mais novo e nenhuma dependência:

```bash
pip install git+https://github.com/gokuhayda/promoaudit-ai
promoaudit desafio
```

## Como funciona

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="marca/fluxo-pt-escuro.svg">
  <img src="marca/fluxo-pt-claro.svg" width="100%" alt="Fontes públicas, leitura, cálculo, refutação, relatório e, por último, você decide. Se a refutação acha erro na leitura, volta e refaz.">
</picture>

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

![Medalhas, troféus e figurinhas da PromoAudit Quest](marca/quest/colecao.png)

A [PromoAudit Quest](quest/LEIA.md) tem 18 promoções inventadas, uma [academia de cinco níveis](docs/academia/LEIA.md), uma trilha de enigmas e doze ovos escondidos. Há medalhas, figurinhas, troféus e um certificado que você mesmo emite e qualquer um confere. Descobrir que a promoção estava certa vale o mesmo que achar uma diferença; suspeita não vale ponto.

```bash
promoaudit quest
```

## Participe

Para usar, não precisa de fork. Para contribuir, faça um fork, teste uma ideia em [`lab/`](lab/LEIA.md) e abra um pedido de mudança. As regras estão em [CONTRIBUTING.md](CONTRIBUTING.md). Os limites e o que falta estão em [ROADMAP.md](ROADMAP.md).

Criado e mantido por Éric G. R. Sena ([GitHub](https://github.com/gokuhayda) · [LinkedIn](https://www.linkedin.com/in/eric-arayai)). Código e textos próprios sob licença MIT. Marcas e regulamentos são dos seus donos.

O PromoAudit AI pode cometer erros. Verifique os resultados em fontes oficiais.

<!-- Toda urna precisa girar antes de falar. O programa também: experimente "promoaudit girar". Boa caçada. -->
<!-- OVO-01. Quarenta grupos de mil números, e você tem oito. Uma chance em quantas? promoaudit quest OVO-01 RESPOSTA -->
