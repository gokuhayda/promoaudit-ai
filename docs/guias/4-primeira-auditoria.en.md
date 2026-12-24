# 4. Your first audit

[Português](4-primeira-auditoria.md) · [All guides](README.en.md)

Ten minutes, with a made-up promotion.

## The rule

> There are 30 series, 00 to 29. The series takes the tens digit of the 1st and 2nd prizes; above 29, subtract 30 until it fits. The coupon takes the last digit of all five prizes, in order.

Tickets: 042046, 006564, 053708, 018061 and 000530. The store published 16.64902.

## On the portal

Open **Prize draw** and press **Fill in a made-up example**.

![The page shows reference number 16.64810 and says the gap can be normal.](img/portal-sorteio-en.png)

## In the terminal

![The program works out 16.64810 and answers REQUIRES_CLARIFICATION.](img/terminal-auditoria.png)

## How to read it

1. **16.64810 is the reference**, the number the maths gives.
2. **16.64902 was published.** Different does not mean wrong: perhaps nobody held 16.64810.
3. **REQUIRES_CLARIFICATION** means a document is missing. The draw record, or the total of numbers handed out, settles it.
4. **Ticket count** shows whether the size of the draw creates numbers that never come up.

## Next

1. Copy the tickets again, with the zeros.
2. Look for amendments and corrections.
3. Ask the company: `promoaudit esclarecimento --fatos "what you saw"`.
4. Only then decide whether to go to a public body. You are the one who sends it.
