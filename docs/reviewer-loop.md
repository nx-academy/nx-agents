# Reviewer: the agent loop

The third brick of [Reviewer](reviewer.md), and the one that makes it an agent: **the model chooses the next action, the code runs it.**

## Run it

Create a `.env` file at the root of the repository with `SCW_SECRET_KEY=...`. Then, in PowerShell:

```powershell
docker build -t nx-reviewer reviewer
mkdir -Force data/reviewer/runs
docker run --rm --env-file .env -v "${PWD}/reviewer/cases:/app/sheets:ro" -v "${PWD}/data/reviewer/runs:/app/runs" nx-reviewer python review.py bien-gerer-secrets-docker.md
```

Add `--model <name>` to try another model. Each run writes two files in `data/reviewer/runs/`: a report in French (`.md`) and a log of every
model call and every tool call (`.jsonl`).

## The loop (`agent.py`)

```text
        +--------------------------------------------+
        v                                            |
conversation -> model -> tool call? -- yes -> run it, add the result
                              |
                              no -> finished
```

A model remembers nothing between two calls. The code sends the whole conversation again at each turn, so a page read at turn 2 is paid again at
every following turn.

The run stops when the model answers without calling a tool, or when the code decides: 30 turns, 400,000 tokens, an answer cut in the middle, or
an error of the API. In these last cases, the report says that the review is incomplete, and keeps the issues already found.

**Two kinds of errors.** The model can get around a page that does not exist, so it receives the error. It can do nothing about a wrong API key,
so the program stops.

## What the first real run taught me

The tests passed, and the agent was useless: it read the same page 11 times, until it reached the token limit. The log showed two causes, both
in my code.

- **The thinking was lost.** The API separates the thinking of the model from its answer, and the loop did not send it back. The model started its
  analysis again at each turn, without knowing why it had opened the page.
- **The tool led to a dead end.** The model asked for the section `#arg`, always received part 1 of 6, and nothing said where this section was.
  Now, the first part lists the sections of the others, and a part already given is not sent again.

One run of each version, on the same sheet with gpt-oss-120b:

| Version | Turns | Tokens | Finished |
| --- | --- | --- | --- |
| First version | 15 | 435,229 | No |
| With the thinking only | 10 | 161,161 | Yes |
| With the better tool only | 16 | 242,972 | Yes |
| With both | 8 | 87,879 | Yes |

**When an agent goes round in circles, read its log before changing the prompt.** The answer of a tool is also a prompt.

## Three models on the same sheet

With both corrections, one run each, on the three known errors of `bien-gerer-secrets-docker.md`:

| Model | Errors found | False alarms | Turns | Tokens |
| --- | --- | --- | --- | --- |
| deepseek-v4.1-flash | 3 of 3 | 0 | 5 | 89,714 |
| glm-5.3 | 3 of 3 | 0 | 5 | 138,688 |
| gpt-oss-120b | 0 of 3 | 1 | 9 | 143,877 |

- **A limit can look like a bad model.** An answer was first limited to 4,000 tokens, including the thinking. It cut deepseek and glm before
  they could report anything. The limit is now 16,000.
- **A real quote can prove something false.** gpt-oss-120b reported that secrets do not work with Compose, with an exact quote from the Swarm
  page. The checks of the code accepted it, as expected: they check the quotes, not the reasoning.

## Limits

- **These results are flattering.** The start pages include the license of Vault and the releases of Node.js, which prove two of the three
  errors. They were added because these errors were known. The sheet on Docker networks, kept aside, will be a fairer test.
- One run proves little: the same model can follow another path next time.
- The comparison with a simple call, without tools, is not done yet. See [the evaluation](reviewer-evaluation.md).
