# Scout

Scout does my tech watch. It reads RSS feeds, picks the few articles worth my time, summarises them and avoids duplicates. Its output feeds
two formats on NX: the Feed (short news items with my commentary) and the Récap (a digest).

**Scout finds, sorts and summarises. I write the commentary.**

Status: version 1 works ([scoring](scout-score.md), [bulletin](scout-bulletin.md)). Next: use it for two weeks.

## Version 1: the sorter

A pipeline with a model inside, not an agent yet.

1. Read the feeds listed in a configuration file. A broken feed is logged and skipped, it does not stop the run.
2. Drop the links already seen.
3. Ask the model to score each remaining article against the editorial line, with a structured output. It only sees what the feed provides:
   the title and the summary, sometimes the full text.
4. Apply the limit on widely covered or anxiety-driven news: at most 1 out of the last 10 selected articles. The model flags these articles,
   the code counts them.
5. Write the five best to a Markdown file, in French: title, link, summary, and the reason it was picked.

**How I measure it**: on my labelled articles, how many of its five picks I would have kept, and how many of my "must" articles it found.

**Done when** I have used it for two weeks, and its choices have been compared with my own labels.

What I learn: model calls, structured outputs, evaluation.

## Version 2: the investigator

The first real agent: the model decides which tool to call, and when to stop. The loop is written by hand, without a framework.

| Tool | Purpose |
| --- | --- |
| `read_article` | Read a full article |
| `search_history` | Check whether a topic was already covered, even by another source |
| `submit_topic` | Record a selected topic, with its sources and the reason it was picked |

The limits come with the loop: maximum number of turns, maximum cost per run, and a log of every model and tool call.

Once this works, add one tool at a time and measure what it brings: `search_nx_contents` (find related content on NX), then `search_web` and
`read_github_release`.

**Done when** it catches the same story told by two different sources, and never exceeds its turn limit.

What I learn: tool calling, the agent loop, stopping conditions.

## Version 3: the editorial assistant

Scout suggests what to do with a topic: Feed, Récap, new article, update of an existing page, or personal reading. I accept or reject each
suggestion and say why. This feedback is kept and used in the next runs.

Scout never publishes. After my approval, I publish, or a separate script does.

What I learn: human in the loop, personalisation.

## Ideas for later

Not planned. Real use will tell which ones are worth building.

- **Scheduled runs**, once a week. GitHub Actions runners are wiped after each run, so the history will need to live elsewhere.
- **Source discovery**: suggest new feeds, follow a topic over several days.
- **Several specialised agents**: only if they measurably beat a single one.

## Before writing the sorter

- [x] List 5 to 10 feeds (see `scout/feeds.toml`).
- [x] Write the script that collects their articles into a file to label (see [how it works](scout-collect.md)). No model involved.
- [x] Write the editorial line (see `scout/editorial_line.md`).
- [x] Label 30 to 50 articles by hand: "must", "keep" or "drop".

## Open questions

- Where will the history live once Scout runs on a schedule? For now, it is a local SQLite file.
