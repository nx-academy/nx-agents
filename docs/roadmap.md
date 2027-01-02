# Roadmap

The agents and pipelines I may build after Scout and Reviewer, in the order I plan to build them. These are ideas, not designs: each one gets its
own document when its turn comes.

**One at a time.** Each tool needs test cases and maintenance, so I start a new one only when the previous one is really useful to me.

| Order | Idea | Shape | Starts when |
| --- | --- | --- | --- |
| 1 | [Finish Reviewer, version 1](reviewer-evaluation.md#next) | Agent | Now |
| 2 | Corrector | Pipeline | The issues of Reviewer are reliable |
| 3 | Tester | Script, then maybe an agent | The Corrector works |
| 4 | Style reviewer | To be decided | I have collected texts that sound like me |
| 5 | Course designer | Agent | The others are reliable on their own |

## Corrector

Takes an issue found by Reviewer **that I have accepted**, and opens a pull request on the website.

```text
Reviewer reports -> I accept or refuse -> a model rewrites the passage -> the code applies it and opens the pull request -> I merge
```

- A pipeline is probably enough, because the steps are always the same. The model only writes the new passage.
- It needs the issues as data (JSON), not only as a report.
- Its GitHub token is limited to the website repository, and `main` is protected, so it cannot publish alone.
- Start small: one accepted issue, one pull request.

## Tester

Runs the commands and examples of a sheet, records what works, and suggests a change when something fails. It checks **the existing sheets** as
well as the corrections.

- Why: running an example showed that Compose refuses a volume that is not declared. No official page saying it was found, so Reviewer may miss
  this error.
- Start with a script. An agent is useful if an example must be completed or repaired before it can run.
- The sandbox is the hard part. Testing Docker commands from a container often means giving it access to my Docker, so in practice to my computer.
  A disposable machine, such as a GitHub Actions runner, looks safer.

## Style reviewer

The need: my sheets and articles do not always sound like me. The first idea was an agent that writes for me. The risk is a good imitation without
my experience, while my stories and opinions are what make a text mine.

So the first version reviews instead of writing: I write a draft, even a rough one, and it shows what does not sound like me, with a suggestion.

- It needs five to ten texts that I wrote **alone** and that I like.
- To evaluate it, I compare two versions without knowing which one comes from it.

Open question: when a sheet does not sound like me, is it because an AI wrote part of it, or because I write differently in this format? In the
first case, I should first change how I work with the AI.

## Course designer

Helps me create new courses. Later, it could coordinate other agents.

- Start with one agent and one task, for example suggesting the outline of a course.
- Coordinate several agents only when each one is reliable alone, because their errors add up, and only if it measurably beats a single agent.

## Suspect, then prove

A possible next version of Reviewer, in two steps. When to start it is not decided:

```text
One call without tools lists what looks wrong -> the agent looks for a proof of each suspicion -> only the proved issues are reported
```

- Why: on the same sheets, [the two do not miss the same errors](reviewer-evaluation.md#is-the-agent-better-than-one-simple-call). The simple call
  sees errors that the agent never reports, and the agent proves what it reports.
- The suspicions without a proof could go in a separate list, for me to check, instead of being lost.
- The risk: the agent may try to defend a suspicion instead of checking it, and prove something false with a real quote.
- To measure it, compare it with version 3 of the agent, on new sheets too. The current ones gave the idea, so they cannot prove it alone.
- Start by reading the logs of the [exam](reviewer-evaluation.md#the-exam) that version 1 did not pass, then prepare new sheets for the next one.

## Link checker

Not planned yet. Finds the links of the sheets that no longer lead to the right page.

- A script is probably enough for the pages that no longer exist.
- The hard case is a link that still works, but now leads to another page. Reviewer saw one: a page about bind mounts that became the summary of a
  course.
