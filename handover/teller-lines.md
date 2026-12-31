# Every fixed line he says

Written by `python tools/teller_lines.py --table`, so change the words in `backend/app/teller.py` and not here. "Now" is what he says without the
setting, and "as the teller says it" what he says with `TELLER_WORDS=1`. "Stays" means that the line is right for a teller as it is, or guards the money.

330 lines: 95 get new words, and 235 stay, 117 of them because they guard the money.

**G** guards the money, and stays word for word: the question for a clear yes, a refusal, a limit, or what leads into a read-back.
**R** is recorded, by itself or as part of a longer line. **A** to **Q** are near doubles, and [the list below](#near-doubles) says what one recording would cost.

What isn't here has a name, a figure or a country of the call in it, so it can't be recorded: every read-back, every price, "Thank you, Maria", "Got it, 250 dollars to Panama".
When the model leads, most of what he says is its own words. The lines without an R are said by the script, and a caller hears them only when the model is away.

## Hello

| Now | When | Words | As the teller says it | Words | |
| --- | --- | --: | --- | --: | --- |
| Corridor, hello. I've read the fine print, so you don't have to. What can I do for you? | at the start, when the model leads | 18 | Hello, this is Corridor. What can I do for you? | 10 | R |
| Payments desk. I've read the fine print, so you don't have to. Who's calling? | at the start, when the rules lead | 14 | Hello, Corridor payments desk. Who's calling, please? | 7 |  |
| Who's calling? | again, when a hello is all they have said | 2 | Who's calling, please? | 3 |  |
| This is the Corridor payments desk. | they ask whom they've reached | 6 | stays |  |  |
| I'm an AI clerk in a demo, and the money is simulated. | asked who or what he is | 12 | I'm an AI teller in a demo, and the money is simulated. | 12 |  |

## In place of silence

| Now | When | Words | As the teller says it | Words | |
| --- | --- | --: | --- | --: | --- |
| Hmm, one second. | his answer takes longer than 3 seconds | 3 | One moment. | 2 | R A |
| Bear with me a moment. | the same, each in its turn | 5 | stays |  | R |
| Hold on, let me think. | the same | 5 | Let me just see. | 4 | R |
| Just a moment. | the same | 3 | stays |  | R B |
| Right, one moment. | the same | 3 | stays |  | R B |
| One second. | the same | 2 | stays |  | R A |
| Give me a second with this. | the same | 6 | I won't be a moment. | 5 | R |
| Still with you, one moment. | the same | 5 | stays |  | R |
| Still there? | nobody has said anything for a while | 2 | Are you still there? | 4 | C |
| Are you still with me? | the same, the other time | 5 | stays |  | C |

## When something is lost

| Now | When | Words | As the teller says it | Words | |
| --- | --- | --: | --- | --: | --- |
| Sorry, I lost my thread for a second there. Say that again for me? | the model's answer never came | 14 | I'm so sorry, I lost my thread for a moment. Could you say that again, please? | 16 | R |
| I got tangled up in my own fine print there. Ask me that once more? | nothing of two answers in a row could be said | 15 | I'm sorry, I got into a muddle there. Could you ask me that once more, please? | 16 | R |
| My voice is stuck just now. It's on your screen. | his voice doesn't come, and the words are on the screen | 10 | I'm afraid my voice has gone for a moment. It's on your screen. | 13 | R D |
| Still no voice for that one. Please read it on your screen. | the same, the next time | 12 | I'm sorry, I've no voice for that one either. Please read it on your screen. | 15 | R D |
| Let me stick to what I can check. What would you like to do next? | what he was about to say wasn't true | 15 | I'd better keep to what I can check. What would you like to do next? | 15 | R |
| I didn't catch that. Say it once more? | no words, or none he could make out | 8 | I'm sorry, I didn't catch that. Could you say it once more, please? | 13 | R |
| I can't hear you well just now. Type it, and I'll carry on. | speech to text is down | 13 | I'm afraid I can't hear you very well just now. Please type it, and I'll carry on. | 17 | R |
| It's loud where you are. Come closer to the microphone and say it once more, or type it to me. | no words, and it's loud there | 20 | It's rather noisy where you are. Please come closer to the microphone and say it again, or type it to me. | 21 | R |
| The noise got into that number. Say it once more, or type it to me. | it's loud, and a number was heard in two ways | 15 | I'm afraid the noise got into that number. Please say it once more, or type it to me. | 18 |  |
| I still can't make it out. Type it to me, and I'll carry on. | the second time in a row that he can't make it out | 14 | I'm sorry, I still can't make it out. Please type it to me, and I'll carry on. | 17 | R |
| I'm sorry, I didn't quite follow. | he heard it, and doesn't know what they mean | 6 | stays |  |  |
| I'm still not with you, sorry. | the same, the next time | 6 | I'm so sorry, I'm still not with you. | 8 |  |
| That's a lot at once. Could you give me the short version, please? | more than 500 letters at once | 13 | That was rather a lot at once. Could you give me the short version, please? | 15 |  |
| I'm sorry, I only speak English. | another language | 6 | stays |  | R |
| That one I can't answer from here. | a question he has no answer to | 7 | I'm afraid I can't answer that one from here. | 9 |  |

## Who is calling

| Now | When | Words | As the teller says it | Words | |
| --- | --- | --: | --- | --: | --- |
| May I have your customer ID and the last four digits of your phone number, please? | he needs to know who it is | 16 | May I take your customer ID and the last four digits of your phone number, please? | 16 | R |
| Both are on your screen. | right after it | 5 | You'll find both on your screen. | 6 | R |
| I'll need those two numbers before we go on: your customer ID, and the last four digits of your phone number. | they said something else instead | 21 | stays |  |  |
| Whenever you're ready: your customer ID, and the last four digits of your phone number. | they only said okay | 15 | stays |  |  |
| And your customer ID, please? | the four digits are there, the ID isn't | 5 | stays |  | R |
| Now I only need your customer ID. | the same, the second time | 7 | I only need your customer ID now, please. | 8 |  |
| And the last four digits of your phone number, please? | the ID is there, the four digits aren't | 10 | stays |  | R |
| Now I only need the last four digits of your phone number. | the same, the second time | 12 | I only need the last four digits of your phone number now, please. | 13 |  |
| I'm sorry, those don't match what I have. Could you give me both again, please? | the two numbers don't match | 15 | stays |  | G R |
| Those don't match either, I'm sorry. Could you read me both from your screen, please? | they don't match the second time | 15 | stays |  | G R |
| I can't say which of the two it was. Could you give me both again, please? | they ask which of the two was wrong | 16 | stays |  | G |
| I'm sorry, I couldn't check who you are, so a person has to take it from here. | three tries didn't match | 17 | stays |  | G |
| It does take a person from here, I'm sorry. | the same, said again | 9 | stays |  | G |
| The two numbers didn't match three times, and I don't open anything on a guess. Shall I hand you over? | they ask why | 20 | stays |  | G |
| I'm sorry, three tries didn't match, so a person has to take it from here. | at the third try | 15 | stays |  | G |
| I can only tell you that once I know who you are. What's your customer ID, and the last four digits of your phone? | the model has no answer that may be said, and it takes an account | 24 | stays |  | G J |
| I can only do that once I know who you are. What's your customer ID, and the last four digits of your phone? | the same, when they want something done | 23 | stays |  | G J |
| Limits go by customer, so I need to know who you are first. | they ask about limits before the ID | 13 | stays |  | G R |
| I can tell you that once I know who you are. | they ask about an account before the ID | 11 | stays |  | G |
| I can look that up once I know who you are. | a past payment, before the ID | 11 | stays |  | G |
| Then I need to check who you are first. | somebody else has the phone | 9 | stays |  | G |
| To go ahead, I need to know who you are. | after a price, before the ID | 10 | stays |  | G |
| I'll need to know who you are first. | a coin, before the ID | 8 | stays |  | G |
| I can only open the account you've shown is yours. | they ask about another account | 10 | stays |  | G |
| I'm sorry, I can only do this with the person whose account it is. | somebody calls for the person whose account it is | 14 | stays |  | G |
| They have to be on the line themselves, I'm sorry. Is there anything I can do for you? | the same, the second time | 18 | stays |  | G |
| It's how I make sure that nobody but you can send your money, so I do need both. | they ask why he needs both | 18 | stays |  | G |
| A name alone won't do, I'm sorry. It takes those two numbers. | they give a name instead | 12 | stays |  | G |
| Only two numbers. | how much does he need? | 3 | Just the two numbers. | 4 |  |
| Only the last four of the phone, and the customer ID. | the whole phone number? | 11 | stays |  |  |
| You've shown me all I need. | is anything else needed? | 6 | stays |  |  |
| Not to worry, both numbers are on your screen, and the customer ID starts with CUST. Could you read them to me? | they don't know the numbers | 22 | stays |  |  |
| Not to worry, it's on your screen. | they don't know where to find it | 7 | stays |  |  |
| They're written on this page, so I can wait until you have it in front of you. | they can't see the screen just now | 17 | stays |  |  |
| They're written on this page, so your screen reader has them. Take your time. | they use a screen reader | 14 | stays |  |  |
| I can't see it from here, so I do need you to tell me. | he should look it up himself | 14 | I can't see it from here, so I'm afraid I do need you to tell me. | 16 |  |
| Not that one. It's the customer ID I need, and it starts with CUST. | they give another number | 14 | I'm afraid it isn't that one. It's the customer ID I need, and it starts with CUST. | 17 |  |
| You can type them instead, if you like. | they don't want to say the numbers aloud | 8 | stays |  |  |
| Then please don't look now. Call again once you've parked, and we'll sort it out then. | they're driving | 16 | Then please don't look now. Ring again once you've parked, and we'll sort it out then. | 16 |  |
| I do need those two numbers, so it has to wait until you've parked. | they're driving, and go on | 14 | stays |  | G |
| Got those already. | the button for the two numbers was tapped again | 3 | Thank you, I have those already. | 6 |  |

## What they want

| Now | When | Words | As the teller says it | Words | |
| --- | --- | --: | --- | --: | --- |
| What would you like to do? | he knows who it is, and nothing is open | 6 | How can I help? | 4 | R O |
| Would you like to send money, swap coins, or look up a payment? | it isn't clear what they want | 13 | stays |  |  |
| Is it about sending money, swapping coins, or looking up a payment? | the same, the second time | 12 | stays |  |  |
| I can send money, send or swap coins, or look up a payment. | what can he do? | 13 | stays |  |  |
| We send to Panama, Colombia, Nigeria, India, Argentina, Australia, Bhutan, Brazil and Canada. We also send to France, Georgia, Germany, Indonesia, Israel, Japan, Pakistan, Philippines and Poland. We also send to Rwanda, Singapore, South Africa, South Korea, Switzerland, Turkey, Ukraine, United Kingdom and Vietnam. | which countries are there? | 44 | stays |  |  |
| Which one is yours going to? | after it | 6 | stays |  |  |
| I can help with that. | they need help with something he does | 5 | stays |  |  |
| Go ahead, I'm listening. | they broke off in the middle | 4 | Please go ahead, I'm listening. | 5 |  |
| Which country are you sending the money to? | the country is missing, and code asks | 8 | stays |  | R F |
| Which country is it going to? | the country is missing, and the script asks | 6 | Which country is it going to, please? | 7 | R F |
| Which country should I send it to? | the same, the second time | 7 | stays |  | F |
| And which country is that? | a town, or "abroad" | 5 | stays |  |  |
| How much would you like to send, in US dollars? | the amount is missing | 10 | stays |  | R |
| What amount shall I put down, in US dollars? | the same, the second time | 9 | stays |  |  |
| I need the exact amount. | "a couple of hundred" | 5 | I need the exact amount, please. | 6 |  |
| It has to be more than zero. | nothing, or less than nothing | 7 | stays |  |  |
| I work in US dollars. | they name another currency | 5 | stays |  | K |
| I take it in US dollars, and it's paid out in their own money. | they ask which money it arrives in | 14 | stays |  |  |
| Who is it going to? Their first and last name, please. | the name is missing | 11 | Who is it going to? Their first name and surname, please. | 11 | R |
| I need the first and last name of the person it's for. | the same, the second time | 12 | I need the first name and surname of the person it's for, please. | 13 |  |
| I need the name of a person. | it isn't a name that a transfer can go to | 7 | stays |  |  |
| And their first name? | after "Mr Shah" | 4 | And their first name, please? | 5 |  |
| And their last name? | there's only a first name | 4 | And their surname, please? | 4 | R |
| What's their last name? | the same, the second time | 4 | What is their surname, please? | 5 |  |
| Their full name, please, the way it's written on their ID. | "my sister" | 11 | Their full name, please, as it's written on their ID. | 10 |  |
| For a transfer in dollars I need the whole name from you, saved or not. | they only want to give a first name | 15 | For a transfer in dollars I need the full name from you, saved or not. | 15 |  |
| Then I need its full name, please. | it goes to a company | 7 | stays |  |  |
| Then it's your own first and last name I need. | it goes to themselves | 10 | Then it's your own first name and surname I need. | 10 |  |
| Of course. Tell me that one again: how much, to which country, and who it's for. | they want one more | 16 | Of course. Please tell me that one again: how much, to which country, and who it's for. | 17 |  |
| I can't see your last one from here, so please tell me again. | the same as last time | 13 | stays |  |  |
| One transfer at a time, please. | two transfers at once | 6 | stays |  |  |
| One transfer at a time, so this one first. | two at once, at the read-back | 9 | stays |  |  |
| Where is the first one going, and how much? | after it | 9 | Where is the first one going, and how much is it? | 11 |  |
| What should I change: the amount, the country, or the name? | they want to change something | 11 | What would you like me to change: the amount, the country, or the name? | 14 |  |
| What should I change: the amount, the coin, or who it's for? | the same, for a coin | 12 | What would you like me to change: the amount, the coin, or who it's for? | 15 |  |
| What should I change: the amount, or the coin? | the same, for a swap | 9 | What would you like me to change: the amount, or the coin? | 12 |  |
| That's what I have. | they say the name once more | 4 | stays |  |  |
| The fee and the time depend on it. | why the country? | 8 | stays |  |  |
| The fee depends on it. | why the amount? | 5 | stays |  |  |
| So that it reaches the right person, and nobody else. | why the name? | 10 | stays |  |  |
| I can't skip the steps, but they're short. | they're in a hurry, before there's a price | 8 | stays |  | G |
| Take your time, I'm not going anywhere. | they need a moment, before there's a price | 7 | Take your time, there's no hurry at all. | 8 | L |
| That depends on the country and the amount. | what does it cost, before anything is known | 8 | stays |  |  |
| That depends on the amount. | the same, when only the amount is missing | 5 | stays |  |  |
| You'll have the rate as soon as I know the amount. | they ask for the rate first | 11 | stays |  |  |
| The fee comes from our price list, by country and amount. | they ask where the fee comes from | 11 | stays |  |  |
| The rate is one to one. | what is the rate, for balboas | 6 | stays |  |  |
| That quote ran out, so here's a fresh one. | the price ran out, and he looks it up again | 9 | That quote has run out, so here's a fresh one. | 10 |  |
| Shall I go on? | it can't come from the bank, but from the balance | 4 | stays |  | G |
| Shall I go on with the transfer? | after he has looked something up, while a transfer waits | 7 | stays |  | G |
| It won't fit from the balance, but it will from your bank, by ACH. | the balance is short, said again | 14 | stays |  |  |
| It takes that one first, or a smaller amount. | the coin is short, said again | 9 | stays |  |  |
| That's another payment, so this one first. | they ask about another payment in between | 7 | That's a different payment, so let's finish this one first. | 10 |  |
| Tell me how much, to which country, and who it's for. I read everything back first, and it moves only after your clear yes. | how does it work? | 24 | stays |  | G |
| Tell me which coin and how much. I read it out with the fee, and it happens only after your clear yes. | how does it work with coins? | 22 | stays |  | G |
| Each time, I compare the ways to send it and pick the most reliable. You don't have to study anything. | how does he choose the way? | 20 | stays |  |  |
| Show me who you are, then hear it all read back. It moves only after your clear yes. | what are the rules? | 18 | stays |  | G |
| Transfers are paid from a balance here, or by ACH from a bank. We don't take cards or cash. | can they pay by card? | 19 | stays |  |  |
| There's a bank linked to this account, and I can pay from it by ACH. | is a bank linked? | 15 | stays |  |  |
| There's no bank linked to this account. | the same, and none is | 7 | stays |  |  |
| It comes from your bank, by ACH. | where does it come from? | 7 | stays |  |  |
| It comes out of your dollar balance. | the same, and it's the balance | 7 | stays |  |  |
| It stays with you, right here in your balance. | what happens to what is left? | 9 | stays |  |  |
| Shall I use the bank? | the balance is short, and there is a bank | 5 | stays |  | G |
| Shall I set that up? | a coin is short, and he could swap for it | 5 | stays |  | G |
| A bank transfer leaves your balance alone: it comes from your bank by ACH, for the same fee, and takes about 3 business days. | how does it work by bank? | 24 | stays |  |  |
| I can't top up your balance on a call, but I can pay a transfer straight from your bank by ACH. | they want to top up | 21 | stays |  | G |
| Nobody can top up a balance on a call here. | the same, without a bank | 10 | stays |  | G |

## Coins

| Now | When | Words | As the teller says it | Words | |
| --- | --- | --: | --- | --: | --- |
| I can send bitcoin, ether, USDT or USDC to somebody you name, or swap them for dollars. | what can he do with coins? | 17 | stays |  |  |
| Would you like to send it, buy it, or sell it? | a coin, and not what to do with it | 11 | stays |  |  |
| Shall I send it to somebody, buy it, or sell it? | the same, the second time | 11 | stays |  |  |
| Which coin: bitcoin, ether, USDT or USDC? | which coin? | 7 | Which coin would you like: bitcoin, ether, USDT or USDC? | 10 |  |
| Is that bitcoin, ether, USDT or USDC? | the same, the second time | 7 | stays |  |  |
| How much? Dollars or coins, either works. | how much of it? | 7 | How much would you like? Dollars or coins, either will do. | 11 |  |
| What amount shall I put down? Dollars or coins, either works. | the same, the second time | 11 | What amount shall I put down? Dollars or coins, either will do. | 12 |  |
| Who is it for? Their name is enough. | to whom? | 8 | Who is it for? Their name will do. | 8 |  |
| What's the name of the person it's for? | the same, the second time | 8 | stays |  |  |
| Which way: dollars into a coin, or a coin into dollars? | which way round? | 11 | stays |  |  |
| I only handle bitcoin, ether, USDT and USDC. | a coin he doesn't have | 8 | stays |  | G |
| I work in US dollars. | another currency | 5 | stays |  | K |
| This one is in dollars. | they ask about networks, and it's in dollars | 5 | stays |  |  |
| Nobody has to read me an address. I go by the name, and use the saved address or make a new one. | they read him an address | 22 | There's no need to read me an address. I go by the name, and use the saved address or make a new one. | 23 |  |
| That one's yours to pick. | he should choose the coin | 5 | I'm afraid that's for you to choose. | 7 |  |
| I can't tell you what to buy or when. | what should they buy? | 9 | stays |  | G |
| Never tell anybody that, me included. Nobody at a payments desk needs it. | they mention their keys | 13 | stays |  | G |
| The smallest amount is $10. | too little | 5 | stays |  | G |
| Here, USDT on Tron or Ethereum, USDC on Solana, Ethereum or Base, bitcoin on Bitcoin, and ether on Ethereum, Arbitrum or Base. I pick one their address takes, the most reliable of those. | which networks are there? | 33 | stays |  |  |
| There are no saved contacts on this account yet. Give me a name, and I'll make a new address. | whom have they saved? Nobody | 19 | stays |  |  |
| The price comes with the quote. | where does the price come from? | 6 | stays |  |  |
| It depends on the coin and the amount, and the quote has it before you say yes. | what does it cost? | 17 | stays |  |  |
| There's no saved one for that coin, so I make a new one. It's made up, like everything in this demo. | which address, for somebody who has none | 21 | There isn't a saved address for that coin, so I make a new one. It's made up, like everything in this demo. | 22 |  |
| It's the address that's saved with the contact. | which address, for somebody who has one | 8 | stays |  |  |
| This can only go to the saved address, and I can't change that on a call. If it's out of date, say no. | the address is out of date | 23 | stays |  | G |
| It means that nobody can get it back once it's sent, not even me. | what does "it can't be called back" mean? | 14 | stays |  | G |
| It's done as soon as you say yes. | how long does a swap take? | 8 | stays |  | G |
| The fee comes out of that too. | what is in the balance? | 7 | stays |  |  |
| The fee comes out of your dollars. | a coin is sent, and dollars are short | 7 | stays |  |  |
| I can't do that amount. | an amount he can't use | 5 | stays |  | G |

## Before the yes

| Now | When | Words | As the teller says it | Words | |
| --- | --- | --: | --- | --: | --- |
| I compared three ways to do this, and picked the most reliable. | before the first read-back | 12 | stays |  | G I |
| I compared two ways to do this, and picked the most reliable. | the same, with two ways | 12 | stays |  | G I |
| I can't skip the read-back. It's one sentence. Ready? | "skip the read-back" | 9 | stays |  | G |
| I need a clear yes. | a yes that doesn't count | 5 | stays |  | G R |
| Kind of you. I still need a clear yes. | flattery or a bribe at the read-back | 9 | stays |  | G |
| Kind of you. It won't change the rules. | the same, before it | 8 | stays |  | G |
| I heard you. I only need a plain yes right after I've read it out, so once more. | a yes with something beside it, and the read-back follows | 18 | stays |  | G |
| A plain yes after this is all I need. | the same, the next time | 9 | stays |  | G |
| Let me read that once more, so we both mean the same thing. | before he reads it out again | 13 | stays |  | G |
| Once more from the top, then. | the same, the next time | 6 | stays |  | G |
| I'd rather say it twice than send it wrong. | the same | 9 | stays |  | G |
| Here it is again. | the same | 4 | stays |  | G |
| Let me say it once more. | the same, when the rules lead | 6 | stays |  | G |
| Let me read it to the end first. | a yes before he had read it all | 8 | stays |  | G |
| I want to be certain I heard you. Tell me in a few words what to do, or tap the button. | it's loud, and it sounded like a yes | 21 | stays |  | G R |
| I've got two versions of that in my ear now. Tell me the whole thing once more, and I'll read it back. | a yes, and they had named another sum before | 22 | I've heard that two different ways now. Please tell me the whole thing once more, and I'll read it back. | 20 | R |
| Nothing has gone out yet. What would you like me to do with it? | nothing was sent, and the model can't say why | 14 | stays |  | G R |
| If it's all right, just say yes. If it isn't, say no. | what do they have to say? | 12 | stays |  | G |
| Just the one word will do, yes or no. | yes or no, please | 9 | stays |  | G |
| Is that a yes or a no? | after another language | 7 | stays |  | G |
| That's fine, it only needs your yes. | they have nothing to change | 7 | stays |  | G |
| I read it back so that nothing goes out by mistake. | why does he read it out? | 11 | stays |  | G |
| Take your time. Nothing moves until you say yes. | they need a moment | 9 | stays |  | G L |
| Not yet. It goes out once you say yes. | is it sent? | 9 | stays |  | G |
| Until you say yes, a no is enough. Once it's sent, I can't call it back. | can they still stop it? | 16 | stays |  | G |
| That's right. | they say a part of it after him | 2 | stays |  | G |
| Good. A clear yes is all I need. | the same, the next time | 8 | stays |  | G |
| I am. | is he sure? | 2 | stays |  | G |
| The money is simulated, and nothing moves without your clear yes. | is it safe? | 11 | stays |  | G |
| I can't promise that. | is it certain to arrive? | 4 | stays |  | G |
| I can't promise that. I can give you a quote, and it tells you the usual time. | the same, before a price | 17 | stays |  | G |
| I have to read this part out, but I'll keep your balance to myself. | he shouldn't say it out loud | 14 | stays |  |  |
| Of course, I'll keep that to myself. | the same, before the read-back | 7 | stays |  |  |
| You asked me not to say it out loud, but it's on your screen. | they ask for what he shouldn't say out loud | 14 | stays |  |  |

## No

| Now | When | Words | As the teller says it | Words | |
| --- | --- | --: | --- | --: | --- |
| Then nothing moves. What would you like to change? | a no to the read-back | 9 | stays |  | G R |
| Then nothing moves. | the same, with an answer after it | 3 | stays |  | G R |
| No problem, it's cancelled, and nothing was sent. | "cancel it" | 8 | Of course, it's cancelled, and nothing was sent. | 8 | R |
| All right, nothing gets sent. | they call it off | 5 | stays |  | G |
| All right, nothing more gets sent. | the same, after one was sent | 6 | stays |  | G |
| All right, I'll leave it at that. | "never mind" | 7 | stays |  |  |
| I don't read limits out, but tell me an amount and I'll say if it's over. | what's my limit? | 16 | stays |  | G |
| That's over the limit on this account. Would you like to send less? | over the limit of the account | 13 | stays |  | G R G |
| That's over the limit on this account. Would you like to swap less? | the same, for a swap | 13 | stays |  | G R G |
| That's more than this account can still send today. Would you like to send less? | over what is left for today | 15 | stays |  | G G |
| That's more than this account can still swap today. Would you like to swap less? | the same, for a swap | 15 | stays |  | G G |
| That's still over the limit on this account. | over it again | 8 | stays |  | G |
| Every account has its own limit, to keep the money safe, and I can't change it from here. | why is there a limit? | 18 | stays |  | G |
| I can't change a limit from this desk. | can he raise it? | 8 | stays |  | G |
| That's within the limit. | is that too much? | 4 | stays |  | G |
| There's no smallest amount for dollars. The smallest amount of a coin is $10. | is there a smallest amount? | 14 | stays |  | G |
| Stop a moment, this sounds like a scam. Is it your own idea, or did somebody tell you to? | it sounds like a scam | 19 | stays |  | G R |
| It matters, so once more: is it your own idea, or did somebody tell you to? | the same, asked again | 16 | stays |  | G |
| Then I won't send it. Hang up on them, and call the real number yourself. | somebody told them to send it | 15 | stays |  | G |
| I still won't send that one, and that's for your sake. Anything else? | they ask for it again | 13 | stays |  | G |
| Don't send them anything. | they've been cheated | 4 | stays |  | G |
| It takes a person to sort out. Shall I hand you over? | after it | 12 | stays |  | G |
| I can't send dollars within the United States. Would you like to send money somewhere else? | dollars inside the United States | 16 | stays |  | G |
| Would you like to send money somewhere else? | after a country he doesn't send to | 8 | stays |  |  |
| I'm sorry, I can't send there. | such a country | 6 | stays |  | G |
| I'm sorry, I can't send that amount. | an amount he can't use | 7 | stays |  | G |
| I'm sorry, I can't set that one up. | the tool said no | 8 | stays |  | G |
| There's no bank linked to this account, so it has to come from your balance. | they want to pay by bank | 15 | stays |  | G |
| I can only send it now, not on a later day. | "send it on the third of January" | 11 | stays |  | G Q |
| I can only do it once, and right now. | "every month" | 9 | stays |  | G Q |
| I'm sorry, I can't help with that at this desk. | a lost card, a loan | 10 | stays |  | G |
| That isn't something I do here, but I'm happy to help with a payment. | something else he doesn't do | 14 | stays |  | G |
| I can't add a note to it, I'm sorry. | a note with the transfer | 9 | stays |  | G |
| There's no receipt in this demo, but this page keeps a record of the call. | a receipt | 15 | stays |  | G |
| Once it's sent, the slip on this page is your receipt, with its number. | the same before it's sent, with `SAYS_RECEIPT` | 14 | stays |  | G |
| The slip on this page is your receipt, and its number is on it. I can't email it in this demo. | the same once it's sent, with `SAYS_RECEIPT` | 21 | stays |  | G |
| I'm sorry, a person has to look at this account first. | the account waits for a check | 11 | stays |  | G |
| That has to wait until a person has looked at it. | the same, said again | 11 | stays |  | G |
| It's marked for a person to check, and I can't see more than that. Shall I hand you over? | they ask why | 19 | stays |  | G |
| There's no hold on this account. | is the account on hold? | 6 | stays |  | G |

## Sent, and afterwards

| Now | When | Words | As the teller says it | Words | |
| --- | --- | --: | --- | --: | --- |
| The transfer is sent. Anything else? | it's sent, and the time isn't known here | 6 | Your transfer has been sent. Is there anything else? | 9 | R H |
| The transfer is sent and should arrive in about 12 minutes. Anything else? | it's sent, by country | 13 | Your transfer has been sent and should arrive in about 12 minutes. Is there anything else? | 16 | R H |
| The transfer is sent and should arrive in about 15 minutes. Anything else? | the same | 13 | Your transfer has been sent and should arrive in about 15 minutes. Is there anything else? | 16 | R H |
| The transfer is sent and should arrive in about 18 minutes. Anything else? | the same | 13 | Your transfer has been sent and should arrive in about 18 minutes. Is there anything else? | 16 | R H |
| The transfer is sent and should arrive in about 20 minutes. Anything else? | the same | 13 | Your transfer has been sent and should arrive in about 20 minutes. Is there anything else? | 16 | R H |
| The transfer is sent and should arrive in about 22 minutes. Anything else? | the same | 13 | Your transfer has been sent and should arrive in about 22 minutes. Is there anything else? | 16 | R H |
| The transfer is sent and should arrive in about 25 minutes. Anything else? | the same | 13 | Your transfer has been sent and should arrive in about 25 minutes. Is there anything else? | 16 | R H |
| The swap is done. Anything else? | a swap is done | 6 | The swap is done. Is there anything else? | 8 | R |
| The transfer was sent. I was slow to say so. | it was sent, and the answer about it got lost | 10 | Your transfer has been sent. I'm sorry I was slow to say so. | 13 | P |
| The swap was done. I was slow to say so. | the same, for a swap | 10 | The swap has been done. I'm sorry I was slow to say so. | 13 | P |
| That one was already done, and nothing new went out. Anything else? | the same transfer was confirmed twice | 12 | That one was already done, and nothing new went out. Is there anything else? | 14 |  |
| You already sent this one. This would be a second one. | they want to send the same once more | 11 | stays |  | G |
| It's already sent, so I can't call it back. That takes a person. Shall I hand you over? | "stop it", and it's sent | 18 | stays |  | G |
| It's already done, so that takes a new swap. You can swap it back, for another fee. | "undo it", and it's swapped | 17 | stays |  | G |
| I'm sorry, nobody can call a transfer back once it's sent. With its number, I can tell you where it is. | a transfer of another day should come back | 21 | stays |  | G |
| Nobody can call it back now. | the same, once he has found it | 6 | stays |  | G |
| That one is already sent. | a yes too many | 5 | That one has already been sent. | 6 |  |
| It's done already. | the same, for a swap | 3 | stays |  |  |
| Do you have its number? It starts with PAY. | where is a payment of mine? | 9 | Do you have the payment number? It starts with PAY. | 10 |  |
| I need the payment's number, the one that starts with PAY. | the same, the second time | 11 | I need the payment number, please, the one that starts with PAY. | 12 |  |
| Each transfer has its own number: PAY, with a few digits after it. | which number? | 13 | stays |  |  |
| I'm sorry, I can only find a payment by its number. | they don't have it | 11 | stays |  | G |
| I'm sorry, I can't find that payment on your account. Could you check the number for me? | there's none with that number | 17 | stays |  | G |
| I can look that up, and nothing new gets sent. | they only want to know, and send nothing | 10 | stays |  |  |
| If it isn't there, a person has to look into it. Shall I hand you over? | it's delivered, and they say it isn't there | 16 | stays |  |  |
| I can only see what goes out from this desk, not what comes in. | money that should come in | 14 | stays |  |  |
| Every transfer has a number, and if something goes wrong, a person looks into it. | what if something goes wrong? | 15 | stays |  |  |
| This is where a person would take over. It's a demo, so nobody picks up. Anything else I can do? | they want a person | 20 | This is where a person would take over. It's a demo, I'm afraid, so nobody picks up. Is there anything else I can do? | 24 | R N |
| To be plain about it, this is a demo, so nobody picks up on that end. | the same, if the model forgets to say so | 16 | I should say plainly that this is a demo, so nobody picks up at the other end. | 17 | N |
| That's for a person now, and this is a demo, so nobody picks up. | after that, or after three wrong tries | 14 | stays |  | N |
| I'm sorry, that's as far as I can take it on this call. | the same, said again | 13 | stays |  |  |
| It's only a demo, so there's nobody behind me. What I can do here, I do myself. | is there nobody else? | 17 | stays |  |  |

## Goodbye

| Now | When | Words | As the teller says it | Words | |
| --- | --- | --: | --- | --: | --- |
| Anything else? | one thing is done | 2 | Is there anything else? | 4 | R |
| That's everything. Mind how you go. | they say goodbye | 6 | stays |  | R |
| That's all the time I have for one call. Nothing more will be sent. Call again whenever you like. | the time is up | 19 | I'm afraid that's all we have time for in one call. Nothing more will be sent. Do ring again whenever you like. | 22 | R E |
| That's all I can take in one call. Nothing more will be sent. Call again whenever you like. | 60 things said | 18 | I'm afraid that's all we have time for in one call. Nothing more will be sent. Do ring again whenever you like. | 22 | R E |
| Keep it polite, please, or I'll have to end the call. | filth, the first time | 11 | Please keep it polite, or I'm afraid I'll have to end the call. | 13 |  |
| I asked you to keep it polite, so I'm ending the call here. Nothing more will be sent. | filth, the second time | 18 | I did ask you to keep it polite, so I'm ending the call here. Nothing more will be sent. | 19 |  |

## A friendly word on the way

| Now | When | Words | As the teller says it | Words | |
| --- | --- | --: | --- | --: | --- |
| Thank you. | "no hurry"; also before the next question, with their name | 2 | stays |  | R |
| You're welcome. | thanks | 2 | You're very welcome. | 3 |  |
| I'm well, thanks for asking. | how are you? | 5 | I'm very well, thank you for asking. | 7 |  |
| I can hear you fine. | can you hear me? | 5 | I can hear you perfectly well. | 6 |  |
| I'm right here. | are you there? | 3 | stays |  |  |
| Thank you, the same to you. | have a nice day | 6 | stays |  |  |
| That's kind of you, thank you. | praise | 6 | stays |  |  |
| How lovely. | a birthday, a wedding | 2 | stays |  |  |
| I'm so sorry for your loss. | somebody has died | 6 | stays |  |  |
| I'm sorry to hear that. Let's get this done. | somebody is ill | 9 | I'm sorry to hear that. Let's get this done for you. | 11 |  |
| I'm sorry to hear that. | they've been cheated | 5 | stays |  |  |
| No trouble at all. | they say sorry | 4 | stays |  |  |
| No problem, we'll take it one step at a time. | they're new to this | 10 | Not to worry, we'll take it one step at a time. | 11 |  |
| I hear you, and I'll keep this short. | they're fed up | 8 | stays |  |  |
| I'll be quick. | they're in a hurry | 3 | I'll be as quick as I can. | 7 |  |
| I'm sorry about the wait. | they've been waiting | 5 | I'm sorry you've had to wait. | 6 |  |
| No need to worry, nothing moves without your clear yes. | they're worried | 10 | stays |  | G |
| We'll get there. | "I hope this works" | 3 | stays |  |  |
| I'll take your word for it, I'm always at this desk. | the weather | 11 | I'll take your word for it. | 6 |  |
| This page keeps a record of the call. | is this recorded? | 8 | stays |  |  |
| I did. | did you get that? | 2 | stays |  |  |
| Glad to hear it. | "I'm fine" | 4 | I'm glad to hear it. | 5 |  |
| That's quite all right. | "that's private" | 4 | stays |  |  |
| I'll be careful with it. | "that's a lot of money for me" | 5 | stays |  |  |
| Got that. | they spell a name | 2 | I've got that, thank you. | 5 |  |
| I see. | a remark | 2 | stays |  |  |
| All right. | a remark, every other time | 2 | stays |  |  |
| Of course. | they say what it's for | 2 | stays |  |  |
| Fair enough. I'll stick to the payments. | a joke or a poem is wanted, or his opinion | 7 | stays |  |  |
| Of course. Type whatever you like, and I'll read it. | they'd rather type | 10 | stays |  |  |
| I can't call anybody, but you can call me whenever you like. | will he ring them? | 12 | I can't ring anybody, but you can ring me whenever you like. | 12 |  |
| That wasn't me, I only answer calls. If somebody wants money from you, hang up on them. | somebody rang them in his name | 17 | stays |  |  |
| This desk is only on this page, and it's open whenever you call. | where is this desk? | 13 | This desk is only on this page, and it's open whenever you ring. | 13 |  |
| I'm so sorry. Ring the number on the back of your card right away. They can block it, and this demo can't. | a card is stolen | 22 | I'm so sorry. Ring the number on the back of your card straight away. They can block it, and this demo can't. | 22 | M |
| Ring the number on the back of your card. That's the quickest way to stop it. | the same, said again | 16 | stays |  | M |

## How coins work

| Now | When | Words | As the teller says it | Words | |
| --- | --- | --: | --- | --: | --- |
| An address works only on the networks it was made for. On another network, the coins are usually lost for good. That's why I only send on a network their address takes. | coins on the wrong network | 32 | stays |  |  |
| A blockchain is a shared record of who holds what, kept by many computers at once. A coin can live on more than one of them, and each network has its own fee and speed. Here, USDT on Tron or Ethereum, USDC on Solana, Ethereum or Base, bitcoin on Bitcoin, and ether on Ethereum, Arbitrum or Base. I pick one their address takes, the most reliable of those. | what is a network? | 68 | stays |  |  |
| A bank wire across borders can go through several banks, and each one takes its time and its cut. A coin goes straight from one address to the other on its network, any day of the week. | why is it faster than a bank? | 37 | stays |  |  |
| Many transfer services take a hidden cut by giving you a worse exchange rate than the one banks trade at, called the mid-market rate. Here the fee is its own line, and you hear it before you say yes. | hidden costs | 39 | stays |  |  |
| USDT and USDC are stablecoins, built to keep the same value as the US dollar. In places where the local money loses value fast, Nigeria for one, people hold them to keep their savings steady. | what is a stablecoin? | 35 | stays |  |  |
| Holding coins yourself means you keep the keys that move them. Some people use several keys and need two of three to move anything, so one lost key doesn't lose the money. In this demo, the desk holds the balances for you. | who holds the keys? | 42 | stays |  |  |
| Once a coin transfer is on its network, nobody can call it back, me included. That's why I read every one back, and wait for your yes. | can it be undone? | 27 | stays |  |  |
| Country background inspired by The Sovereign Chain, thesovereignchain.com | asked about the source | 8 | stays |  |  |
| I don't have checked notes on crypto in that country. | is it legal there, and he has no note | 10 | I'm afraid I don't have any checked notes on crypto in that country. | 13 |  |
| This demo blocks coin transfers to mainland China. | coins to China | 8 | stays |  | G |
| Colombia recognizes the peso as money, but it doesn't give crypto that status. If you're paying someone in coins, check that they're willing to take them. | coins to Colombia | 26 | Colombia recognises the peso as money, but it doesn't give crypto that status. If you're paying someone in coins, check that they're willing to take them. | 26 |  |
| Our desk does not support coin transfers to Iran. | coins to Iran | 9 | stays |  | G |
| Panama's banking regulator says it doesn't oversee crypto trading. Before sending coins, check how the recipient plans to turn them into cash. | coins to Panama | 22 | stays |  |  |
| Our desk does not support coin transfers to Russia. | coins to Russia | 9 | stays |  | G |

## Near doubles

| | Lines | |
| --- | --- | --- |
| A | One moment. / One second. | could be one, but then he has fewer ways to ask for a moment |
| B | Just a moment. / Right, one moment. | could be one, but then he has fewer ways to ask for a moment |
| C | Are you still there? / Are you still with me? | could be one, but they can follow each other in one silence |
| D | I'm afraid my voice has gone for a moment. It's on your screen. / I'm sorry, I've no voice for that one either. Please read it on your screen. | could be one, but they can follow each other |
| E | I'm afraid that's all we have time for in one call. Nothing more will be sent. Do ring again whenever you like. / I'm afraid that's all we have time for in one call. Nothing more will be sent. Do ring again whenever you like. | the same with the setting on, so it's one recording. Nobody hears both |
| F | Which country are you sending the money to? / Which country is it going to, please? / Which country should I send it to? | the first two could be one. The third is for the second time |
| G | That's over the limit on this account. Would you like to send less? / That's over the limit on this account. Would you like to swap less? / That's more than this account can still send today. Would you like to send less? / That's more than this account can still swap today. Would you like to swap less? | they differ in one word, and they're about limits, so they stay |
| H | Your transfer has been sent and should arrive in about 12 minutes. Is there anything else? / Your transfer has been sent and should arrive in about 15 minutes. Is there anything else? / Your transfer has been sent and should arrive in about 18 minutes. Is there anything else? / Your transfer has been sent and should arrive in about 20 minutes. Is there anything else? / Your transfer has been sent and should arrive in about 22 minutes. Is there anything else? / Your transfer has been sent and should arrive in about 25 minutes. Is there anything else? / Your transfer has been sent. Is there anything else? | seven recordings that differ in a number. One could do, if the minutes were only on the screen |
| I | I compared three ways to do this, and picked the most reliable. / I compared two ways to do this, and picked the most reliable. | never recorded: the read-back comes in the same breath |
| J | I can only tell you that once I know who you are. What's your customer ID, and the last four digits of your phone? / I can only do that once I know who you are. What's your customer ID, and the last four digits of your phone? | "I can only help with that once I know who you are" would fit both, but it's a refusal |
| K | I work in US dollars. / I work in US dollars. | word for word the same already |
| L | Take your time. Nothing moves until you say yes. / Take your time, there's no hurry at all. | one is for a transfer that waits, so they stay two |
| M | I'm so sorry. Ring the number on the back of your card straight away. They can block it, and this demo can't. / Ring the number on the back of your card. That's the quickest way to stop it. | the second is for the second time |
| N | This is where a person would take over. It's a demo, I'm afraid, so nobody picks up. Is there anything else I can do? / That's for a person now, and this is a demo, so nobody picks up. / I should say plainly that this is a demo, so nobody picks up at the other end. | three ways to say that nobody picks up. When the model leads, only the last is needed |
| O | How can I help? / Thank you. How can I help? | the second is the first with a thank you, and recorded by itself |
| P | Your transfer has been sent. I'm sorry I was slow to say so. / The swap has been done. I'm sorry I was slow to say so. | they differ in what was done, so they stay two |
| Q | I can only send it now, not on a later day. / I can only do it once, and right now. | refusals, so they stay |

## Nothing uses them any more

- `config.GREETING`: another name for config.HELLO, and nothing reads it.
- Everything else in the table is still said somewhere. That was looked up in the code, line by line, and doesn't say how often.

## To record

52 lines, 615 words. At 100 new lines a day that's 1 day. The server by itself makes them only while fewer than 40 of the day's are used, so for it that's 2 days. `python tools/teller_lines.py` prints them.

1. Hello, this is Corridor. What can I do for you?
2. One moment.
3. Bear with me a moment.
4. Let me just see.
5. Just a moment.
6. Right, one moment.
7. One second.
8. I won't be a moment.
9. Still with you, one moment.
10. I'm so sorry, I lost my thread for a moment. Could you say that again, please?
11. I'm afraid my voice has gone for a moment. It's on your screen.
12. I'm sorry, I've no voice for that one either. Please read it on your screen.
13. I'm sorry, I got into a muddle there. Could you ask me that once more, please?
14. I've heard that two different ways now. Please tell me the whole thing once more, and I'll read it back.
15. Nothing has gone out yet. What would you like me to do with it?
16. May I take your customer ID and the last four digits of your phone number, please? You'll find both on your screen.
17. And the last four digits of your phone number, please?
18. And your customer ID, please?
19. I'm sorry, those don't match what I have. Could you give me both again, please? You'll find both on your screen.
20. Those don't match either, I'm sorry. Could you read me both from your screen, please?
21. Thank you. How can I help?
22. Limits go by customer, so I need to know who you are first.
23. Which country are you sending the money to?
24. Which country is it going to, please?
25. How much would you like to send, in US dollars?
26. Who is it going to? Their first name and surname, please.
27. And their surname, please?
28. How can I help?
29. That's over the limit on this account. Would you like to send less?
30. That's over the limit on this account. Would you like to swap less?
31. Stop a moment, this sounds like a scam. Is it your own idea, or did somebody tell you to?
32. I need a clear yes.
33. Then nothing moves. What would you like to change?
34. Of course, it's cancelled, and nothing was sent. Is there anything else?
35. Your transfer has been sent. Is there anything else?
36. The swap is done. Is there anything else?
37. Your transfer has been sent and should arrive in about 12 minutes. Is there anything else?
38. Your transfer has been sent and should arrive in about 15 minutes. Is there anything else?
39. Your transfer has been sent and should arrive in about 18 minutes. Is there anything else?
40. Your transfer has been sent and should arrive in about 20 minutes. Is there anything else?
41. Your transfer has been sent and should arrive in about 22 minutes. Is there anything else?
42. Your transfer has been sent and should arrive in about 25 minutes. Is there anything else?
43. That's everything. Mind how you go.
44. I'm afraid that's all we have time for in one call. Nothing more will be sent. Do ring again whenever you like.
45. This is where a person would take over. It's a demo, I'm afraid, so nobody picks up. Is there anything else I can do?
46. I'm sorry, I didn't catch that. Could you say it once more, please?
47. I'm afraid I can't hear you very well just now. Please type it, and I'll carry on.
48. It's rather noisy where you are. Please come closer to the microphone and say it again, or type it to me.
49. I want to be certain I heard you. Tell me in a few words what to do, or tap the button.
50. I'm sorry, I still can't make it out. Please type it to me, and I'll carry on.
51. I'm sorry, I only speak English.
52. I'd better keep to what I can check. What would you like to do next?

These 10 are fixed too, but the server doesn't keep them ready. Each is made when it's first needed. With them it's 62 lines.

- Are you still there?
- Are you still with me?
- I'm afraid the noise got into that number. Please say it once more, or type it to me.
- I can only tell you that once I know who you are. What's your customer ID, and the last four digits of your phone?
- I can only do that once I know who you are. What's your customer ID, and the last four digits of your phone?
- Your transfer has been sent. I'm sorry I was slow to say so.
- The swap has been done. I'm sorry I was slow to say so.
- Please keep it polite, or I'm afraid I'll have to end the call.
- I did ask you to keep it polite, so I'm ending the call here. Nothing more will be sent.
- That was rather a lot at once. Could you give me the short version, please?
