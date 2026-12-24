# PromoAudit AI

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="marca/banner-en-escuro.svg">
  <img src="marca/banner-en-claro.svg" width="100%" alt="PromoAudit AI. Discover. Cross-check. Verify. Prize draws, coupons, discounts and prices.">
</picture>

*Question everything. Verify independently.*

**A plugin that gives your AI the method and the calculator to investigate promotions in Brazil.**

The AI you already use does the searching, reading and talking. PromoAudit adds investigation playbooks, exact arithmetic, evidence control and the official complaint channels. There is no server, account or tracking.

**[Open the website and play](https://gokuhayda.github.io/promoaudit-ai/)** · [Português](README.md) · [Install guide](docs/INSTALL.en.md) · [Tutorial](docs/TUTORIAL.md) · [Commands](docs/COMMANDS.en.md) · [What was tested](docs/TESTS.en.md) · [Illustrated guides](docs/guias/README.en.md) · [Academy](docs/academia/README.en.md) · [Quest](quest/README.en.md)

<details open>
<summary>See it run in 33 seconds (collapse to stop the animation)</summary>

![The program redoes a made-up draw, shows numbers that never come up, lists explanations for the gap, blocks an accusation and opens the Quest.](marca/demo/demo-en.gif)

Real recording, made-up promotion; the program prints in Portuguese. Still images: [first audit](docs/guias/4-primeira-auditoria.en.md).
</details>

## Ask things like

| You say | What happens |
|---|---|
| "Did this prize draw follow its rules?" | The AI reads the rule; the engine redoes the maths and compares it with the published number |
| "Check my lucky numbers" | Compares your numbers without storing any |
| "What would have to be true for this number to win?" | Works out the exact condition, lists the competing explanations and the document that settles it |
| "Look into this company's promotions over the last five years" | Queries the official register and shows the history |
| "Is this Black Friday deal real?" | Compares the offer with dated prices from before |
| "Find coupons for this pizza chain" | Looks for public coupons and checks their conditions |
| "Find flaws in this discount" | Simulates the coupon rule without touching the store |
| "Does this video contradict itself?" | Flags the numbers and dates in the transcript and compares them with the terms and the cart |
| "What is the least I need to ask the company?" | Points to the cheapest figure that settles it, often a total, with no list of people |
| "Write to the company and keep track" | Checks the address, shows a preview and goes on only with your approval; then tracks deadline and reply |
| "Where can I complain?" | Points to the right channel and writes a draft, which you send |
| "Build the case file and check it before I submit" | Creates the report, evidence table, charts and a script that redoes the maths; flags missing or duplicate attachments |

## Install

**Claude, on the web and on your phone:** open [claude.ai/plugins](https://claude.ai/plugins), select Add, then **Add marketplace**, type `gokuhayda/promoaudit-ai`, open PromoAudit AI and select **Add**. It then works on your phone, on the same account. If you prefer a file, use Upload plugin with `promoaudit-plugin`, from the [releases page](https://github.com/gokuhayda/promoaudit-ai/releases/latest).

**ChatGPT:** in a project, paste these [instructions](prompts/INSTRUCOES_CHAT.md) (in Portuguese) and attach `promoaudit-skill`, from the same page. PromoAudit is not in the [plugin directory](https://chatgpt.com/plugins) yet; if approved, it can be installed from there too.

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

All three use [uv](https://docs.astral.sh/uv/) to start the local server with pinned dependencies; it fetches Python 3.11 if needed. Without uv, or in Claude on the web and on mobile, the skill runs the same engine with plain Python. For other apps, see the [install guide](docs/INSTALL.en.md), which says what was tested in each.

**Terminal only**, with Python 3.10 or newer and no dependencies:

```bash
pip install git+https://github.com/gokuhayda/promoaudit-ai
promoaudit help
```

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="marca/fluxo-en-escuro.svg">
  <img src="marca/fluxo-en-claro.svg" width="100%" alt="Public sources, reading, maths, refutation, report and, last, you decide. If refutation finds a reading mistake, go back and redo.">
</picture>

The AI can misread, so every decision cites a clause. Code does the maths; it knows no company. Before reporting a difference, the method requires looking for amendments, disqualifications and your own mistakes. One explained problem does not hide another: contradictory dates are reported even when the number is right.

A difference does not prove wrongdoing, and a match does not prove everything went well.

## Before you use a result

- This tool supports investigation and calculation.
- Its results are not court decisions or official findings of fraud.
- Publishing a finding is the decision and responsibility of whoever publishes it, without removing any legal duties the maintainers may have.
- Possible irregularities should be taken to the competent authorities.
- No complaint or accusation is ever published automatically.

Read the [responsible disclosure policy](docs/politicas/POLICIES.en.md#responsible-disclosure) and the [privacy policy](docs/politicas/POLICIES.en.md#privacy).

## Learn by playing

![PromoAudit Quest medals, trophies and stickers](marca/quest/colecao.png)

[PromoAudit Quest](quest/README.en.md) has 18 made-up promotions, a [five-level academy](docs/academia/README.en.md), a riddle trail and twelve hidden eggs. You collect medals, stickers and trophies, and issue your own certificate that anyone can check. Finding that a promotion was right pays as much as finding a difference; suspicion pays nothing.

## Take part

You don't need a fork to use it. To contribute, fork it, try an idea in [`lab/`](lab/LEIA.md) and open a pull request. See [CONTRIBUTING.md](CONTRIBUTING.md) and [ROADMAP.md](ROADMAP.md).

Everything needed to use it is in English. Internal specifications and the program's own messages are in Portuguese, like the source documents. The website works in both languages.

Created and maintained by Éric G. R. Sena ([GitHub](https://github.com/gokuhayda) · [LinkedIn](https://www.linkedin.com/in/eric-arayai)). MIT licence for code and original text.

PromoAudit AI can make mistakes. Check the results against official sources.

<!-- Every drum must spin before it speaks. So must the program: try "promoaudit girar". Happy hunting. -->
<!-- OVO-01. Forty groups of a thousand numbers, and you hold eight. One chance in how many? promoaudit quest OVO-01 ANSWER -->
