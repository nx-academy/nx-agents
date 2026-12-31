# Scout: writing the bulletin

The third brick of [Scout](scout.md), and the end of version 1. It turns the feeds into a short Markdown bulletin, in French.

## Run it

```powershell
docker build -t nx-scout scout
docker run --rm --env-file .env -v "${PWD}/data:/app/data" nx-scout python bulletin.py
```

The result is `data/bulletins/<date>.md`. There is at most one bulletin per day.

Run it every two or three days. Some feeds only list their last 20 articles: by waiting a week, some would be missed.

To run the tests, which do not call any model:

```powershell
docker run --rm nx-scout python -m unittest
```

## How it works

```text
feeds -> new articles -> score (model) -> choose (rules) -> summarise (model) -> bulletin
```

1. **Collect** the articles of the last 7 days that are not in the history, and that I did not label.
2. **Score** each one against the editorial line ([how it works](scout-score.md)).
3. **Choose** up to five articles with plain rules.
4. **Summarise** the chosen ones in French, one call each.
5. **Write** the bulletin, then record every scored article in the history.

## The rules (`choose.py`)

- The best score first. For equal scores, the most recent first.
- One article per source, to vary the bulletin.
- At most one widely covered or anxiety-driven article out of any 10 selected in a row, across bulletins.
- Nothing below 5. A short bulletin is better than a filled one.

**The model judges, the code counts.** A model can say whether one article causes anxiety. It cannot reliably keep a quota across several
bulletins, while a few lines of Python can, and they can be tested.

## The history (`history.py`)

A SQLite file, `data/history.db`. It prevents an article from being scored twice, and it holds what the quota rule needs. SQLite comes with
Python and needs no server.

An article that could not be scored is not recorded, so the next run tries again.

## Safety

- **No tool, no publication.** The model only returns text. The bulletin is a local file that I read.
- **Limits**: 150 articles per run, a maximum answer size, and a log of every completed call.
- **Untrusted text is escaped**, so a title or a model answer cannot add a link, an image or HTML to the bulletin.
- **No summary without material.** When a feed only repeats the title, the bulletin says so instead of letting the model invent.

## What the first real run taught me

The scores looked excellent on my labelled articles. On 28 new ones, they were not: an article about hospitals in Uganda scored 7, one about
French cheese scored 6, and one about French startups, exactly what I wanted, scored 3.

The topic "tech, money and society" was too vague. It now says that tech must be the main subject. After this change, the startup article
scored 6 and entered the bulletin, and the other two fell below 3.

The lesson: **a good result on the articles used to write the rules proves little. New articles do.**

## Limits

- The same story told by two sources can appear twice. Version 2 will handle it.
- The summary only knows the extract given by the feed.
- The labelled articles come from the same weeks as the first bulletin, so that one is short.
