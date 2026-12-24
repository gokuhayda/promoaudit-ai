# Policies in English

Translation for reading. If the two versions differ, the Portuguese one applies. None has been reviewed by a lawyer.

[Privacy](#privacy) · [Legal notice](#legal-notice) · [Responsible disclosure](#responsible-disclosure) · [Investigator's responsibility](#investigators-responsibility) · [Testing coupon systems](#testing-coupon-systems) · [Where to take a finding](#where-to-take-a-finding)

## Privacy

Portuguese: [PRIVACY_POLICY](PRIVACY_POLICY.md). Covers the plugin, the command line and the portal. Last changed 24 December 2026. Responsible: Éric G. R. Sena, maintainer, through the [project page](https://github.com/gokuhayda/promoaudit-ai).

**The maintainer receives no data: there is no server of ours, account, cookie, telemetry or advertising.**

| Data | Where it stays | For how long |
|---|---|---|
| Public promotions you looked up | `~/.promoaudit`, on your computer | Until you delete it |
| Cases, requests, protocol numbers and drafts you create | `~/.promoaudit/manifestacoes` | Until you delete it |
| Rules and reports | The folder you choose | Until you delete it |
| Lucky numbers you check | In memory only, during the calculation | Not stored |
| Numbers and receipt endings you **ask to keep** in the vault | `~/.promoaudit/cofre`, readable only by your user; not encrypted | Until you delete it |
| Photos, scanned PDFs, audio and video | Read on your computer; the text comes back with taxpayer numbers and phones hidden | No copy is kept unless you ask |
| Challenges and achievements | Your computer or browser | Until you delete it |

The program refuses taxpayer numbers, documents, cards, e-mail addresses, phones and winners' names in text that is about to leave. The address of whoever receives your formal message is kept in the case, because the reply has to be tracked.

What leaves your computer:

- **Public sources**, when you ask for a query. The name, company number or certificate you search appears in the address, and the agency sees your IP, as on any visit.
- **PyPI**, when the local server's dependencies are installed. The optional speech reader downloads a model the first time.
- **Reverse image search:** the program only builds the address; you open it and upload the picture.
- **The company behind your AI** receives the conversation and what the tools return, under its own policy. PromoAudit does not control that. Do not put in the conversation anything you would not give it.

The portal runs entirely in the browser. Whoever hosts the page may log visits. Because the maintainer holds no data about you, there is nothing for them to show, correct or delete: delete `~/.promoaudit` to erase what you have. Anyone who uses results to process other people's data answers for that use under Brazilian Law 13.709/2018. The program is not aimed at children and does not ask for age. Every change shows in the file's public history.

## Legal notice

Portuguese: [LEGAL_DISCLAIMER](LEGAL_DISCLAIMER.md). PromoAudit AI is free software, offered as is, under the [licence](https://github.com/gokuhayda/promoaudit-ai/blob/main/LICENSE). This does not remove rights or duties that the law does not allow to be removed, including the maintainers'.

- Legal information is general. It does not replace a lawyer, a public defender or the consumer agency.
- Each legal rule carries its date and checking status in the register. The law may have changed since.
- The project has no link with public bodies, CAIXA or companies mentioned by users.
- Trademarks belong to their owners and appear only to identify the promotion examined.
- Content that third parties publish using the tool belongs to whoever published it. Corrections about material in this repository can be requested in an issue.

## Responsible disclosure

Portuguese: [RESPONSIBLE_DISCLOSURE_POLICY](RESPONSIBLE_DISCLOSURE_POLICY.md). Results support investigation and calculation. They are not a court decision or an official finding of fraud. Publishing a finding is the decision and responsibility of whoever publishes it, without removing the maintainers' legal duties. No complaint or accusation is published automatically.

| Level of a finding | What it requires |
|---|---|
| 0. No inconsistency within the scope examined | State the scope |
| 1. Insufficient evidence | Say what is missing |
| 2. Missing document | Name the document that was not found |
| 3. Reproducible mathematical difference | Rule, data and a calculation someone else can redo |
| 4. Error proven by document | The document that shows the error |
| 5. Signs of a possible irregularity | More than one independent piece of evidence, and the explanations tested |
| 6. Non-compliance with the rules demonstrated | Minutes and rules on file with checked hashes, another person as reviewer, and the company heard |
| 7. Fraud recognised | A decision by the competent authority |

`classify-finding` applies these requirements. PromoAudit never assigns level 7 by itself.

1. Check, and try to overturn the finding.
2. Ask the company and give it reasonable time, unless someone is at immediate risk.
3. Record the whole reply, or the lack of one.
4. Choose the [channel](#where-to-take-a-finding).
5. If you will publish, read the whole preview. The final text only comes out after you confirm in the application's window or type the code in the terminal. The AI does not confirm for you. An application set up to answer by itself can defeat this, so check. The automatic filters miss new wordings: the reading is yours.

The plugin does not publish, send, file, tag people, organise campaigns against companies or attribute to PromoAudit a conclusion that a crime took place. Made a mistake? Correct it in the same place, with the same prominence, and tell whoever received it.

## Investigator's responsibility

Portuguese: [INVESTIGATOR_RESPONSIBILITY](INVESTIGATOR_RESPONSIBILITY.md). **The conclusion is yours.** The program computes from what you gave it. If the rule was misread, the maths comes out right and the conclusion wrong. Before using a result, confirm:

- [ ] I read the whole document, in the version valid on that date.
- [ ] I copied the numbers a second time.
- [ ] I looked for amendments, corrections and disqualifications.
- [ ] I can say what would overturn my conclusion.
- [ ] I separated fact, calculation and opinion.
- [ ] I declared any interest I have in the case.

Do not expose or confront winners, participants or employees. Remove documents, phones and addresses from pictures. Use public sources or ones you have the right to use: do not break in, impersonate, bypass blocks, or buy using a price error or coupon you found while investigating. Saying that someone committed a crime, with no decision recognising it, can create civil and criminal liability. Describe what the document shows.

## Testing coupon systems

Portuguese: [AUTHORIZED_TESTING_POLICY](AUTHORIZED_TESTING_POLICY.md).

| | |
|---|---|
| **No permission needed** | Reading public offers, rules and coupons. Simulating the rule on your own computer. Applying a known public coupon in the cart, as any customer would |
| **Only with the company's written permission** | Automated, repeated or altered requests. Testing generated codes, per-customer limits, concurrency or reuse. Entering areas that need another account or permission |
| **Never** | Guessing codes. Completing a purchase that exploits the flaw, even to "prove" it. Using personal, employee or leaked coupons. Bypassing CAPTCHA, blocks or limits. Keeping another customer's data |

Permission must say who grants it and with what authority, which systems, what period, request limits, test accounts and data, a contact to stop, and what may be disclosed. Prefer the test environment. Found a flaw by accident? Stop. Note the date, screen and minimal steps, tell the company through its security or support channel (`report-flaw` drafts it) and allow time for a fix. Do not publish steps that let others repeat it while the flaw exists.

## Where to take a finding

Portuguese: [OFFICIAL_REPORTING_POLICY](OFFICIAL_REPORTING_POLICY.md). Not every finding is a complaint. Most start with a question to the company.

| Situation | Start with | Then |
|---|---|---|
| Unclear rule, different calculation, missing document | The promoter | The federal office in charge, through Fala.BR |
| Prize not delivered, offer not honoured | The company, in writing | Consumidor.gov.br, Procon |
| I want a document held by a federal agency | Freedom of information request on Fala.BR | Appeal in the same system |
| Rule broken, with a document | The federal office in charge, through Fala.BR | Public Prosecutor's Office, if many people are affected |
| They asked for money or used a false document | Police and your bank | |
| Personal data exposed | The company's data officer | ANPD, the data protection authority |

`report-channel` and `official-channels` give the addresses and the date they were checked. Channels change: confirm on the official site. The program drafts and stops; the person reads, corrects, signs and sends. Drafts carry facts, dates, sources and the request, never an accusation or third-party data that is not needed. Keep the protocol number and a copy of what you sent.

PromoAudit AI can make mistakes. Check the results against official sources.
