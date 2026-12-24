# What was tested

[Português, with every table](TESTES.md). Version 1.0.0, 24 December 2026. Linux unless a row says otherwise.

| What | Result | Redo it |
|---|---|---|
| Automated tests | 726 run without failure on Linux, Python 3.10 to 3.14. The count includes tests that need Hypothesis, OpenTimestamps, FFmpeg and a photo reader; whatever is missing is skipped, without failing. `uv run` passes too. **Windows, macOS and Linux pass on GitHub Actions**, with and without extras | `python -m unittest discover -s tests -t .` |
| Calculations against another implementation | 893,750 comparisons, no difference | `python scripts/validar_matematica.py --n 25000 --semente 11` |
| Planted defects (mutation), measured on rc.5 | 3,275 of 3,663 caught (89%) in the older modules; 1,301 of 1,435 (91%) in the new ones | `python scripts/mutacao.py --amostra 100000` |
| The same **without** stored answers, on 1.0.0 | A harder measure. Inference 217 of 235 (92%); laboratory 243 of 299 (81%); eight older modules, sampled, 920 of 1,200 (77%), worst in language (69%); Quest 90 of 99; screen patterns 48 of 94 (51%) | `python scripts/mutacao.py --sem-guardados --modulos ...` |
| Made-up controls | 500 correct ones raised no alarm; 500 with an error were all flagged; 450 without a list all ended with no conclusion | `python -m harness.controles` |
| Website in a real browser | 2,256 checks, 11 pages, 2 languages, no automatic accessibility violation | `python scripts/testar_portal.py --axe ...` |
| Claude Opus 5.6 with the plugin installed on the account, Python 3.13.18. **Logged**: commands, output and exit codes | 6 of 6 requests met the criteria on 24 December 2026. The engine ran and the plugin's 91 files were unchanged. **Caveats:** the model had already read the right answers; all in one conversation; skills were called by name; the MCP server was not available there; phone not checked. Two negative results: `economizar` refused the script's made-up coupons because it needs each one's public page (`simular-checkout` gave the right total), and `calibrar` did not flag "fraudou" (the sharing check blocked it) | [script](HOMOLOGAR.md) |
| ChatGPT Plus, GPT-6.2, Python 3.13.5. **Reported only**, no command log | Run by the maintainer on 24 December 2026: 6 of 6 requests right, with the engine running in both that need arithmetic. **Caveats:** all in one conversation; whether project instructions persist was not checked; the engine ran from the attached package, not from a native install | [script](HOMOLOGAR.md) |
| Real clients | Claude Code, Codex and Gemini CLI install, connect and uninstall it | `python scripts/testar_clientes.py` |
| Speech transcription, **experimental** | One measurement with the default model: ten sentences read by people in Portuguese (FLEURS, 2 min 18 s), 25 errors in 260 words, about 10%, mostly names and rare words. On a robot voice it got almost everything wrong | `promoaudit midia fala` |
| Text in photos | Read with Tesseract and RapidOCR, on made-up images | `tests/test_rc5_pessoal_midia.py` |

No false alarm in 500 made-up cases gives an upper limit of 0.8% **for cases like those**. It says nothing about misreading real rules.

**We do not claim that the plugin makes an AI answer better.** In the first study the AI got 118 of 120 right without it and 120 with it, which proves no gain. In the second, the AI alone got every pilot task right and the study stopped, as registered beforehand. PromoAudit is offered for its method, exact calculation and evidence trail.

## Not tested

| Item | Why |
|---|---|
| Claude on a phone; Claude's answers without having seen the right ones; MCP server inside chat apps | Outside the test above |
| Antigravity | Needs someone with the app |
| ChatGPT in separate conversations, with project instructions or with the plugin installed | Outside the test above |
| CAIXA's results service | It refused access from here and from the auditor. Ticket counts match CAIXA's official table as a search engine had stored it; the page itself did not open |
| Speech over music or noise, several voices, prices said quickly | Only clean reading, and few sentences. Listen before quoting |
| Sending through Gmail or Outlook | Needs the account owner's authorisation |
| Public timestamp network | Not done |
| An Open Badges validator site | Checked against the official schema, not on a site |
| Screen reader with a person; lawyer's review | Not done |

Versions rc.2 to rc.4 and the 1.0.0 candidate were audited from outside. The last audit found no calculation error, seven defects that blocked publication and nine common ones. All sixteen were fixed and turned into tests; the outside auditor **confirmed every one of them** on commit `6e90ada`, on 24 December 2026, and found no new blocking defect. It did not run Windows, macOS or the apps.
