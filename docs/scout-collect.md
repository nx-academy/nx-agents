# Scout: collecting the articles

The first brick of [Scout](scout.md). It reads the feeds and writes a CSV file, which I label by hand. There is no model here.

## Why start without a model

Scout will choose articles for me. To know whether it chooses well, I need the right answers first: a set of real articles, each marked
"must", "keep" or "drop" by me. This script produces that set.

It also gives the base of version 1: reading the feeds is the same work, with or without a model.

## Run it

From the root of the repository, in PowerShell:

```powershell
docker build -t nx-scout scout
docker run --rm -v "${PWD}/data:/app/data" nx-scout
```

The result is `data/to_label.csv`. Fill in two columns:

- `label`: `must` (I really want it), `keep` (worth reading) or `drop`
- `reason`: a few words. The reasons will help write the editorial line, then the prompt.

To label only some feeds, in a separate file:

```powershell
docker run --rm -v "${PWD}/data:/app/data" nx-scout python collect.py --output to_label_business.csv --only "FrenchWeb" "Le Monde Entreprises"
```

After a change to `feeds.toml` or to the code, build the image again: both are copied into it.

## How it works

```text
feeds.toml -> download -> parse -> normalise -> 6 most recent per feed -> to_label.csv
```

| Step | Function | What it does |
| --- | --- | --- |
| Read the list | `load_feeds` | Reads `feeds.toml` and checks each URL |
| Download | `download` | Gets the feed, with a time limit and a size limit |
| Parse and select | `collect_feed` | Reads the articles, sorts them by date, keeps the 6 most recent |
| Normalise | `to_article` | Turns a feed entry into an `Article` |
| Write | `write_csv` | Creates the file to label |

## Design choices

**One shape for every article.** Feeds use RSS or Atom. Some give the full text, others a short summary. `feedparser` hides part of these
differences. The `Article` class, built with Pydantic, guarantees the rest: a valid link, a real date or nothing, plain text without HTML.
The code that comes after never needs to know which feed an article comes from.

**Six articles per feed.** When the script was written, one feed listed 91 articles and others 10. Without a limit, the largest feeds would
dominate the labels.

**Short summaries.** The text is cut at 600 characters. That is enough to judge an article, and it keeps the file readable.

**A broken feed does not stop the run.** It is logged and skipped, and the other feeds are still collected. An article without a valid link
is skipped the same way.

**The script refuses to overwrite its output.** Labels are manual work, and running the script twice must not erase them. To start again,
rename or delete the file.

**Feed content is untrusted.** A title starting with `=` could run as a formula in a spreadsheet, so the script adds an apostrophe in front
of it. The same caution will matter more once a model reads these texts.

**A CSV made for a French Excel.** It uses semicolons, and a marker at the start of the file (the BOM) so that accents display correctly.

## The Docker image

**Dependencies are installed before the code is copied.** Docker builds an image in layers, and reuses a layer when nothing it depends on
has changed. Editing `collect.py` does not reinstall the dependencies.

**The program does not run as root.** It uses a `scout` user, which limits what it could do if something went wrong.

**The data lives outside the container.** `--rm` deletes the container after each run. The `-v` option connects the `data/` folder of the
computer to the one in the container, so the CSV file stays.

**Docker does not protect against everything.** It isolates the computer from the program. It does not stop an article from manipulating a
model: for that, the protection is to limit the tools and secrets the agent receives.

## Limits

- The set is a snapshot. Rare publishers contribute old articles, frequent ones only the last few days.
- Some feeds repeat a sentence in every summary ("The post ... appeared first on ..."). It is left as is for now.
- On Linux, the `scout` user of the container needs write access to the `data/` folder. Docker Desktop handles this on Windows.
- `data/` is ignored by Git: the repository is public, and the file contains text written by others.
