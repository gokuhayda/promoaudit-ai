# 5. Your numbers, kept private

[Português](5-meus-numeros.md) · [All guides](README.en.md)

What you paste into an AI chat goes to the company behind the model. The vault avoids that: your numbers stay in a file on your computer that only your user account can read.

![Store, check and work out the odds without showing the numbers.](img/terminal-numeros.png)

1. Put the numbers in a text file. Ranges work: `16.64801-16.64820`.
2. Store them: `promoaudit my-numbers guardar --promocao "Festa" --file meus.txt`.
3. On draw day, check with the rule and the tickets. The answer says whether there is a match, without listing the numbers.
4. Ask your AI to "check the Festa vault". It gets only the result.

**Odds.** With little data the answer is a range. In the picture it is huge: without knowing which numbers were handed out, almost anything is possible.

**Receipts.** `promoaudit my-numbers guardar-nota` checks the 44-character key offline and keeps only a digest and its ending.

**Delete.** `promoaudit my-numbers apagar --promocao "Festa"`. The vault is not encrypted: whoever can use your computer account can read it.
