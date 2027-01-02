# Reviewer: the evaluation

The fourth brick of [Reviewer](reviewer.md): measure it on sheets whose errors are known, change one thing, and measure again.

**Result so far**: version 3 with deepseek finds 33 of 39 known errors, with one false alarm in 12 reviews. One simple call
without tools finds 30. These sheets were used to improve the agent, so its number is flattering: on the two sheets kept aside, it finds 7 of 12
and [does not pass its exam](#the-exam).

## Run it

From the root of the repository, in PowerShell:

```powershell
docker build -t nx-reviewer reviewer
docker run --rm --env-file .env -v "${PWD}/reviewer/cases:/app/sheets:ro" -v "${PWD}/data/reviewer/runs:/app/runs" nx-reviewer python trials.py v4
```

`v4` is the name of the series. **Use a new name after each change of the agent**: the script does not check it, and a series must measure only one
version. Add `--models`, `--sheets` or `--trials` to run less.

Each trial is saved in `data/reviewer/runs/<name>/`, ignored by Git. A saved trial is not run again, so the same command finishes an interrupted
series, or scores it again for free after a correction of the known errors.

## How it works

| Step | File | What it does |
| --- | --- | --- |
| Run | `trials.py` | Runs the agent 3 times on each sheet, and saves the log, the issues and the pages |
| Score | `evaluate.py` | Compares the place of each issue in the sheet with the known errors |
| Explain | `evaluate.py` | Says why an error was missed |
| Read | `a-relire.md` | Shows the reasons of the agent, to be judged by hand |

An issue is **found** if it overlaps a known error, a **duplicate** if this error is already found, and **to read** otherwise. One issue finds one
error at most. The code compares places, not reasons: an agent can show the right sentence for a bad reason.

| Why an error was missed | Where to look first |
| --- | --- |
| `page not opened` | The choice of the claims, the start pages, the links |
| `part not read` | The outline of the long pages |
| `proof read` | The prompt or the model |
| `report refused` | The checks of `report_issue` and their messages |
| `proof changed` | The test case: the documentation has changed |

## The three versions

Four sheets, 13 known errors, 3 trials each, on 1 January 2027. All the series are scored with the same known errors. The last one,
`restart-to-update-code`, was added on 2 January: no series of this table had found it.

| Version | Commit | What changed |
| --- | --- | --- |
| v1 | `e19fb42` | The first agent |
| v2 | `354fa22` | Prompt: report at once, give up a claim after two or three pages |
| v3 | `fe280ba` | Code: 10 reads at most, a second chance after a cut answer. Prompt: which simplifications to report |

| | deepseek v1 | v2 | v3 | glm v1 | v2 | v3 |
| --- | --- | --- | --- | --- | --- | --- |
| Errors found, of 39 | 29 | 30 | **33** | 21 | 24 | 29 |
| Finished reviews, of 12 | 10 | 7 | **11** | 8 | 11 | 11 |
| False alarms | 1 | 1 | 1 | 0 | 0 | 0 |
| Tokens per review | 206,892 | 208,293 | 157,553 | 139,086 | 144,969 | 129,038 |
| Cost of the series | €1.64 | €1.66 | **€1.32** | €3.85 | €3.79 | €3.52 |

The models are `deepseek-v4.1-flash-1214` and `glm-5.3`. The costs are estimates: list prices before tax, found through a search and not checked on
an invoice, without the discount for cached tokens.

**Choice: version 3 with deepseek.** It finds more errors than glm, for less than half of the price. glm uses fewer tokens, but each one costs more.

## What I learned

- **A rule in a prompt is a request, a rule in the code is a guarantee.** In v2, the prompt asked to give up a claim after two or three pages.
  On the sheet about volumes, deepseek still read 17 to 20 pages and never finished. In v3, with a budget announced after each read, it read 9 or 10
  and finished every time. No read was refused: knowing what was left seems to be enough.
- **A cut answer loses everything that was not reported.** glm had seen the errors of a sheet, and was cut before reporting them: 0 of 3.
- **A cause is where to look, not the answer.** "Page not opened" looked like a failed search. The logs showed that the agent had seen the
  error, then decided that it was not worth reporting.
- **The labels can be wrong too.** An issue was added to the known errors, then removed: the sentence was clumsy, but the next one in the sheet
  explained it correctly.
- **Two errors more can be luck.** The 39 are 13 errors seen 3 times, and the same version does not find the same errors each time.

## Is the agent better than one simple call?

`simple.py` sends the same sheet to the same model, once, without tools or documentation. The rules about what to report are the same, except one:
"a page contradicts it" becomes "you are sure". It gives no source, because a model that has read nothing could only invent one.

```powershell
docker run --rm --env-file .env -v "${PWD}/reviewer/cases:/app/sheets:ro" -v "${PWD}/data/reviewer/runs:/app/runs" nx-reviewer python simple.py simple-v3
```

Four sheets, 3 trials each, with deepseek, on 2 January 2027. `simple-v2` adds a second chance after a cut answer, as the agent has:

| | simple-v1 | simple-v2 | Agent v3 |
| --- | --- | --- | --- |
| Errors found, of 39 | 29 | 30 | **33** |
| Finished reviews, of 12 | 9 | 10 | 11 |
| False alarms | 1 | 0 | 1 |
| Tokens per review | 13,073 | 20,896 | 157,553 |
| Proof checked by the code | No | No | Yes |

**The agent wins, but not by much.** They do not miss the same errors:

| Error | simple-v1 | simple-v2 | Agent v3 |
| --- | --- | --- | --- |
| `node-20`, on two sheets | 2 of 6 | 3 of 6 | 6 of 6 |
| `vault-license` | 1 of 3 | 0 of 3 | 3 of 3 |
| `compose-secret-in-memory` | 1 of 3 | 2 of 3 | 3 of 3 |
| `data-lost-on-restart` | 2 of 3 | 2 of 3 | 0 of 3 |
| `restart-to-update-code` | 2 of 3 | 2 of 3 | 0 of 3 |

The seven other errors are found every time by both.

- **The model already knows most of the answers**, even the change of PostgreSQL 18. I expected the documentation to help with recent changes. These
  sheets do not show it, and probably contain no change more recent than the training of the model.
- **What the agent brings is the proof and the regularity.** I check a quote, instead of searching by myself. It costs 7 to 12 times more tokens.
- **Part of the gap comes from cut answers, not from knowledge.** Without tools, the model often repeats the same sentence until the limit:
  7 reviews of 12 were cut at least once in `simple-v2`.
- **Asking for a proof may also hide errors.** The simple call reports the two errors about restarting a container, the agent never does.

**Choice: keep the agent.** Combining both is an [idea for later](roadmap.md#suspect-then-prove).

`restart-to-update-code` was unknown before this comparison: the simple call found it, and a test confirmed it. Adding it to the known errors favours
the simple call a little. Without it, the scores are 27, 28 and 33 of 36.

## The exam

The two sheets kept aside, 3 trials each, with version 3 and deepseek, run once on 2 January 2027. The result needed to pass was written and
committed before (`17bba4a`).

| | Needed | Exam | Same agent, sheets used to improve it |
| --- | --- | --- | --- |
| Errors found | 8 of 12 | **7 of 12** (58%) | 33 of 39 (85%) |
| False alarms | 2 at most in 6 reviews | 1 | 1 in 12 reviews |
| Finished reviews | | 5 of 6 | 11 of 12 |
| Tokens per review | | 107,550 | 157,553 |

**Version 3 did not pass**, by one error. The false alarms stay rare, but it misses more errors on sheets it has never seen. One error more or less
can be luck, and four known errors are few, so the exact score is uncertain. The reason of the missed errors is not known yet.

**What it means for version 1**: a reported issue is worth reading, but a review without issues does not prove that a sheet is correct. The logs of
the exam are still closed. Opening them is the first step of the next version, and it will need new sheets for its exam.

## A real sheet, corrected

On 2 January 2027, the sheet on Docker volumes was still online with its four known errors. The corrections are in a
[pull request](https://github.com/nx-academy/nx-academy.github.io/pull/429).

| Error | Found by the agent v3 | Found by the simple call |
| --- | --- | --- |
| `postgres-volume-path` | Yes | Yes |
| `undeclared-volume` | Yes | Yes |
| `data-lost-on-restart` | No | Yes |
| `restart-to-update-code` | No | Yes |

- **Each correction was tested, not only read.** The published example with PostgreSQL stopped at startup. The new one keeps its data when the
  container is deleted and created again.
- **Look for the same error elsewhere.** Another sheet uses the same path, but with `postgres:16`, where it is correct.

## Is it the model or the prompt?

To find out, `gpt-6.2-sol` ran the agent of v2, 3 times on two sheets, through an adapter (`8c82a16`, removed since). It cost $3.40 at most.

| gpt-6.2-sol | Volumes | JavaScript |
| --- | --- | --- |
| Errors found | 12 of 12 | None to find |
| Other issues | 3 | 15 |
| Finished reviews | 0 of 3 | 3 of 3 |

Both matter. With the same prompt and the same proof in the conversation, it reported an error that the two other models ignored almost every time.
But it also reported many details that are exact and useless to a beginner, and it did not finish the sheet on volumes either.

I stay with Scaleway for now.

## Limits

- **The error `data-lost-on-restart` is never found** by the agent with deepseek or glm. They often see it, then excuse it as a
  simplification, or look for a page that says it more directly. The rule added in v3 did not help.
- v3 changed several things at once. Each one has its own sign in the logs, but the total cannot be shared between them.
- Only one deepseek trial per sheet of v3 was read by hand. The 11 reasons are good, but one announces a wrong consequence: with PostgreSQL 18,
  the container stops at startup, the data is not lost silently.
- The rules were written after reading the logs of these four sheets.

## Next

What is left to finish version 1, in this order. The prompt and the tools no longer change: version 3 with deepseek is the one to examine.

- [x] **Read the reasons** in `data/reviewer/runs/v3/a-relire.md`, and tick the good ones. I do it. One deepseek trial per sheet was enough.
- [x] **Compare with one simple call**: [the agent is better, but not by much](#is-the-agent-better-than-one-simple-call).
- [x] **Run the two sheets kept aside**, once, with version 3 and deepseek, 3 trials each: [not passed](#the-exam).

  ```powershell
  docker run --rm --env-file .env -v "${PWD}/reviewer/cases:/app/sheets:ro" -v "${PWD}/data/reviewer/kept_aside:/app/kept_aside:ro" -v "${PWD}/data/reviewer/runs:/app/runs" nx-reviewer python trials.py exam --exam
  ```

  **Passed if** it finds at least 8 of 12 errors, with 2 false alarms at most in the 6 reviews. I chose this on 2 January 2027, before the run.

  `--exam` shows **only the totals**: no quote, no error id, no reading file. It refuses to start if these sheets were used in another series. The
  coding agent must not open `data/reviewer/kept_aside/`, nor the logs of this run in `data/reviewer/runs/exam/`.
  If the result is bad, write it as it is. After a correction, these sheets can no longer be used as an exam: new ones are needed.
- [ ] **Correct a real sheet** of NX with a report of Reviewer: [the sheet on Docker volumes](#a-real-sheet-corrected). To tick when the
  [pull request](https://github.com/nx-academy/nx-academy.github.io/pull/429) is merged.
- [x] **Tidy up**: the OpenAI experiment is removed, and the documents are up to date.

Decisions already made:

- Broken links are not the job of Reviewer. A separate tool may check them, see the [roadmap](roadmap.md#link-checker).
- An unsupported version is `outdated`, even if it was supported when the sheet was written. The prompt does not say it yet.
- A function without `return` "returns `undefined`" is an acceptable simplification: reporting the arrow functions is a false alarm.
