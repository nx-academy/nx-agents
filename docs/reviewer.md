# Reviewer

Reviewer checks the technical sheets ("fiches") of NX. It reads one sheet, compares its claims with the official documentation, and reports
what is wrong or out of date.

**Reviewer finds and proves. I decide and correct.**

Status: version 1 is finished, except for one pull request to merge. The agent runs ([reading a page](reviewer-pages.md), [reporting an issue](reviewer-issues.md), [the loop](reviewer-loop.md)) and is [measured on four sheets](reviewer-evaluation.md). It was compared with a simple call. It [did not pass its exam](reviewer-evaluation.md#the-exam) on the sheets kept aside, by one error. The name can still change.

## Why this agent

NX has about 30 sheets, on Docker, GitHub Actions, JavaScript, the cloud and more. They contain versions, commands and claims that age. Reading
them all again with the documentation open is slow, so it does not happen.

## Why an agent, and not a pipeline

In Scout version 1, the code decides every step. Here, the steps depend on the sheet: which claims are worth checking, which page to open,
whether that page is enough, and when to stop. The model makes these decisions, so this is my first real agent.

What I learn: tool calling, the agent loop, stopping conditions. The loop will also be useful for version 2 of Scout.

## Version 1: one sheet

I give it one sheet. It writes a Markdown report, in French.

### The loop

Written by hand, without a framework:

1. Send the goal, the sheet and the list of tools to the model.
2. If the model asks for a tool, the code runs it and adds the result to the conversation.
3. Start again, until the model says it has finished or a limit is reached.

### The tools

The sheet is given at the start, so reading it does not need a tool.

| Tool | Purpose |
| --- | --- |
| `read_doc_page` | Read a page of an official documentation, from a list of allowed sites |
| `report_issue` | Record one problem, with its proof |

A search tool is missing on purpose. The model starts from:

- the links in the "Ressources" section of the sheet,
- one or two **start pages** for each allowed site, given with the goal,
- the links of the pages it reads.

The start pages fill a gap: a sheet does not always link to the page that proves an error. The sheet on Docker secrets uses `node:20`, but
has no link to Node.js.

| Site | Start page |
| --- | --- |
| Docker | `https://docs.docker.com/` |
| Node.js | `https://nodejs.org/en/about/previous-releases` |
| GitHub Actions | `https://docs.github.com/en/actions` |
| JavaScript | `https://developer.mozilla.org/en-US/docs/Web/JavaScript` |
| PostgreSQL image | `https://raw.githubusercontent.com/docker-library/docs/master/postgres/README.md` |
| Vault | `https://raw.githubusercontent.com/hashicorp/vault/main/LICENSE` |

This list is a first draft, it will grow with the sheets. On a site where anyone can publish, such as GitHub, allow only the address of the
project, never the whole site.

If this is not enough, the tests will show it, and a search tool can be added then.

### What an issue contains

| Field | Check made by the code |
| --- | --- |
| `quote`: the exact passage of the sheet | It must exist in the sheet, and not be already reported |
| `problem`: what is wrong, in French | |
| `kind`: `wrong` or `outdated` | One of the two values |
| `source_url`: the page that proves it | The agent must have read it during this run |
| `source_quote`: the exact passage that proves it | It must exist in that page |
| `suggestion`: a possible correction, in French | |

If a check fails, the tool returns an error and the model can try again. **An issue without a proof is not reported.**

These checks prove that the quotes are real. They do not prove that the reasoning is right: that is still my job.

**Official pages can seem to contradict each other.** About secrets, the Compose page describes a file mounted from the computer, while a
Compose example on the Swarm page says that secrets "are managed in memory". An agent that reads only the second page can defend a false
claim with a real quote.

### The limits

- Maximum number of turns, and maximum number of tokens per run. The first values are chosen after a few real runs.
- Long pages are given in parts, because everything the model reads stays in the conversation and costs tokens at every turn.
- A log of every model call and every tool call.
- When a limit is reached, the report is still written, and says that the review is incomplete.

### Safety

- **Read only.** It cannot change a sheet, open a pull request or publish.
- **Allowed sites only**, checked again after each redirect. Otherwise a page could send the agent anywhere, including to my local network.
- **Pages are untrusted data.** They may contain instructions aimed at the model.
- The sheets are read from a local copy of
  [nx-academy.github.io](https://github.com/nx-academy/nx-academy.github.io), in `src/pages/fiches/`, mounted read-only in the container.

## How I measure it

About 10 to 20 known errors, with two origins:

- **Planted errors**: copies of correct sheets where I change a fact (a wrong option, a wrong port, a reversed explanation).
- **Real errors** that I have confirmed in the current sheets.

And at least two sheets that I have checked and that contain no error, to count false alarms.

| Measure | Question |
| --- | --- |
| Errors found | How many of the known errors does it report? |
| False alarms | How many reports are wrong? Too many, and I will stop reading them |
| Cost | How many turns and tokens per sheet? |

**Compare with one simple call**: the same sheet and the same question, without tools. If the agent does not do better, it is not worth its
complexity.

**Keep some cases aside.** Scout looked excellent on the examples used to write its rules, then failed on new ones. A third of the cases must
never be used to improve the prompt.

**Done when** it finds most of the known errors in the cases kept aside, with few false alarms, and has helped me correct a real sheet.

### The sheets

| Sheet | Known errors | Use |
| --- | --- | --- |
| `bien-gerer-secrets-docker.md` | 3 real | Improve the prompt |
| `declencher-workflow-github-actions.md` | 5 planted, 1 real | Improve the prompt |
| `bien-utiliser-volumes-docker.md` | 4 real | Improve the prompt |
| `les-retours-de-fonction-en-javascript.md` | None | Improve the prompt (false alarms) |
| `bien-gerer-reseaux-docker.md` | 4, prepared by me | **Kept aside** |
| `gerer-secrets-github-actions.md` | None | **Kept aside** (false alarms) |

Each case is a copy of the sheet and a TOML file with the expected errors, in `reviewer/cases/`. The sheet on Docker networks is in
`data/reviewer/kept_aside/`, ignored by Git. The coding agent helps write the prompt, so it must not open this folder. The evaluation shows
only the totals for the two sheets kept aside.

One error of the sheet on volumes was found by running the example. Its proof in the documentation is indirect: the page says where a volume is
defined, not what happens without it. It was first counted separately, then with the others, because every trial had received this page.

**An old version is not an error** if it is still supported and works. Otherwise, the agent would report every version number.

### The evaluation

The plan is below, the [results are here](reviewer-evaluation.md).

An agent can be judged in two ways:

- **The result**: did it find the errors? This is the score.
- **The path**: did it call the right tools? This explains the score. It is not a score, because several paths can be good.

For each model, run every sheet used to improve the prompt several times, because one run proves little. Then show:

| Measure | How |
| --- | --- |
| Errors found | The quote of an issue overlaps a passage of a known error. Errors with `provable = false` are counted separately |
| False alarms | Every other issue. Read them by hand: some may be real errors that nobody knew |
| Right reason | Overlapping is not enough: read the proof of the errors found, at least the first times |
| For each missed error | Was the page that proves it opened? If not, the search failed. If yes, the reasoning failed |
| Path | Turns, tokens, refused issues, pages asked twice, reviews that did not finish |

Then run the comparison with one simple call, without tools. The two sheets kept aside are used last, once, with the chosen model and prompt,
and only their totals are shown.

The case on Docker networks is complete. At my request, a coding agent added its proofs on 1 January 2027, at the very end of a session. From now
on, the rule applies again: a session that works on the prompt or the tools must not open `data/reviewer/kept_aside/`.

## First sheet

`bien-gerer-secrets-docker.md`, as it was in commit `a2ef87d` of the website: medium length, with four links to official documentation. It
contains three real errors, confirmed on 31 December 2026. They are the first test cases:

| Passage of the sheet | Kind | What is wrong | Proof |
| --- | --- | --- | --- |
| `FROM node:20` | `outdated` | Node.js 20 is no longer supported | [Node.js releases](https://nodejs.org/en/about/previous-releases): v20 has the status "EOL" |
| "HashiCorp Vault, la référence open source" | `outdated` | Since version 1.15, Vault uses the Business Source License, which is not open source | [Vault license](https://github.com/hashicorp/vault/blob/main/LICENSE): "Business Source License 1.1" |
| "Ce montage vit en mémoire" | `wrong` | True with Swarm, false with the Compose example of the sheet | [Secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): "Compose delivers each secret by bind-mounting a single file into the container" |

The third one was also tested in a container: the secret is the file of the computer, mounted read-only. `docker inspect` shows this mount
and the path of the file, but not the value of the secret.

The tests must use a copy of this version, so that correcting the sheet on NX does not remove the test cases.

## Later

- **Version 2**: review all the sheets, remember past reports, and do not report again what I refused.
- Run it on a schedule, starting with the oldest sheets.
- **Correct the sheets**: take the issues I have accepted, and open a pull request on the website. Probably a pipeline, not an agent: the code
  finds the passage, one model call writes the new one, the code applies it and opens the pull request. I accept the issues before, and I
  merge after. It needs the issues as data (JSON), not only as a report, and a GitHub token limited to this repository.
- **Test the commands**: run the examples of a sheet and record which ones still work. Reviewer reads, this one would execute, so it needs an
  isolated environment. Start with a script: an agent is only useful if the examples need to be completed or repaired before they run.

## Before writing code

- [x] Confirm the passages above by reading the documentation.
- [x] Choose the sheets with errors, and plant or confirm the errors of the first two.
- [x] Plant errors in the sheet kept aside. I do it alone.
- [x] Complete its TOML file: an `id` and a proof for each error.
- [x] Choose two sheets without known errors.
- [x] Correct the doubtful passages of these two sheets, in the test copies.
- [x] Complete the list of allowed sites and start pages.

## Open questions

- Which model? Answered: `deepseek-v4.1-flash-1214`, see [the evaluation](reviewer-evaluation.md#the-three-versions).
- Should `scout/llm.py` be shared between agents, or copied? Start with a copy, and share it once both uses are clear.
