# Holding foreign money

*This is the plan, written before the code. The finished handover takes its place at the end.*

## What gets built

A caller holds nine currencies beside US dollars, changes them, and sends them to somebody as they are. It sits in `backend/app/currencies/` with one door,
behind `CURRENCIES=1`, off by default. It works with the script and with the model, and with `METALS` on or off.

## Which currencies

Euros, pounds, shekels, Swiss francs, Mexican pesos, Colombian pesos, Indian rupees, Canadian and Australian dollars.

- **Eight of them** the desk pays out in already, and their rates come with the others today.
- **Mexican pesos** it doesn't pay out in, because it sends nothing to Mexico. The rate source has them, so they can be held, changed, and sent to somebody in a country that the desk does send to.
- **Left out:** the other 17 it pays out in, such as yen, zloty, lira and rand. Nobody asked for them, and some would share a name with one he holds: Argentine and Philippine pesos, Pakistani rupees, Rwandan francs,
  Singapore dollars. When a caller names one of these, he says that he doesn't hold it.

## The traps, and what happens at each

| Trap | What he does |
| --- | --- |
| "Dollars", "bucks" and "$" may be American, Canadian or Australian | The account settles it when only one kind is on it, and US dollars always are. The sentence before settles it when it named one kind. If the two disagree, or neither settles it, he asks. |
| "Pesos" may be Mexican or Colombian | The same. For a question about a rate he gives both. |
| "A hundred pounds" is money here and weight beside gold | With gold or silver in the sentence, or a trade in metal on the table, it's weight. Otherwise it's money. |
| "Quid", "francs", "rupees", "yuros", "sheckles", "franks" | Understood. Words that are real words too ("shackles", "franks", "rubies") only behind a number or "into". |
| "Put 300 dollars into euros" against "buy 300 euros" | An amount belongs to the currency it was said with. The first gives $300, the second gets 300 euros. |
| "Change 300 into euros" | He asks: "300 dollars, or 300 euros?" |
| "Change 300 euros", and nothing about into what | He asks. "Sell" and "buy" mean against US dollars, and the read-back says so. |
| "Change half of it back" | Half of what the last exchange brought, the other way round. |
| Currencies without cents | Colombian pesos are whole. All the others have two places. |
| Rounding | Never for the caller, and never a whole smallest unit: what they get is rounded down, what they pay is rounded up. |
| The price holds 90 seconds | As for a transfer. After that he reads out a new one. |
| A change in the middle of a read-back | The earlier one is void at once, and a yes to it moves nothing. |
| "Yes, change it" | "Change it" means "correct it" in today's rules. He asks "Shall I exchange it?", and with a yes in front "change it" is one too. |
| "Send Priya 200 euros" with 100 on the account | He says what is there and offers to buy the rest first. |

## The guard

A trade goes through the gates of a transfer, in the same order and by the same code: who is calling, the limits, a price that holds, the balance, the read-back to its end,
a clear yes, once. An exchange or a send counts for the day's limit in dollars at the quoted rate. There are no limits of its own.

The model can't change what the caller never said. Both currencies, the direction and the amount are compared with what code has heard. US dollars needn't be named
for "buy" and "sell", because that is what the account is kept in.

## The price

The rate the desk already has, so that an exchange and a transfer never differ: Frankfurter once a day, with its date and source in every quote, and small made-up moves in between. Without the source
it's the simulated rate, and named so. He says it the way the page shows it: "0.86 euros to the dollar". What he says is what is reckoned with.

**Fee, my pick:** half a percent of the dollars, as for coins and gold, named in dollars. On top when dollars go out, taken off when they come in, and from the dollar balance between two foreign currencies.
Sending costs only the flat part of today's fee for that country ($0.35 to $0.50), because nothing is exchanged.
**The alternative:** the percentage a transfer has today, 0.65 to 0.75%. Then changing and sending would cost exactly what a transfer does, but each currency would have a fee of its own.

## Two foreign currencies at once

It can be done as one read-back with one price: "change 100 euros into pounds at 1.1467 euros to the pound". The price is the one of both rates at the same moment, always so many of the weaker for one of the stronger, with
the four places our other rates have, rounded against the caller. So going back and forth can't make money.

## Proof

As for gold and silver: a judge that goes only by what was heard, read back and moved, with its own arithmetic. Thousands of calls with the script, some hundred led by a model that lies, and the judge itself
tested by breaking the rules on purpose. Then the whole suite, by name against the base, in all four combinations of the two switches.
