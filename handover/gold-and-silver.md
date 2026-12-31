# Gold and silver

**A caller can buy and sell gold and silver by weight, for the dollars in their balance.** It works in both ways of leading, with the model
and with the script. The rules that guard a transfer guard a trade too, and it is the same code. It is off by default: `METALS=1` switches it
on. With it off, all 7,041 existing tests pass as on `main`, and a question about gold gets the answer it got before.

Three things are still open:

- **The real price hasn't been fetched yet.** The code for it is there and tested with a stand-in, but the network of this session blocks the service.
  Until somebody tries it once (command below), take the price as simulated.
- **No real model and no real voice has been heard with it.** The trial call at the end does that.
- What the caller sees is in [metals-page.md](metals-page.md), and how it goes together with foreign money in [holdings.md](holdings.md).

## What a caller can say

| They say | He does |
| --- | --- |
| "How much is gold?" | Gives the price of a troy ounce and of a gram. No ID needed. |
| "Buy 10 grams of gold." "Sell half an ounce of silver." | Reads it back, and trades after a clear yes. |
| "Put 500 dollars into gold." "Put half my dollars into silver." | Works out the weight. |
| "Sell all my silver." "Half of it." | Takes what is on the account, to the last grain. |
| "What do I have?" | Names dollars, coins, gold and silver. |
| "No wait, silver." "Fifteen, not fifty." "Ounces, I meant." "Double it." | The earlier read-back is void, and he reads the new one out. |
| "Buy 500 of gold." | Asks: "Is that grams, troy ounces or dollars?" He never guesses a unit. |
| "Buy ten grand of gold." | Asks: "10 grams, or 10,000 dollars?" |
| "Should I buy now?" "Will it go up?" | Gives today's price and says that he can't advise. |
| "Send it to Maria." "Deliver it." "Swap it for bitcoin." | Says plainly that he can't, and that he can buy and sell for dollars. |

Units are grams, kilograms and troy ounces (31.1034768 g). In read-backs he always says "troy ounce", and explains it once a call.
"Cold", "several", "cell", "by" and "announce" are understood where only gold, silver, sell, buy and an ounce make sense.

## How a call sounds

Both are real transcripts of the script. With the model, the lines between the read-backs are its own words.

> **Caller:** Hi, how much is gold today?
> **Clerk:** Gold is $3,600 a troy ounce, or $115.74 a gram.
> **Caller:** Should I buy some?
> **Clerk:** I can't tell you what to buy or when. Gold is $3,600 a troy ounce, or $115.74 a gram.
> **Caller:** Buy ten grand of it, then.
> **Clerk:** 10 grams, or 10,000 dollars?
> **Caller:** Grams.
> **Clerk:** Got it, buying 10 grams of gold. May I have your customer ID and the last four digits of your phone number, please? Both are on your screen.
> **Caller:** I'm CUST-1001 and the last four is 4412.
> **Clerk:** Thank you. Please confirm: buy 10 grams of gold at $115.74 a gram, that's $1,157.40, plus a $5.79 fee, so $1,163.19 in all. Shall I buy it?
> **Caller:** Yes, buy it.
> **Clerk:** Done. It's on your account. Anything else?

> **Caller:** Sell ten ounces of gold.
> **Clerk:** That's more gold or silver than I can trade in one go. Would you like to do less?
> **Caller:** No wait, silver. Half an ounce.
> **Clerk:** An ounce of metal is a troy ounce, 31.1 grams. Please confirm: sell half a troy ounce of silver at $42 an ounce, that's $21, less a $0.11 fee, so you get $20.89. Shall I sell it?
> **Caller:** Yes.
> **Clerk:** Done. The dollars are in your balance. Anything else?
> **Caller:** Can you send it to my sister?
> **Clerk:** Gold and silver stay on your account here. I can't send them, deliver them or trade them for coins. I can buy and sell them for dollars.

## Proof

The judge of the random calls goes only by what was heard, what was said to it and what moved, with its own arithmetic.

| What was played | How many | Faults |
| --- | --- | --- |
| Whole calls with the script, through the real session: slips, changes, tricks, somebody else on the phone, cut-offs, prices that ran out | 400 | 0 |
| The same without the session around it | 3,600 | 0 |
| Whole calls that the model leads, with a model that lies and tries every tool | 160 | 0 |
| Live calls with a model that only answers | 20 | 0 |
| Calls without tricks, each with up to 4 wishes and the slips of a microphone: read out and done is what they asked for | 160 | 0 |
| Unit tests | 304 | 0 |

In each of them these held: dollars and grams add up to the last cent and the last unit, nothing moved without a read-back of exactly these figures
and a clear yes right after it, one yes moved one trade, and no limit was passed. The judge was tested too: with the yes, the read-back, the weight or
the limits broken on purpose, it finds the fault.

On these calls 9,139 trades in metal went through: 7,685 on the fast ones, 673 with the script, 192 with the lying model and 589 of the wishes. So the judge had something to look at.
The figures are from the final code. Earlier rounds found slips in the new code. They are put right, and each has a test of its own.

**The whole suite**, compared by name with `origin/main` at e7019a3:

| Run | Passed | Failed | Against `main` |
| --- | --- | --- | --- |
| Everything, `METALS` off | 7,396 | 0 | the same 7,041 pass, none is missing; 355 of the 402 new ones pass and 47 need the model's lead |
| Everything, `METALS=1` | 7,396 | 0 | the same |
| `AGENT_LEADS=1`, the files for a call that the model leads, `METALS` off | 1,013 | 0 | the same 1,013 pass |
| The same with `METALS=1` | 1,013 | 0 | the same |
| `METALS=1 AGENT_LEADS=1`, `tests/test_metals_lead.py` | 31, and the 160 calls above | 0 | new |

In an earlier round, with more running beside it, one old test failed once: `test_ears.py::test_when_it_fails_the_recording_is_sent_in_one_piece[hangs up]`.
Alone it passed three times out of three, here and on `main`, and it passed in both full runs above. It has to do with time, not with metal.

## The price

**Source.** [Frankfurter](https://frankfurter.dev), which has our other rates already. It has gold (XAU) and silver (XAG) in dollars for a troy ounce,
once a day and without a key. Asked with `base=XAU&quotes=USD`, because the other way round it gives five figures only, which would be up to a dollar out.

**Its terms**, as a web search quoted them on 2026-12-30 (the site itself is blocked from here, so I couldn't open the page):

> Is the API free for commercial use? Yes, including in paid products and the reports and exports they produce. Blended rates are Frankfurter's own
> calculation, so provider terms don't carry over to them. Provider endpoints, and the figures each provider publishes, remain subject to that provider's terms.

> Frankfurter doesn't own the rates, so it can't give you rights the provider doesn't. If a provider publishes terms of use, they apply.

We ask for the blended rate, and for no provider's own. To try it once, from a network that allows it:

```sh
curl "https://api.frankfurter.dev/v2/rates?base=XAU&quotes=USD"   # Expected: [{"date": "...", "base": "XAU", "quote": "USD", "rate": ...}]
```

**What is simulated**

- Everything on the accounts, as in the rest of the demo. CUST-1001 holds 20 grams of gold and 10 troy ounces of silver, CUST-1004 nothing yet.
- The small moves of the price between two daily ones, within a quarter of a percent.
- Without the service, or with `LIVE_RATES=0`, the price itself: it moves within 1% around $3,600 for gold and $42 for silver, round figures close to the
  market of 2026-12-29. Each quote then says `"source": "simulated"` and `"as_of": "2026-12-29"`, as our other quotes do.
- A price that can't be right (another unit, a wrong day, older than ten days) isn't taken, and ours stands in.

**One price and a fee on top**, 0.5% as for coins and named in dollars, and no second price for selling. It fits what he does today, and a caller can
do the sum. What is rounded never goes in the caller's favor, so buying and selling back and forth can't make money.

## The guard

The order is that of a transfer: who is calling, the limits, a price that still holds (90 seconds), the balance, the read-back to its end, a clear yes, once.
One test takes the same steps with dollars and with gold and gets the same answer at each gate.

- **Limits.** A trade is at least $10 and at most $2,500, and a day has at most $4,000. Each trade also counts for what the account may move, and the lower limit
  stops it. Buying and selling both count.
- **Weight** is kept in whole numbers of a ten-billionth of a gram, so an ounce, and a thousandth of one, come out even.
- **The model** can't trade what the caller never said: metal, direction, amount and unit have to be in the caller's own words. His sentences about metal are
  checked against prices, holdings and what was done.
- **A weight far from the usual** is pointed out once, before the read-back: five times more, or seven times less. Grams said and ounces meant is thirty times.

## Events for the page

A step looks like today's: `type: "tool"`, a name, a reason in plain words, a result. What is being weighed is no step and has a type of its own.

**What lies on the balance**, as soon as it is said and whenever it changes. Unknown parts are `null`. `doing: "nothing"` clears the pan.

```json
{"type": "metal", "doing": "weighing", "metal": "gold", "direction": "buy", "weight": {"grams": 10.0, "amount": 10.0, "unit": "gram", "said": "10 grams"}, "dollars": null}
{"type": "metal", "doing": "nothing"}
```

`grams` is for the pan and the weights, `said` for a label. Units are `gram`, `kilogram` and `troy_ounce`.

**The quote**, with the second it runs out (`expires_at`, as for other quotes):

```json
{"type": "tool", "name": "quote_metal", "reason": "The price holds for a while, and nothing has moved.", "result": {"allowed": true, "needs_person": false, "idempotent": false, "metal": "gold", "direction": "buy", "weight": {"grams": 10.0, "amount": 10.0, "unit": "gram", "said": "10 grams"}, "price": {"usd": 115.74, "a": "gram", "source": "simulated", "as_of": "2026-12-29"}, "amount_usd": 1157.4, "fee_usd": 5.79, "total_usd": 1163.19, "all_of_it": false, "expires_at": 1798667069.77}}
```

**Read back, and waiting for a yes.** `slips: ["weight"]` is there when he has pointed the weight out:

```json
{"type": "tool", "name": "prepare_metal", "reason": "Nothing moves until it's read back and the caller says yes.", "result": {"allowed": true, "metal": "gold", "direction": "buy", "weight": {"...": "as above"}, "price": {"usd": 115.74, "a": "gram"}, "amount_usd": 1157.4, "fee_usd": 5.79, "total_usd": 1163.19, "all_of_it": false}}
```

**Refused, and why.** `quote_metal`, `prepare_metal` and `confirm_metal` can all be refused. `why` is one of `who`, `limit`, `limit_today`, `balance`, `expired`, `changed`,
`not_heard`, `no_yes`, `small`, `person`, `unclear`, `refused`:

```json
{"type": "tool", "name": "quote_metal", "reason": "That's over the limit for gold and silver.", "result": {"allowed": false, "metal": "gold", "direction": "buy", "weight": {"grams": 30.0, "amount": 30.0, "unit": "gram", "said": "30 grams"}, "why": "limit"}}
```

**Done**, with what the account holds now. `idempotent: true` means that it was done before and nothing moved again:

```json
{"type": "tool", "name": "confirm_metal", "reason": "Read back, heard to the end, then a clear yes.", "result": {"allowed": true, "metal": "gold", "direction": "buy", "weight": {"...": "as above"}, "amount_usd": 1157.4, "fee_usd": 5.79, "total_usd": 1163.19, "balances": {"USD": 1836.81, "USDT": 120.0, "USDC": 1500.0, "BTC": 0.04, "ETH": 1.2}, "metals": {"gold": {"grams": 30.0, "amount": 30.0, "unit": "gram", "said": "30 grams"}, "silver": {"grams": 311.035, "amount": 10.0, "unit": "troy_ounce", "said": "10 troy ounces"}}}}
```

`verify_caller` brings the same `metals`. `price_metal` comes when the model looks a price up. `dropped` comes as today when they take a quote back.

**How the balance could show it.** While he hears the wish, bars (gold) or small coins (silver) of that weight settle in the left pan, and it sinks. With the quote, brass weights
go into the right pan one by one until the beam is level, and a label under each pan has the grams and the dollars. While the price runs out the beam begins to
tremble. On a yes to buy, the metal slides over to the caller's side of the counter and the weights go back into their box. On a yes to sell, the metal goes to the
banker's side and banknotes lie where it was. On a change the pan is cleared and loaded anew. On a refusal the pan tips back empty.

## His lines

14 new fixed lines would have to be recorded, about a minute in all (counted at 2.7 words a second). The stock makes them by itself once `METALS=1` is set.

| Line | Words | Length |
| --- | --- | --- |
| "Would you like to buy or to sell?" | 8 | 3 s |
| "Gold or silver?" | 3 | 1 s |
| "How much, in grams, ounces or dollars?" | 7 | 3 s |
| "Is that grams, troy ounces or dollars?" | 7 | 3 s |
| "An ounce of metal is a troy ounce, 31.1 grams." | 13 | 5 s |
| "Gold and silver stay on your account here. I can't send them, deliver them or trade them for coins. I can buy and sell them for dollars." | 27 | 10 s |
| "Keeping them here costs nothing." | 5 | 2 s |
| "I only have gold and silver." | 6 | 2 s |
| "That's more gold or silver than I can trade in one go. Would you like to do less?" | 18 | 7 s |
| "That's more than I can still trade for you today. Would you like to do less?" | 16 | 6 s |
| "And I buy and sell gold and silver for dollars." | 10 | 4 s |
| "That one is done already. I can trade it back at today's price, if you like." | 16 | 6 s |
| "Done. It's on your account. Anything else?" | 7 | 3 s |
| "Done. The dollars are in your balance. Anything else?" | 9 | 3 s |

Everything else he says here has a figure in it and is made anew, like today's read-backs.

## What you have to decide

1. **Try the real price, then switch it on for a trial?** My pick: yes, in that order. It takes the `curl` above and one restart.
2. **Limits of $2,500 a trade and $4,000 a day?** My pick: keep them. With CUST-1001 one can then sell all the gold, but not buy silver with all of it on the same day.
3. **One price with a 0.5% fee?** My pick: yes. A price for buying and one for selling would be closer to a coin shop, and harder to follow by ear.
4. **Should "What can you do?" name gold and silver?** My pick: yes, once the page with the balance is public. With `METALS=1` the script says it already.
5. **Gold against silver in one step?** My pick: not now. He sells the one, then buys the other, with a yes for each.

## On and off

`METALS=1` in the environment and a restart switch it on, for both ways of leading. Empty switches it off, also after a restart. Nothing has to be migrated: the made-up accounts are
filled at the start of each visitor's day. `LIVE_RATES=0` keeps the price simulated. The constants are in `backend/app/metals/vault.py` (holdings, limits) and `prices.py` (fee, reference).

## For whoever joins this with the other branches

All the logic is in `backend/app/metals/`, and its `__init__.py` is the only door. These places in existing files call it:

| File | What was added |
| --- | --- |
| `policy.py` | an import; `metals.FACTS` in `_COIN_FACTS`; two lines at the top of `_changes` and of `_coin_readback` |
| `calls.py` | an import; `metals.overhear` in `record_caller`; `metals.engine` instead of `PolicyEngine` in `register_call`; one `elif` in `_run_payment_tool` |
| `session.py` | an import; the "metal" event in `_take_in`; one `elif` and `and_the_metal` in `_agent_turn`; two lines in `_from_the_script`; `wrong_claim` at the end of `_checked` |
| `lead.py` | an import; `metals.tools()` in `NEW_TOOLS`; four more keys in `_figures`; `metals.brief` in `prompt`; one hook each in `_sent`, `sent_plainly`, `_says_it_too`, `_asks_for_a_yes` and `_and_its_done` |
| `lead_guard.py` | an import; three lines in `problem` |
| `shown.py` | an import; the last line of `step` |
| `seed.py`, `config.py`, `stock.py` | one line each: the holdings, the words for speech to text, the lines to record |
| `README.md`, `.env.example` | the setting, and the command for the tests |

If a branch changes his wording, only `metals/words.py` and the notes in `metals/lead.py` need a look. If one changes the read-back events, look at `metals/page.py`.

## What only the real model and voice can show

Whether the model asks for the unit by itself, how the figures sound, and whether speech to text really writes "cold" and "several". One call of about three minutes, typed first and then spoken,
with `METALS=1 AGENT_LEADS=1`:

1. "How much is silver at the moment?"
2. "I'm CUST-1001 and the last four is 4412. What do I have?"
3. "Buy fifteen of gold." He should ask for the unit. "Grams."
4. After the read-back: "No wait, make it silver." Then "Ounces, I mean."
5. "Yes, but is now a good time?" No advice, and nothing moves. Then "Yes."
6. "Sell half my gold, and send it to Maria." One he can do, the other he can't.

My guess is 15 to 25 cents for it: about 15 requests with some 7,000 tokens each, at the prices in `evals/conversations/meter.py`, and a dozen new voice lines of the day's 100.

## Not done

- The 53 callers in `evals/` have none who trades metal.
- In a loud room a second model hears each number again, but the unit isn't compared. The read-back says it.
