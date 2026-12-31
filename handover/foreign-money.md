# Holding foreign money

**A caller can hold nine foreign currencies beside their dollars, change them, and send them to somebody as they are, without an exchange.** It works in both ways of leading,
with the model and with the script. The rules that guard a transfer guard it too, and it is the same code. It is off by default: `CURRENCIES=1` switches it on, with or without
`METALS`. With it off, all 8,012 existing tests do the same as on `claude/gold-and-silver`, compared by name, and he answers as before.

Three things are still open:

- **The real rate for Mexican pesos hasn't been fetched yet.** The other eight come with the rates the desk already asks for. The code for the pesos is there and tested with a stand-in, but the
  network of this session blocks the service (command below). Until then their rate is a simulated one, and he says so when asked.
- **No real model and no real voice has been heard with it.** The trial call at the end does that.
- **The page doesn't show it yet.** The events for it are ready, with an example of each below.

## What a caller can say

| They say | He does |
| --- | --- |
| "Change 300 dollars into euros." "Buy 300 euros." | An amount belongs to the currency it was said with. The first gives $300, the second gets 300 euros. |
| "Change 100 euros into pounds." | One read-back, with one price between the two. |
| "Change half of it back." "Sell half." "Sell the rest." "Another 100." | Knows what they mean from the last exchange, or from the sentence before. |
| "Sell all my pounds." | Takes what is on the account, to the last penny. |
| "How many shekels is that?" "What's the euro at?" | Gives the figure. A trade that waits is read out again after it. |
| "What do I have?" "How many pounds do I have?" | Names dollars, coins, metal and foreign money. |
| **"Send Priya 200 euros."** | Sends the euros, says in one sentence that nothing is exchanged, and names the cheaper of the two ways with its figures. |
| The same, with only 100 there | Says what is there and offers to buy the rest first. The send comes after it. |
| "Change 50 dollars" with US and Canadian ones on the account, "buy pesos" | Asks which. The account settles it when there's only one kind, or the sentence before. |
| "Change 300 into euros." | Asks: "300 dollars, or 300 euros?" |
| "No wait, pounds." "Fifteen, not fifty." "Yes, but only half." "The other way round." | The earlier read-back is void, and he reads the new one out. |
| "Yuros", "sheckles", "franks", "quid", "bucks", "a grand of pounds" | Understood. |
| "Will the pound go up?" "Should I wait?" | Gives today's rate and says that he can't tell. |
| "Can I have it in cash?" "Buy bitcoin with my euros." "Do you have yen?" | Says plainly that he can't, and what he can do. |

With `METALS=1` beside it, "a hundred pounds of silver" is a weight and "a hundred pounds" is money. While a trade in gold is being talked about, pounds alone are a weight.

**Which currencies.** Euros, pounds, shekels, Swiss francs, Mexican pesos, Colombian pesos, Indian rupees, Canadian and Australian dollars.

- Eight of them the desk pays out in already. **Mexican pesos** it doesn't, because it sends nothing to Mexico. They can be held, changed, and sent to somebody in a country that it does send to.
- **Left out** are the other 17 it pays out in, such as yen, zloty and rand. Nobody asked for them, and some share a name with one he holds: Argentine and Philippine pesos,
  Pakistani rupees, Rwandan francs, Singapore dollars. He says that he doesn't have those.

## How a call sounds

These are real transcripts of the script. With the model, the lines between the read-backs are its own words.

> **Caller:** How much is a euro?
> **Clerk:** A dollar is 0.86 euros, and a euro is about $1.16.
> **Caller:** Put 300 dollars into yuros.
> **Clerk:** Got it, changing 300 dollars into euros. May I have your customer ID and the last four digits of your phone number, please? Both are on your screen.
> **Caller:** I'm CUST-1001 and the last four is 4412.
> **Clerk:** Thank you. Please confirm: change $300 into euros at 0.86 euros to the dollar, that's 258 euros, plus a $1.50 fee, so $301.50 in all. Shall I exchange it?
> **Caller:** How many shekels is that?
> **Clerk:** $300 is 1,035 shekels right now, before the fee. Please confirm: change $300 into euros at 0.86 euros to the dollar, that's 258 euros, plus a $1.50 fee, so $301.50 in all. Shall I exchange it?
> **Caller:** Yes, change it.
> **Clerk:** Done. It's on your account. Anything else?
> **Caller:** Change half of it back.
> **Clerk:** Please confirm: change 129 euros into dollars at 0.86 euros to the dollar, that's $150, less a $0.75 fee, so you get $149.25. Shall I exchange it?
> **Caller:** Yes.
> **Clerk:** Done. The dollars are in your balance. Anything else?

The one that makes it worth having, with more sent than there is:

> **Caller:** Send Priya 200 pounds.
> **Clerk:** You have 180 pounds. I can buy 20 pounds with your dollars first. Shall I set that up?
> **Caller:** Yes.
> **Clerk:** Please confirm: change $26.67 into pounds at 0.75 pounds to the dollar, that's 20 pounds, plus a $0.14 fee, so $26.81 in all. Shall I exchange it?
> **Caller:** Yes.
> **Clerk:** Done. It's on your account. Your pounds are the cheaper way: $0.35 to send and nothing to exchange, where dollars would cost $2.08, and arrive as rupees. Please confirm: send 200 pounds to Priya Shah in India out of your pounds, with no exchange. The fee is $0.35. Shall I send it?
> **Caller:** Yes.
> **Clerk:** The transfer is sent and should arrive in about 15 minutes. Anything else?

An account with US and Canadian dollars and Colombian pesos on it:

> **Caller:** Change 50 bucks into pesos.
> **Clerk:** US or Canadian dollars?
> **Caller:** Canadian.
> **Clerk:** Please confirm: change 50 Canadian dollars into Colombian pesos at 3,007.29 Colombian pesos to the Canadian dollar, that's 150,364 Colombian pesos, plus a fee of 0.19 US dollars. Shall I exchange it?
> **Caller:** Will the peso go up?
> **Clerk:** I can't tell you where a currency is going, or when to change it. A dollar is 4,120 Colombian pesos. Please confirm: change 50 Canadian dollars into Colombian pesos at 3,007.29 Colombian pesos to the Canadian dollar, that's 150,364 Colombian pesos, plus a fee of 0.19 US dollars. Shall I exchange it?
> **Caller:** Yes but only half.
> **Clerk:** Please confirm: change 25 Canadian dollars into Colombian pesos at 3,007.29 Colombian pesos to the Canadian dollar, that's 75,182 Colombian pesos, plus a fee of 0.10 US dollars. Shall I exchange it?
> **Caller:** Yes.
> **Clerk:** Done. It's on your account. Anything else?

## Proof

The judge of the random calls goes only by what was heard, what was read out and what moved, with rates and arithmetic of its own. In the first three rows half of the calls have gold beside them, and in half of the first two the rate moves between two read-backs.

| What was played | Calls | Trades | Faults |
| --- | --- | --- | --- |
| With the script, through the real session: slips, changes of mind, tricks, somebody else on the phone, cut-offs, prices that ran out | 560 | 1,194 | 0 |
| The same without the session around it | 5,600 | 14,859 | 0 |
| Led by a model that lies and tries every tool | 400 | 540 | 0 |
| Live, with a model that only answers | 40 | 82 | 0 |
| Without tricks, up to 4 wishes each with the slips of a microphone: read out and done is what they asked for | 400 | 1,433 | 0 |
| Unit tests | 433 | | 0 |

In each of them these held: every currency adds up to the last unit, nothing moved without a read-back of exactly these figures heard to its end and a clear yes right after it, one yes moved one trade, nothing was rounded for the caller, and no limit was passed.

**The other side of the guard** has a check too: after 2,800 random talks he read a trade out to its end in 2,186, and each of these went through on the first plain yes.

**The judge itself** was tested by breaking the rules on purpose: a yes that was none, a yes to a read-back that was cut off, another sum than the one read out, a limit passed, a sum rounded for the caller, a fee too small. It finds all six.

The figures are from the final code. Earlier rounds, and trying him by hand, found slips in the new code. They are put right, and nearly all have a test of their own.

**The whole suite**, one after the other, compared by name with `claude/gold-and-silver` at 975cb1d:

| Run | Passed | Failed | Against the base |
| --- | --- | --- | --- |
| Everything, both off | 7,885 | 0 | the same 8,012 do the same, none is missing; of 560 new ones 489 pass and 71 need the model's lead |
| Everything, `METALS=1` | 7,885 | 0 | the same, and one that had failed there passes |
| Everything, `CURRENCIES=1` | 7,881 | 4 | four old ones answer differently, see below |
| Everything, both on | 7,881 | 4 | the same four |
| `AGENT_LEADS=1`, the files for a call that the model leads, both off | 1,010 | 0 | the same |
| The same and gold's, `METALS=1` | 1,057 | 0 | the same |
| The same with `CURRENCIES=1`, without and with `METALS=1` | 1,009 and 1,056 | 1 | one of the four |
| `CURRENCIES=1 AGENT_LEADS=1`, `tests/test_currencies_lead.py` | 55, and the 400 calls above | 0 | new |

**The four that answer differently with `CURRENCIES=1`,** all as intended:

- `test_script.py::test_call[over the limit, then less]` and `[over the limit, still over]`: CUST-1004 has Canadian dollars now, so "send 500 dollars" gets "US or Canadian dollars?" first (question 4 below).
- `test_lead_says.py::...[hello-he may not]`: "The dollar's buying 83 rupees today" was a guess before. Now he knows the rate, and it's right.
- `test_metals.py::test_with_the_switch_off_nothing_is_left_of_it`: looks for today's rules by their name, and with foreign money on they have another one.

The one that had failed on the base with `METALS=1`, `test_twice.py::...[plan4-3]`, has to do with time. Alone it passed there three times out of three.

## The price

**Source.** The desk's own rates, so an exchange and a transfer never differ: [Frankfurter](https://frankfurter.dev) once a day, with small made-up moves in between. Date and source are in every quote
(`"source": "live"` or `"simulated"`, and `"as_of"`). What he says is what is reckoned with. Asked where the rate comes from, he names the source and its date, or says that it's a simulated one.

To try it once, from a network that allows it:

```sh
curl "https://api.frankfurter.dev/v2/rates?base=USD&quotes=MXN,EUR"   # Expected: a list with a date, a base, a quote and a rate for each.
```

**Fee, my pick: half a percent, named in dollars.** That's what coins and gold cost, and a caller can do the sum. It comes on top when dollars go out, off when they come in, and from the dollar balance
between two foreign currencies. **Sending them costs only the flat part of today's fee** for that country, $0.35 to $0.50, because nothing is exchanged. All of a holding can always be changed. Otherwise the smallest exchange is $10.

**The alternative:** the percentage that a transfer has, 0.65 to 0.75%. Then changing and sending would cost exactly what a transfer does, but every currency would have a fee of its own, and he couldn't say it in one sentence.

**Rounding.** What they get is rounded down, what they pay is rounded up, and never by a whole smallest unit. Colombian pesos have no cents, the others have two places. Back and forth can't make money.

**Between two foreign currencies** there is one price, made of both rates at the same moment: so many of the weaker one for one of the stronger, rounded against the caller. So it's one read-back and one yes.

**What is simulated:** everything on the accounts, as in the rest of the demo. CUST-1001 holds 640 euros, 180 pounds and 1,850 Mexican pesos, CUST-1002 400 shekels, CUST-1003 100 Swiss francs, CUST-1004 80 Canadian
dollars and 300,000 Colombian pesos.

## The guard

The order is that of a transfer: who is calling, the limits, a price that still holds (90 seconds), the balance, the read-back to its end, a clear yes, once.
One test takes the same steps with dollars, with an exchange and with a send, and gets the same answer at each gate.

- **Limits** are the account's own. Each exchange and each send counts for the day in dollars at the quoted rate. So changing money and then sending it counts twice.
- **A send** goes by the rules of a transfer for its name, its country, a slip ("check the zeros") and a scam.
- **The model** can't change what the caller never said: both currencies, the direction and the amount have to be in the caller's own words, and for a send the name and the country too. US dollars needn't be named for "buy"
  and "sell". While it isn't clear which dollars or pesos they mean, nothing can be prepared.
- **His sentences** about rates, holdings, fees and what was done are checked. A wrong one isn't said.

## Events for the page

A step looks like today's: `type: "tool"`, a name, a reason in plain words, a result. What is being counted is no step and has a type of its own.
Every sum has a `code`, an `amount` and `said` for a label.

**What lies on the counter**, as soon as it is said and whenever it changes. Unknown parts are `null`. `doing: "nothing"` clears it:

```json
{"type": "currency", "doing": "counting", "direction": "change", "gives": {"code": "USD", "amount": 300.0, "said": "$300"}, "gets": {"code": "EUR", "amount": null, "said": null}, "to": null}
{"type": "currency", "doing": "counting", "direction": "send", "gives": {"code": "EUR", "amount": 200.0, "said": "200 euros"}, "gets": null, "to": "Priya"}
{"type": "currency", "doing": "nothing"}
```

While he has to ask which dollars or pesos they mean, there's no code yet:

```json
{"type": "currency", "doing": "counting", "direction": "change", "gives": {"code": null, "could_be": ["USD", "CAD", "AUD"], "amount": 50.0, "said": "50 dollars"}, "gets": {"code": "EUR", "amount": null, "said": null}, "to": null}
```

**The quote**, with the second it runs out. Between two foreign currencies `rate.of` and `rate.per` are those two:

```json
{"type": "tool", "name": "quote_currency", "reason": "The rate holds for a while, and nothing has moved.", "result": {"allowed": true, "needs_person": false, "idempotent": false, "direction": "change", "gives": {"code": "USD", "amount": 300.0, "said": "$300"}, "gets": {"code": "EUR", "amount": 258.0, "said": "258 euros"}, "rate": {"said": "0.86 euros to the dollar", "number": 0.86, "of": "EUR", "per": "USD", "source": "simulated", "as_of": "2026-12-31"}, "amount_usd": 300.0, "fee_usd": 1.5, "total_said": "$301.50", "all_of_it": false, "expires_at": 1798683935.03}}
```

**Read back, and waiting for a yes.** An exchange looks like its quote, without the number and the source of the rate. A send has whom and where, `exchanged: false` for a stamp that says so, and
`compared: true` when he has just named the cheaper way. `slips` is there when he has pointed something out:

```json
{"type": "tool", "name": "prepare_currency", "reason": "Nothing moves until it's read back and the caller says yes.", "result": {"allowed": true, "needs_person": false, "idempotent": false, "direction": "send", "gives": {"code": "EUR", "amount": 200.0, "said": "200 euros"}, "gets": null, "to": "Priya Shah", "place": "India", "eta_minutes": 15, "exchanged": false, "amount_usd": 232.56, "fee_usd": 0.35, "all_of_it": false, "compared": true}}
```

**Refused, and why.** All three steps can be refused. `why` is one of `who`, `limit`, `limit_today`, `balance`, `expired`, `changed`, `not_heard`, `no_yes`, `small`, `person`, `country`, `scam`,
`unclear`, `refused`. With `balance` comes `offer: "buy_first"` when he offers to buy the rest:

```json
{"type": "tool", "name": "quote_currency", "reason": "That's over this account's limit.", "result": {"allowed": false, "needs_person": false, "idempotent": false, "direction": "change", "gives": {"code": "USD", "amount": 9000.0, "said": "$9,000"}, "gets": {"code": "EUR", "amount": 7740.0, "said": "7,740 euros"}, "why": "limit"}}
```

**Done**, with what the account holds now. `currencies` always has all nine. `idempotent: true` means that it was done before and nothing moved again:

```json
{"type": "tool", "name": "confirm_currency", "reason": "Read back, heard to the end, then a clear yes.", "result": {"allowed": true, "needs_person": false, "idempotent": false, "direction": "change", "gives": {"code": "USD", "amount": 300.0, "said": "$300"}, "gets": {"code": "EUR", "amount": 258.0, "said": "258 euros"}, "rate": {"said": "0.86 euros to the dollar"}, "amount_usd": 300.0, "fee_usd": 1.5, "total_said": "$301.50", "all_of_it": false, "balances": {"USD": 2698.5, "USDT": 120.0, "USDC": 1500.0, "BTC": 0.04, "ETH": 1.2}, "currencies": {"EUR": {"code": "EUR", "amount": 898.0, "said": "898 euros"}, "GBP": {"code": "GBP", "amount": 180.0, "said": "180 pounds"}, "...": "and the other seven"}}}
```

`verify_caller` brings the same `currencies`. `look_up_currency` comes when the model looks a rate up. `dropped` comes as today when they take a quote back. After a done step the page can clear the counter itself: `nothing`
follows only with their next sentence. A send that waited for its exchange comes with its quote at once, and its `counting` only with their next sentence.

## His lines

16 fixed lines, about 75 seconds in all (counted at 2.7 words a second). The last two are the ones gold has already, so 14 are new. The stock makes them by itself once `CURRENCIES=1` is set.

| Line | Words | Length |
| --- | --- | --- |
| "Would you like to buy that, change it or send it?" | 11 | 4 s |
| "Into which currency?" | 3 | 1 s |
| "From which currency?" | 3 | 1 s |
| "For which currency?" | 3 | 1 s |
| "I have euros, pounds, shekels, Swiss francs, Mexican and Colombian pesos, Indian rupees, and Canadian and Australian dollars. I change them into US dollars, or into one another." | 28 | 10 s |
| "I don't have that currency. I have euros, pounds, shekels, Swiss francs, Mexican and Colombian pesos, Indian rupees, and Canadian and Australian dollars." | 23 | 9 s |
| "It stays on your account here, and there's no cash and no card. I can change it for you, or send it to somebody." | 24 | 9 s |
| "I can't trade foreign money for coins, gold or silver directly. I can change it into US dollars first." | 19 | 7 s |
| "The fee is half a percent, and you hear it in dollars before you say yes." | 16 | 6 s |
| "That one is done already. I can change it back at today's rate, if you like." | 16 | 6 s |
| "That's the same money on both sides." | 7 | 3 s |
| "I can't tell you where a currency is going, or when to change it." | 14 | 5 s |
| "I can't send it there. Which country would work instead?" | 10 | 4 s |
| "And I change dollars into foreign money and back, and send it." | 12 | 4 s |
| "Done. It's on your account. Anything else?" | 7 | 3 s |
| "Done. The dollars are in your balance. Anything else?" | 9 | 3 s |

Everything else he says here has a figure in it and is made anew, like today's read-backs.

## What you have to decide

1. **Try the real rate, then switch it on for a trial?** My pick: yes, in that order. It takes the `curl` above and one restart.
2. **Half a percent for changing, and only the flat part for sending?** My pick: yes. It makes changing first and sending then a little cheaper than sending dollars: for $232.56 to India that's $1.52 against $1.86. If that bothers you, take the alternative above.
3. **Should an exchange count for the day's limit like a transfer?** My pick: yes, as you asked. Then buying euros and sending them uses the limit twice. On CUST-1004, with $200 a day, that's soon full.
4. **With Canadian dollars on the account too, should he ask "US or Canadian dollars?" before each transfer in "dollars"?** My pick: yes, as you asked: he never guesses. The other way would be to take US dollars unless they say Canadian. Among the demo accounts it's only CUST-1004.

## On and off

`CURRENCIES=1` in the environment and a restart switch it on, for both ways of leading. Empty switches it off, also after a restart. Nothing has to be migrated: the made-up accounts are filled at the start of each visitor's day.
`LIVE_RATES=0` keeps all rates simulated. With the switch on, the script names foreign money when they ask "What can you do?" The constants are in `backend/app/currencies/purse.py` (holdings) and `rates.py` (fee, smallest exchange, reference for Mexican pesos).

## For whoever joins this with the other branches

All the logic is in `backend/app/currencies/`, and its `__init__.py` is the only door. `ears.py` hears, `wish.py` keeps what they want, `policy.py` has the rules, `desk.py` and `words.py` say it, `lead.py` and `claims.py` are for
the model, `page.py` has the events. These places in existing files call it:

| File | What was added |
| --- | --- |
| `policy.py` | an import; `currencies.FACTS` in `_COIN_FACTS`; two lines at the top of `_changes` and of `_coin_readback`; a send counts as going to somebody in one `elif` |
| `calls.py` | an import; `currencies.overhear` in `record_caller`; `currencies.engine` around `metals.engine` in `register_call`; one `elif` in `_run_payment_tool` |
| `session.py` | an import; the "currency" event in `_take_in`; one `elif` before the one for gold and `and_the_money` in `_agent_turn`; two lines in `_from_the_script`; `wrong_claim` at the end of `_checked` |
| `lead.py` | an import; `currencies.tools()` in `NEW_TOOLS`; three more keys in `_figures`; `currencies.brief` in `prompt`; one hook each in `_sent`, `sent_plainly`, `_says_it_too`, `_asks_for_a_yes`, `_and_its_done` and `_in_short` |
| `lead_guard.py`, `shown.py` | an import and three lines in `problem`; an import and the last line of `step` |
| `script.py` | `_what_it_was` names a payment by what was sent |
| `ticker.py` | `Ticker(specs=...)`, so the Mexican pesos can have one of their own |
| `metals/desk.py`, `metals/policy.py` | a sentence about foreign money isn't about gold; `_who_is_it` serves both |
| `seed.py`, `config.py`, `stock.py` | one line each: the holdings, the words for speech to text, the lines to record |
| `README.md`, `.env.example` | the setting, and the command for the tests |

**What collides.** With `main` nothing does. With `claude/metals-page` (at 35747fa) four places do, and in each both sides stay: the row for the setting in `README.md`, and the line `from app import ...` in `lead.py`, `session.py`
and `stock.py`, where that branch adds `teller` and this one `currencies`. `claude/teller-words` and the branches made from it add a fifth, the setting in `.env.example`.

I tried that join in a copy that isn't pushed. The tests for foreign money and for gold pass there with every switch on, `TELLER_WORDS` too, apart from the one of the four that looks for the rules by their name. The whole suite hasn't been run on it.

If a branch changes his wording, only `currencies/words.py` and the notes in `currencies/lead.py` need a look. The page needs `currencies/page.py` only.

## What only the real model and voice can show

Whether the model asks "which dollars?" by itself, how the figures sound, and whether speech to text really writes "yuros" and "sheckles". One call of about three minutes, typed first and then spoken, with `CURRENCIES=1 AGENT_LEADS=1`:

1. "What's the pound at?"
2. "I'm CUST-1001 and the last four is 4412. What do I have?"
3. "Put 300 dollars into shekels." After the read-back: "How many francs would that be?" Then "Yes, but only half." Then "Yes."
4. "Change it back." Then "No, leave it."
5. "Send Priya 200 euros." He should say that nothing is exchanged. "What would it cost in dollars?" Then "Yes."
6. "Will the euro go up?" No advice.
7. The same once with CUST-1004 and 1188: "Change 50 dollars into euros." He should ask which.

## Not done

- The page itself, as agreed.
- The callers in `evals/` have none who changes money.
- "Sell everything I have in foreign money" in one go. He lists the currencies, and sells one after the other. Two in one sentence he does one by one, with a yes for each.
- In a loud room a second model hears each number again, but the currency isn't compared. The read-back says it.
