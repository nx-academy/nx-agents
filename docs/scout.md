# Scout

Scout does my tech watch. It reads RSS feeds, picks the few articles worth my time, summarises them and avoids duplicates. Its output feeds
two formats on NX: the Feed (short news items with my commentary) and the Récap (a digest).

**Scout finds, sorts and summarises. I write the commentary.**

Status: design. No code yet.

## Version 1: the sorter

A pipeline with a model inside, not an agent yet.

1. Read the feeds listed in a configuration file.
2. Drop the links already seen.
3. Ask the model to score each remaining article against the editorial line, with a structured output.
4. Write the five best to a Markdown file, in French: title, link, summary, and the reason it was picked.

**Done when** I have used it for two weeks, and its choices have been compared with my own labels.

What I learn: model calls, structured outputs, evaluation.

## Version 2: the investigator

The first real agent: the model decides which tool to call, and when to stop. I write the loop by hand.

| Tool | Purpose |
| --- | --- |
| `read_article` | Read a full article |
| `search_history` | Check whether a topic was already covered |
| `search_nx_contents` | Find related content on NX |

**Done when** it catches the same story told by two different sources, and never exceeds its turn limit.

What I learn: tool calling, the agent loop, stopping conditions.

## Later

- **Version 3**: suggest what to do with a topic (Feed, Récap, update a page, personal reading) and keep my feedback.
- **Version 4**: run once a week. GitHub Actions runners are wiped after each run, so the history will need to live elsewhere.

## Before writing code

- [ ] List 5 to 10 feeds.
- [ ] Write the editorial line: three topics I want, three I refuse. No anxiety-driven news that everyone already covers.
- [ ] Label 30 to 50 articles by hand, "keep" or "drop".

## Open questions

- Which model provider?
- Where does the history live: a local SQLite file, or something else?
