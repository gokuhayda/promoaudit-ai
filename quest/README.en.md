# PromoAudit Quest

[Português](LEIA.md) · [Spoiler policy](SPOILER.md) · [From fork to discovery](FORK.md)

A game about reading rules, doing the maths, doubting and refuting yourself. Every company is made up. Play in the terminal, on the portal or inside your AI. Puzzle texts are in Portuguese.

```bash
promoaudit quest                        # your progress
promoaudit challenge                    # 18 made-up promotions
promoaudit learn 1                      # academy, levels 1 to 5
promoaudit quest OVO-01 ANSWER          # hidden eggs
promoaudit quest hint OVO-01 --level 2  # three hints per egg
```

A solved challenge is worth 100 points whatever the right outcome is: confirming that a promotion was fine pays as much as finding a difference. An academy level is worth 100, a trail step or an egg 50. Suspicion, complaints and number of messages are worth nothing.

There are five levels, 12 medals, 15 stickers, five trophies, five hidden achievements and twelve eggs. No egg uses the network, changes a calculation, talks to AI agents, hints at a real promotion or ends up in a report you hand to someone.

**Certificates are self-issued.** `promoaudit quest certificate --participant "Name" --output c.svg` writes an Open Badges 3.0 credential signed on your computer. The signature shows the file has not changed. It is not third-party certification, and whoever controls the computer can fake the progress behind it.

The wall is voluntary: see [submissions/hall](../submissions/hall/LEIA.md).
