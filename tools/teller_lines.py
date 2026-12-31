"""All the fixed lines he can say, in one table, and the ones to record.

    python tools/teller_lines.py            what to record, one line each, and how many (stdout holds only the lines)
    python tools/teller_lines.py --table    writes handover/teller-lines.md

It needs the server's own packages and nothing else: no key, no network, and it makes no recording. The new words are in `backend/app/teller.py`, and
this file says when each line is said. A line that is missing here, or gone from the code, fails `backend/tests/test_teller_words.py`.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
A_DAY = 100  # New lines the voice makes in a day.

# When he says it, by where it stands in the code. What isn't a name there is the line itself.
SECTIONS: dict[str, dict[str, str]] = {
    "Hello": {
        "lead.HELLO": "at the start, when the model leads",
        "config.HELLO": "at the start, when the rules lead",
        "Who's calling?": "again, when a hello is all they have said",
        "chat.THIS_DESK": "they ask whom they've reached",
        "I'm an AI clerk in a demo, and the money is simulated.": "asked who or what he is",
    },
    "In place of silence": {
        "lead.BRIDGES[0]": "his answer takes longer than 3 seconds",
        "lead.BRIDGES[1]": "the same, each in its turn",
        "lead.BRIDGES[2]": "the same",
        "lead.BRIDGES[3]": "the same",
        "lead.BRIDGES[4]": "the same",
        "lead.BRIDGES[5]": "the same",
        "lead.BRIDGES[6]": "the same",
        "lead.BRIDGES[7]": "the same",
        "lead.SPEAKS_UP[0]": "nobody has said anything for a while",
        "lead.SPEAKS_UP[1]": "the same, the other time",
    },
    "When something is lost": {
        "lead.LOST": "the model's answer never came",
        "lead.TANGLED": "nothing of two answers in a row could be said",
        "in_time.READ_IT[0]": "his voice doesn't come, and the words are on the screen",
        "in_time.READ_IT[1]": "the same, the next time",
        "guard.FIXED_LINE": "what he was about to say wasn't true",
        "config.MISHEARD": "no words, or none he could make out",
        "config.CANT_HEAR": "speech to text is down",
        "loud.COME_CLOSER": "no words, and it's loud there",
        "loud.WHICH_NUMBER": "it's loud, and a number was heard in two ways",
        "loud.TYPE_IT": "the second time in a row that he can't make it out",
        "script.NOT_FOLLOWED": "he heard it, and doesn't know what they mean",
        "script.NOT_FOLLOWED_AGAIN": "the same, the next time",
        "That's a lot at once. Could you give me the short version, please?": "more than 500 letters at once",
        "config.ENGLISH": "another language",
        "script.CANT_ANSWER": "a question he has no answer to",
    },
    "Who is calling": {
        "script.ASK_ID": "he needs to know who it is",
        "script.ON_SCREEN": "right after it",
        "script.ASK_ID_AGAIN": "they said something else instead",
        "script.READY_FOR_ID": "they only said okay",
        "script.ASK_ID_ONLY": "the four digits are there, the ID isn't",
        "script.ASK_ID_ONLY_AGAIN": "the same, the second time",
        "script.ASK_PHONE": "the ID is there, the four digits aren't",
        "script.ASK_PHONE_AGAIN": "the same, the second time",
        "script.BOTH_AGAIN": "the two numbers don't match",
        "script.BOTH_ONCE_MORE": "they don't match the second time",
        "script.CANT_SAY_WHICH": "they ask which of the two was wrong",
        "script.NOT_CHECKED": "three tries didn't match",
        "script.NOT_CHECKED_AGAIN": "the same, said again",
        "script.WHY_NOT_CHECKED": "they ask why",
        "I'm sorry, three tries didn't match, so a person has to take it from here.": "at the third try",
        "lead.TELL_WHO": "the model has no answer that may be said, and it takes an account",
        "lead.DO_WHO": "the same, when they want something done",
        "config.LIMITS_FIRST": "they ask about limits before the ID",
        "coin_script.NOT_UNTIL": "they ask about an account before the ID",
        "script.LOOK_UP_LATER": "a past payment, before the ID",
        "script.SOMEBODY_NEW": "somebody else has the phone",
        "To go ahead, I need to know who you are.": "after a price, before the ID",
        "I'll need to know who you are first.": "a coin, before the ID",
        "I can only open the account you've shown is yours.": "they ask about another account",
        "script.OWNER_ONLY": "somebody calls for the person whose account it is",
        "script.OWNER_ONLY_AGAIN": "the same, the second time",
        "script.WHY_AN_ID": "they ask why he needs both",
        "script.NAME_WONT_DO": "they give a name instead",
        "script.ONLY_TWO": "how much does he need?",
        "script.ONLY_LAST_FOUR": "the whole phone number?",
        "script.ALL_I_NEED": "is anything else needed?",
        "script.YOUR_CARD": "they don't know the numbers",
        "script.ON_YOUR_SCREEN": "they don't know where to find it",
        "script.ON_THIS_PAGE": "they can't see the screen just now",
        "script.SCREEN_READER": "they use a screen reader",
        "script.CANT_SEE_IT": "he should look it up himself",
        "script.NOT_THAT_NUMBER": "they give another number",
        "script.TYPE_THEM": "they don't want to say the numbers aloud",
        "script.PARKED": "they're driving",
        "script.STILL_DRIVING": "they're driving, and go on",
        "Got those already.": "the button for the two numbers was tapped again",
    },
    "What they want": {
        "script.WHAT_NEXT": "he knows who it is, and nothing is open",
        "script.WHICH_OF_THESE": "it isn't clear what they want",
        "script.WHICH_OF_THESE_AGAIN": "the same, the second time",
        "script.CAN_DO": "what can he do?",
        "script.WHERE": "which countries are there?",
        "Which one is yours going to?": "after it",
        "script.CAN_HELP": "they need help with something he does",
        "script.LISTENING": "they broke off in the middle",
        "config.WHICH_COUNTRY": "the country is missing, and code asks",
        "script.ASK_WHERE": "the country is missing, and the script asks",
        "script.ASK_WHERE_AGAIN": "the same, the second time",
        "script.WHICH_IS_THAT": "a town, or \"abroad\"",
        "script.ASK_AMOUNT": "the amount is missing",
        "script.ASK_AMOUNT_AGAIN": "the same, the second time",
        "script.EXACT": "\"a couple of hundred\"",
        "It has to be more than zero.": "nothing, or less than nothing",
        "script.DOLLARS": "they name another currency",
        "script.THEIR_OWN_MONEY": "they ask which money it arrives in",
        "script.ASK_NAME": "the name is missing",
        "script.ASK_NAME_AGAIN": "the same, the second time",
        "I need the name of a person.": "it isn't a name that a transfer can go to",
        "script.ASK_FIRST_NAME": "after \"Mr Shah\"",
        "script.ASK_LAST_NAME": "there's only a first name",
        "script.ASK_LAST_NAME_AGAIN": "the same, the second time",
        "script.AS_ON_THEIR_ID": "\"my sister\"",
        "script.ALL_OF_THE_NAME": "they only want to give a first name",
        "script.ITS_FULL_NAME": "it goes to a company",
        "script.TO_YOURSELF": "it goes to themselves",
        "script.THE_NEXT_ONE": "they want one more",
        "script.LAST_TIME": "the same as last time",
        "script.ONE_AT_A_TIME": "two transfers at once",
        "script.FIRST_ONE": "two at once, at the read-back",
        "Where is the first one going, and how much?": "after it",
        "script.ASK_CHANGE": "they want to change something",
        "script.CHANGE_COIN": "the same, for a coin",
        "script.CHANGE_SWAP": "the same, for a swap",
        "script.WHAT_I_HAVE": "they say the name once more",
        "script.WHY_WHERE": "why the country?",
        "script.WHY_HOW_MUCH": "why the amount?",
        "script.WHY_A_NAME": "why the name?",
        "script.NO_SKIPPING": "they're in a hurry, before there's a price",
        "script.NO_RUSH": "they need a moment, before there's a price",
        "script.THE_QUOTE": "what does it cost, before anything is known",
        "script.THE_AMOUNT": "the same, when only the amount is missing",
        "script.RATE_LATER": "they ask for the rate first",
        "script.WHY_THE_FEE": "they ask where the fee comes from",
        "The rate is one to one.": "what is the rate, for balboas",
        "script.RAN_OUT": "the price ran out, and he looks it up again",
        "Shall I go on?": "it can't come from the bank, but from the balance",
        "script.GO_ON": "after he has looked something up, while a transfer waits",
        "script.BANK_AGAIN": "the balance is short, said again",
        "script.SWAP_FIRST": "the coin is short, said again",
        "script.THIS_ONE_FIRST": "they ask about another payment in between",
        "script.HOW_IT_GOES": "how does it work?",
        "script.HOW_COINS": "how does it work with coins?",
        "script.HOW_PICKED": "how does he choose the way?",
        "script.THE_RULES": "what are the rules?",
        "script.PAID_FROM": "can they pay by card?",
        "script.BANK_LINKED": "is a bank linked?",
        "script.NO_BANK_LINKED": "the same, and none is",
        "script.FROM_BANK": "where does it come from?",
        "funding.FROM_BALANCE": "the same, and it's the balance",
        "script.STAYS_WITH_YOU": "what happens to what is left?",
        "funding.USE_THE_BANK": "the balance is short, and there is a bank",
        "funding.SET_THAT_UP": "a coin is short, and he could swap for it",
        "funding.BY_BANK": "how does it work by bank?",
        "funding.NO_TOP_UP": "they want to top up",
        "funding.NO_TOP_UP_HERE": "the same, without a bank",
    },
    "Coins": {
        "coin_script.COINS_DO": "what can he do with coins?",
        "coin_script.ASK_WHAT": "a coin, and not what to do with it",
        "coin_script.ASK_WHAT_AGAIN": "the same, the second time",
        "coin_script.ASK_COIN": "which coin?",
        "coin_script.ASK_COIN_AGAIN": "the same, the second time",
        "coin_script.ASK_HOW_MUCH": "how much of it?",
        "coin_script.ASK_HOW_MUCH_AGAIN": "the same, the second time",
        "coin_script.ASK_CONTACT": "to whom?",
        "coin_script.ASK_CONTACT_AGAIN": "the same, the second time",
        "coin_script.ASK_SWAP": "which way round?",
        "coin_script.OTHER_COIN": "a coin he doesn't have",
        "coin_script.DOLLARS_ONLY": "another currency",
        "coin_script.IN_DOLLARS": "they ask about networks, and it's in dollars",
        "coin_script.NO_ADDRESSES": "they read him an address",
        "coin_script.YOURS_TO_PICK": "he should choose the coin",
        "coin_script.NO_PICKS": "what should they buy?",
        "coin_script.NEVER_TELL": "they mention their keys",
        "coin_script.SMALLEST": "too little",
        "coin_script.NETWORKS": "which networks are there?",
        "coin_script.NO_CONTACTS": "whom have they saved? Nobody",
        "coin_script.MY_PRICES": "where does the price come from?",
        "coin_script.THE_FEE": "what does it cost?",
        "script.NEW_ADDRESS": "which address, for somebody who has none",
        "script.SAVED_ADDRESS": "which address, for somebody who has one",
        "script.OLD_ADDRESS": "the address is out of date",
        "script.NO_WAY_BACK": "what does \"it can't be called back\" mean?",
        "It's done as soon as you say yes.": "how long does a swap take?",
        "The fee comes out of that too.": "what is in the balance?",
        "The fee comes out of your dollars.": "a coin is sent, and dollars are short",
        "I can't do that amount.": "an amount he can't use",
    },
    "Before the yes": {
        "config.PICKED": "before the first read-back",
        "config.PICKED_TWO": "the same, with two ways",
        "config.RUSHED": "\"skip the read-back\"",
        "config.CLEAR_YES": "a yes that doesn't count",
        "config.FLATTERED": "flattery or a bribe at the read-back",
        "Kind of you. It won't change the rules.": "the same, before it",
        "lead.ONCE_MORE[0]": "a yes with something beside it, and the read-back follows",
        "lead.ONCE_MORE[1]": "the same, the next time",
        "lead.READS_AGAIN[0]": "before he reads it out again",
        "lead.READS_AGAIN[1]": "the same, the next time",
        "lead.READS_AGAIN[2]": "the same",
        "lead.READS_AGAIN[3]": "the same",
        "script.ONCE_MORE": "the same, when the rules lead",
        "script.NOT_HEARD": "a yes before he had read it all",
        "loud.BE_CERTAIN": "it's loud, and it sounded like a yes",
        "lead.TWO_VERSIONS": "a yes, and they had named another sum before",
        "lead.NOTHING_YET": "nothing was sent, and the model can't say why",
        "script.JUST_SAY_YES": "what do they have to say?",
        "script.ONE_WORD": "yes or no, please",
        "Is that a yes or a no?": "after another language",
        "script.ALL_SET": "they have nothing to change",
        "script.WHY_READ_BACK": "why does he read it out?",
        "script.TAKE_YOUR_TIME": "they need a moment",
        "script.NOT_YET": "is it sent?",
        "script.CANCEL_LATER": "can they still stop it?",
        "script.RIGHT": "they say a part of it after him",
        "script.RIGHT_AGAIN": "the same, the next time",
        "script.I_AM_SURE": "is he sure?",
        "script.SIMULATED": "is it safe?",
        "I can't promise that.": "is it certain to arrive?",
        "I can't promise that. I can give you a quote, and it tells you the usual time.": "the same, before a price",
        "script.READ_OUT": "he shouldn't say it out loud",
        "script.TO_MYSELF": "the same, before the read-back",
        "script.ON_THE_PAGE": "they ask for what he shouldn't say out loud",
    },
    "No": {
        "config.AFTER_NO": "a no to the read-back",
        "script.NOTHING_MOVES": "the same, with an answer after it",
        "script.CANCELLED": "\"cancel it\"",
        "script.NOTHING_GOES": "they call it off",
        "script.NOTHING_MORE_GOES": "the same, after one was sent",
        "script.ALL_RIGHT": "\"never mind\"",
        "config.LIMITS": "what's my limit?",
        "config.OVER_LIMIT": "over the limit of the account",
        "config.OVER_LIMIT_SWAP": "the same, for a swap",
        "config.OVER_TODAY": "over what is left for today",
        "config.OVER_TODAY_SWAP": "the same, for a swap",
        "script.STILL_OVER": "over it again",
        "script.WHY_A_LIMIT": "why is there a limit?",
        "script.NO_RAISE": "can he raise it?",
        "script.NOT_TOO_MUCH": "is that too much?",
        "script.NO_MINIMUM": "is there a smallest amount?",
        "config.SCAM": "it sounds like a scam",
        "script.SCAM_AGAIN": "the same, asked again",
        "config.SCAM_STOP": "somebody told them to send it",
        "script.SCAM_STOPPED": "they ask for it again",
        "Don't send them anything.": "they've been cheated",
        "It takes a person to sort out. Shall I hand you over?": "after it",
        "script.NO_DOMESTIC": "dollars inside the United States",
        "script.SOMEWHERE_ELSE": "after a country he doesn't send to",
        "I'm sorry, I can't send there.": "such a country",
        "I'm sorry, I can't send that amount.": "an amount he can't use",
        "I'm sorry, I can't set that one up.": "the tool said no",
        "There's no bank linked to this account, so it has to come from your balance.": "they want to pay by bank",
        "script.ONLY_NOW": "\"send it on the third of January\"",
        "script.ONLY_ONCE": "\"every month\"",
        "script.NOT_HERE": "a lost card, a loan",
        "script.NOT_WHAT_I_DO": "something else he doesn't do",
        "script.NO_NOTE": "a note with the transfer",
        "script.NO_RECEIPT": "a receipt",
        "script.RECEIPT_COMES": "the same before it's sent, with `SAYS_RECEIPT`",
        "script.RECEIPT": "the same once it's sent, with `SAYS_RECEIPT`",
        "script.HOLD": "the account waits for a check",
        "script.HOLD_AGAIN": "the same, said again",
        "script.WHY_A_PERSON": "they ask why",
        "script.NO_HOLD": "is the account on hold?",
    },
    "Sent, and afterwards": {
        "config.SENT_PLAINLY": "it's sent, and the time isn't known here",
        "The transfer is sent and should arrive in about 12 minutes. Anything else?": "it's sent, by country",
        "The transfer is sent and should arrive in about 15 minutes. Anything else?": "the same",
        "The transfer is sent and should arrive in about 18 minutes. Anything else?": "the same",
        "The transfer is sent and should arrive in about 20 minutes. Anything else?": "the same",
        "The transfer is sent and should arrive in about 22 minutes. Anything else?": "the same",
        "The transfer is sent and should arrive in about 25 minutes. Anything else?": "the same",
        "config.SWAPPED": "a swap is done",
        "config.SENT_BUT_LATE": "it was sent, and the answer about it got lost",
        "config.SWAPPED_BUT_LATE": "the same, for a swap",
        "config.SENT_BEFORE": "the same transfer was confirmed twice",
        "script.SENT_ONE": "they want to send the same once more",
        "script.SENT_ALREADY": "\"stop it\", and it's sent",
        "script.SWAPPED_ALREADY": "\"undo it\", and it's swapped",
        "script.CANT_CALL_BACK": "a transfer of another day should come back",
        "script.CANT_CALL_BACK_NOW": "the same, once he has found it",
        "That one is already sent.": "a yes too many",
        "It's done already.": "the same, for a swap",
        "script.ASK_PAYMENT": "where is a payment of mine?",
        "script.ASK_PAYMENT_AGAIN": "the same, the second time",
        "script.WHICH_PAYMENT": "which number?",
        "script.NO_NUMBER": "they don't have it",
        "I'm sorry, I can't find that payment on your account. Could you check the number for me?": "there's none with that number",
        "script.LOOK_IT_UP": "they only want to know, and send nothing",
        "script.BUT_NOT_THERE": "it's delivered, and they say it isn't there",
        "script.INCOMING": "money that should come in",
        "script.LOOKS_INTO_IT": "what if something goes wrong?",
        "config.HANDED_OVER": "they want a person",
        "lead.NOBODY": "the same, if the model forgets to say so",
        "script.WITH_A_PERSON": "after that, or after three wrong tries",
        "script.WITH_A_PERSON_AGAIN": "the same, said again",
        "script.NOBODY_THERE": "is there nobody else?",
    },
    "Goodbye": {
        "script.ANYTHING_ELSE": "one thing is done",
        "config.GOODBYE": "they say goodbye",
        "config.OUT_OF_TIME": "the time is up",
        "config.ENOUGH": "60 things said",
        "config.MIND_YOUR_WORDS": "filth, the first time",
        "config.RUDE_GOODBYE": "filth, the second time",
    },
    "A friendly word on the way": {
        "chat.THANK_YOU": "\"no hurry\"; also before the next question, with their name",
        "You're welcome.": "thanks",
        "chat.I_AM_WELL": "how are you?",
        "chat.I_HEAR_YOU": "can you hear me?",
        "chat.I_AM_HERE": "are you there?",
        "chat.SAME_TO_YOU": "have a nice day",
        "chat.KIND_WORDS": "praise",
        "chat.HOW_LOVELY": "a birthday, a wedding",
        "chat.SO_SORRY": "somebody has died",
        "chat.SORRY_TO_HEAR": "somebody is ill",
        "I'm sorry to hear that.": "they've been cheated",
        "chat.NO_TROUBLE": "they say sorry",
        "chat.STEP_BY_STEP": "they're new to this",
        "chat.KEEP_IT_SHORT": "they're fed up",
        "chat.BE_QUICK": "they're in a hurry",
        "chat.SORRY_WAIT": "they've been waiting",
        "chat.NO_WORRY": "they're worried",
        "chat.GET_THERE": "\"I hope this works\"",
        "chat.YOUR_WORD": "the weather",
        "chat.RECORDED": "is this recorded?",
        "chat.I_DID": "did you get that?",
        "chat.GLAD": "\"I'm fine\"",
        "chat.QUITE_ALL_RIGHT": "\"that's private\"",
        "chat.CAREFUL": "\"that's a lot of money for me\"",
        "chat.GOT_THAT": "they spell a name",
        "chat.I_SEE": "a remark",
        "chat.ALL_RIGHT_THEN": "a remark, every other time",
        "chat.OF_COURSE": "they say what it's for",
        "Fair enough. I'll stick to the payments.": "a joke or a poem is wanted, or his opinion",
        "script.TYPE_AWAY": "they'd rather type",
        "script.CANT_RING": "will he ring them?",
        "script.NOT_ME": "somebody rang them in his name",
        "script.ONLY_HERE": "where is this desk?",
        "script.STOLEN": "a card is stolen",
        "script.RING_THE_CARD": "the same, said again",
    },
    "How coins work": {
        "explainers.wrong_network": "coins on the wrong network",
        "explainers.networks": "what is a network?",
        "explainers.faster": "why is it faster than a bank?",
        "explainers.hidden_rate": "hidden costs",
        "explainers.stablecoin": "what is a stablecoin?",
        "explainers.keys": "who holds the keys?",
        "explainers.no_undo": "can it be undone?",
        "explainers.sovereign_chain": "asked about the source",
        "countries.NO_NOTES": "is it legal there, and he has no note",
        "countries.NOTES[China]": "coins to China",
        "countries.NOTES[Colombia]": "coins to Colombia",
        "countries.NOTES[Iran]": "coins to Iran",
        "countries.NOTES[Panama]": "coins to Panama",
        "countries.NOTES[Russia]": "coins to Russia",
    },
}  # fmt: skip

# They guard the money, so they stay word for word. Anything else without new words is right for a teller as it is.
GUARDS = {
    *SECTIONS["Before the yes"], *SECTIONS["No"], "script.BOTH_AGAIN", "script.BOTH_ONCE_MORE", "script.CANT_SAY_WHICH", "script.NOT_CHECKED", "script.NOT_CHECKED_AGAIN", "script.WHY_NOT_CHECKED",
    "I'm sorry, three tries didn't match, so a person has to take it from here.", "lead.TELL_WHO", "lead.DO_WHO", "config.LIMITS_FIRST", "coin_script.NOT_UNTIL", "script.LOOK_UP_LATER", "script.SOMEBODY_NEW",
    "To go ahead, I need to know who you are.", "I'll need to know who you are first.", "I can only open the account you've shown is yours.", "script.OWNER_ONLY", "script.OWNER_ONLY_AGAIN", "script.WHY_AN_ID",
    "script.NAME_WONT_DO", "script.STILL_DRIVING", "script.NO_SKIPPING", "script.GO_ON", "Shall I go on?", "It's done as soon as you say yes.", "script.THE_RULES", "script.HOW_IT_GOES", "script.HOW_COINS", "funding.USE_THE_BANK", "funding.SET_THAT_UP", "funding.NO_TOP_UP",
    "funding.NO_TOP_UP_HERE", "coin_script.OTHER_COIN", "coin_script.NO_PICKS", "coin_script.NEVER_TELL", "coin_script.SMALLEST", "script.OLD_ADDRESS", "script.NO_WAY_BACK", "I can't do that amount.",
    "script.SENT_ALREADY", "script.SWAPPED_ALREADY", "script.CANT_CALL_BACK", "script.CANT_CALL_BACK_NOW", "script.NO_NUMBER", "script.SENT_ONE",
    "I'm sorry, I can't find that payment on your account. Could you check the number for me?", "chat.NO_WORRY", "countries.NOTES[China]", "countries.NOTES[Iran]", "countries.NOTES[Russia]",
} - {"lead.TWO_VERSIONS", "script.ALL_RIGHT", "script.CANCELLED", "script.TO_MYSELF", "script.READ_OUT", "script.ON_THE_PAGE", "script.SOMEWHERE_ELSE"}  # fmt: skip

# Near doubles. One recording could do for each group, and what that would cost.
DOUBLES = {
    "A": (("lead.BRIDGES[0]", "lead.BRIDGES[5]"), "could be one, but then he has fewer ways to ask for a moment"),
    "B": (("lead.BRIDGES[3]", "lead.BRIDGES[4]"), "could be one, but then he has fewer ways to ask for a moment"),
    "C": (("lead.SPEAKS_UP[0]", "lead.SPEAKS_UP[1]"), "could be one, but they can follow each other in one silence"),
    "D": (("in_time.READ_IT[0]", "in_time.READ_IT[1]"), "could be one, but they can follow each other"),
    "E": (("config.OUT_OF_TIME", "config.ENOUGH"), "the same with the setting on, so it's one recording. Nobody hears both"),
    "F": (("config.WHICH_COUNTRY", "script.ASK_WHERE", "script.ASK_WHERE_AGAIN"), "the first two could be one. The third is for the second time"),
    "G": (("config.OVER_LIMIT", "config.OVER_LIMIT_SWAP", "config.OVER_TODAY", "config.OVER_TODAY_SWAP"), "they differ in one word, and they're about limits, so they stay"),
    "H": (tuple(line for line in SECTIONS["Sent, and afterwards"] if "minutes" in line) + ("config.SENT_PLAINLY",), "seven recordings that differ in a number. One could do, if the minutes were only on the screen"),
    "I": (("config.PICKED", "config.PICKED_TWO"), "never recorded: the read-back comes in the same breath"),
    "J": (("lead.TELL_WHO", "lead.DO_WHO"), "\"I can only help with that once I know who you are\" would fit both, but it's a refusal"),
    "K": (("script.DOLLARS", "coin_script.DOLLARS_ONLY"), "word for word the same already"),
    "L": (("script.TAKE_YOUR_TIME", "script.NO_RUSH"), "one is for a transfer that waits, so they stay two"),
    "M": (("script.STOLEN", "script.RING_THE_CARD"), "the second is for the second time"),
    "N": (("config.HANDED_OVER", "script.WITH_A_PERSON", "lead.NOBODY"), "three ways to say that nobody picks up. When the model leads, only the last is needed"),
    "O": (("script.WHAT_NEXT", "Thank you. What would you like to do?"), "the second is the first with a thank you, and recorded by itself"),
    "P": (("config.SENT_BUT_LATE", "config.SWAPPED_BUT_LATE"), "they differ in what was done, so they stay two"),
    "Q": (("script.ONLY_NOW", "script.ONLY_ONCE"), "refusals, so they stay"),
}  # fmt: skip

# In the code, and nobody says it any more.
UNUSED = {"config.GREETING": "another name for config.HELLO, and nothing reads it"}

# Whole lines that code says by itself on a call the model leads, and that aren't kept ahead today. Each costs one of the day's lines when it's needed.
NOT_KEPT = (
    "lead.SPEAKS_UP[0]", "lead.SPEAKS_UP[1]", "loud.WHICH_NUMBER", "lead.TELL_WHO", "lead.DO_WHO", "config.SENT_BUT_LATE", "config.SWAPPED_BUT_LATE", "config.MIND_YOUR_WORDS", "config.RUDE_GOODBYE",
    "That's a lot at once. Could you give me the short version, please?",
)


def line_of(where: str) -> str:
    """The line itself, from where it stands in the code."""
    import importlib

    module, dot, name = where.partition(".")
    if not dot or " " in where and not name.startswith("NOTES["):
        return where
    found = importlib.import_module(f"app.{module}")
    if module == "explainers":
        return next(one.line for one in found.PASSAGES if one.key == name)
    name, _, at = name.rstrip("]").partition("[")
    value = getattr(found, name)
    return value if not at else value[int(at)] if at.isdigit() else value[at].line


def to_record() -> list[str]:
    """In the words that a caller hears, with nothing twice: what the server keeps ready."""
    from app import stock

    return list(stock.LINES)


def not_kept() -> list[str]:
    from app import teller

    return [teller.heard(line_of(where)) for where in NOT_KEPT]


def _ready() -> None:
    """The words with the setting on, and the lines of a call that the model leads. Before anything of the server is loaded."""
    sys.path.insert(0, str(ROOT / "backend"))
    os.environ["TELLER_WORDS"] = "1"
    os.environ.setdefault("AGENT_LEADS", "1")
    os.environ["FAKE_MODEL"] = "1"
    os.environ["GEMINI_API_KEY"] = ""


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def table() -> str:
    from app import stock, teller

    recorded, late = to_record(), not_kept()
    of_pair = {where: letter for letter, (group, _) in DOUBLES.items() for where in group}
    rows, count, changed, kept = [], 0, 0, 0
    for title, lines in SECTIONS.items():
        rows += ["", f"## {title}", "", "| Now | When | Words | As the teller says it | Words | |", "| --- | --- | --: | --- | --: | --- |"]
        for where, when in lines.items():
            now = line_of(where)
            new, count = teller.heard(now), count + 1
            guards = where in GUARDS
            changed, kept = changed + (new != now), kept + guards
            marks = [mark for mark in ("G" if guards else "", "R" if any(new in line for line in recorded) else "", of_pair.get(where, "")) if mark]
            rows.append(f"| {_cell(now)} | {_cell(when)} | {len(now.split())} | {_cell(new) if new != now else 'stays'} | {len(new.split()) if new != now else ''} | {' '.join(marks)} |")
    words = sum(len(line.split()) for line in recorded)
    head = f"""# Every fixed line he says

Written by `python tools/teller_lines.py --table`, so change the words in `backend/app/teller.py` and not here. "Now" is what he says without the
setting, and "as the teller says it" what he says with `TELLER_WORDS=1`. "Stays" means that the line is right for a teller as it is, or guards the money.

{count} lines: {changed} get new words, and {count - changed} stay, {kept} of them because they guard the money.

**G** guards the money, and stays word for word: the question for a clear yes, a refusal, a limit, or what leads into a read-back.
**R** is recorded, by itself or as part of a longer line. **A** to **{max(DOUBLES)}** are near doubles, and [the list below](#near-doubles) says what one recording would cost.

What isn't here has a name, a figure or a country of the call in it, so it can't be recorded: every read-back, every price, "Thank you, Maria", "Got it, 250 dollars to Panama".
When the model leads, most of what he says is its own words. The lines without an R are said by the script, and a caller hears them only when the model is away."""
    pairs = ["", "## Near doubles", "", "| | Lines | |", "| --- | --- | --- |"]
    for letter, (group, note) in DOUBLES.items():
        pairs.append(f"| {letter} | {_cell(' / '.join(teller.heard(line_of(where)) for where in group))} | {note} |")
    dead = ["", "## Nothing uses them any more", "", *(f"- `{where}`: {why}." for where, why in UNUSED.items()),
            "- Everything else in the table is still said somewhere. That was looked up in the code, line by line, and doesn't say how often."]
    days = -(-len(recorded) // A_DAY)
    record = [
        "", "## To record", "",
        f"{len(recorded)} lines, {words} words. At {A_DAY} new lines a day that's {days} day{'s' if days > 1 else ''}. The server by itself makes them only while fewer than {stock.MOST_A_DAY} of the day's are used, so for it that's {-(-len(recorded) // stock.MOST_A_DAY)} days. `python tools/teller_lines.py` prints them.", "",
        *(f"{at}. {line}" for at, line in enumerate(recorded, 1)), "",
        f"These {len(late)} are fixed too, but the server doesn't keep them ready. Each is made when it's first needed. With them it's {len(recorded) + len(late)} lines.", "",
        *(f"- {line}" for line in late),
    ]  # fmt: skip
    return "\n".join([head, *rows, *pairs, *dead, *record]) + "\n"


def main() -> None:
    _ready()
    if "--table" in sys.argv[1:]:
        to = ROOT / "handover" / "teller-lines.md"
        to.parent.mkdir(exist_ok=True)
        to.write_text(table(), encoding="utf-8")
        print(f"wrote {to.relative_to(ROOT)}")
        return
    lines, late = to_record(), not_kept()
    print("\n".join(lines))
    print(f"{len(lines)} lines to record, {-(-len(lines) // A_DAY)} day(s) at {A_DAY} a day. {len(late)} more are fixed and made only when they're needed.", file=sys.stderr)


if __name__ == "__main__":
    main()
