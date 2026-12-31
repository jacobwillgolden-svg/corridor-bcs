# Holding gold, silver and foreign money

Work in progress on the branch `claude/holdings`. It puts [gold and silver](gold-and-silver.md), [what the caller sees of them](metals-page.md) and [foreign money](foreign-money.md)
on one page, behind two switches: `METALS` and `CURRENCIES`. Both are off by default, and with both off the page and the server do the same as `main`.

## Plan

1. Join `metals-page`, then `foreign-money`, onto `main`, each in a commit of its own. Where the page on `main` has its own way of doing something, that way stays, and the metal is fitted to it.
2. The server's suite and the page's tests with both switches off, compared by name with `main`. Then each switch alone, then both.
3. The page's part of foreign money, in a folder of its own (`frontend/src/currencies/`), behind one small door like metal's and fetched only when foreign money is spoken of.
4. Whole calls in a browser at 1440 x 900 and 390 x 844, with the script and with the stand-in model.
5. At least 2,000 made-up calls with both switches on, judged as in foreign-money.md.

## Decisions

- **`App.tsx` keeps main's text.** The nine hooks that metals-page.md lists are put into it one by one, each by an exact match, so a line that has moved on is noticed.
- **The register, the globe and the notes on `main` stay as they are.** Foreign money uses the same notes, the same banker's draft and the same globe. No new picture.
