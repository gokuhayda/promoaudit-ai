# What was tested

[Português, with every table](TESTES.md). Version 1.0.0, 24 December 2026. Linux unless a row says otherwise.

| What | Result | Redo it |
|---|---|---|
| Automated tests | 695 pass on Python 3.13 with the extras, on Linux. Without extras 686 run with no failure, about 19 of them skipped for lack of an optional library. **Windows, macOS and Linux pass on GitHub Actions**, with and without extras | `python -m unittest discover -s tests -t .` |
| Calculations against another implementation | 893,750 comparisons, no difference | `python scripts/validar_matematica.py --n 25000 --semente 11` |
| Planted defects (mutation), measured on rc.5 | 3,275 of 3,663 caught (89%) in the older modules; 1,301 of 1,435 (91%) in the new ones | `python scripts/mutacao.py --amostra 100000` |
| Made-up controls | 500 correct ones raised no alarm; 500 with an error were all flagged; 450 without a list all ended with no conclusion | `python -m harness.controles` |
| Website in a real browser | 2,252 checks, 11 pages, 2 languages, no automatic accessibility violation | `python scripts/testar_portal.py --axe ...` |
| Real clients | Claude Code, Codex and Gemini CLI install, connect and uninstall it | `python scripts/testar_clientes.py` |
| Text in photos | Read with Tesseract and RapidOCR, on made-up images | `tests/test_rc5_pessoal_midia.py` |

No false alarm in 500 made-up cases gives an upper limit of 0.8% **for cases like those**. It says nothing about misreading real rules.

**We do not claim that the plugin makes an AI answer better.** In the first study the AI got 118 of 120 right without it and 120 with it, which proves no gain. In the second, the AI alone got every pilot task right and the study stopped, as registered beforehand. PromoAudit is offered for its method, exact calculation and evidence trail.

## Not tested

| Item | Why |
|---|---|
| Claude and ChatGPT apps, Antigravity | They need someone with an account |
| CAIXA's results service | It refused access from the test environment. Ticket counts per draw come from three portals that agree, not from CAIXA |
| Speech in video | The voice model could not be downloaded; tested only with a simulated reader |
| Sending through Gmail or Outlook | Needs the account owner's authorisation |
| Public timestamp network, public Open Badges validator | Not done |
| Screen reader with a person; lawyer's review | Not done |

Versions rc.2 to rc.4 were audited from outside, and defects in the code were fixed and turned into tests. **No outside auditor has seen 1.0.0 yet.**
