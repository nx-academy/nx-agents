# Article ideas

Ideas for NX articles that come from building these agents. The articles themselves are written elsewhere, in French.

## My scores were excellent, until the first new articles

Status: idea. Source: Scout, version 1.

**The angle.** I built a tool that picks articles for me with a model. On the 66 articles I had labelled by hand, its five best choices were
all good. Then I ran it on 28 articles it had never seen:

| Article | First score | After the fix |
| --- | --- | --- |
| French startups in difficulty (exactly what I wanted) | 3 | 6 |
| Hospitals in Uganda | 7 | 2 |
| French cheese and American law | 6 | 2 |

**What the reader learns.** A good result on the examples used to write the rules proves little. Only new examples count.

**Possible outline**

1. The need: too many articles, not enough time.
2. Label articles by hand before writing a prompt, and compare each result with chance.
3. The good scores, then the first real run.
4. The cause: one vague sentence in the editorial line, not the model or the code.
5. The limit of the fix: it was checked on the same 28 articles, so it needs new ones too.

**Also worth telling**

- It is not an agent yet. It is a pipeline with a model inside: no loop, and no tool the model can decide to call.
- The model judges, the code counts. A quota belongs in code, because code applies it the same way every time.
- A logical idea that failed: a final where the model compares the best articles. It did no better than chance at finding my favourites, and
  one model favoured the top of the list.
- Asking for JSON does not guarantee a complete JSON.

**Sources in this repository**: [scoring](scout-score.md), [bulletin](scout-bulletin.md), [editorial line](../scout/editorial_line.md).

## My agent passed its tests, and read the same page 11 times

Status: idea. Source: Reviewer, version 1.

**The angle.** I wrote my first agent loop by hand. The tests passed. On the first real run, it opened the same page 11 times, spent 435,229 tokens
and found nothing. I wanted to blame the model or the prompt. The log showed three faults, all in my code:

| What I saw | The cause | The correction |
| --- | --- | --- |
| The analysis starts again at each turn | The loop did not send the thinking of the model back to it | Send it back with the conversation |
| The same page, again and again | The tool never said where the section was | Announce the sections of a long page, refuse to send a part twice |
| Good models that report nothing | My limit for one answer cut their thinking | Raise it from 4,000 to 16,000 tokens |

After that, two models out of three found the three known errors of the sheet, in 5 turns.

**What the reader learns.** When an agent goes round in circles, read its log before changing the prompt. What a tool answers is also a prompt.

**Possible outline**

1. What an agent is: in a pipeline, the code chooses the path. In an agent, the model does, and the code sets the limits.
2. The loop, in less than 100 lines of Python.
3. The first run, and how limits saved the bill.
4. The three faults, found one by one in the log.
5. What is still fragile: one run per model, and start pages chosen when the errors were already known.

**Also worth telling**

- A model remembers nothing: the code sends everything again at each turn, so a page read early is paid many times.
- A real quote can prove something false. One model used an exact sentence of the official documentation to report a mistake that was not one.
- Writing the test cases found real errors on my website before the agent existed.

**Sources in this repository**: [the loop](reviewer-loop.md), [reading a page](reviewer-pages.md), [reporting an issue](reviewer-issues.md).

## I compared my agent with one simple call

Status: idea. Source: Reviewer, version 1. Stronger if [the combination of both](roadmap.md#suspect-then-prove) works.

**The angle.** My agent reads the official documentation to find errors in my technical sheets. I compared it with one call to the same model, without
any tool. The agent found 33 errors of 39, the simple call 30, with about 7 times fewer tokens.

**What the reader learns.** Compare an agent with the simplest solution before trusting it. The score alone does not say what the agent is for: here, it
is mostly the proof, and not the knowledge.

**Possible outline**

1. The agent, and its good score.
2. The comparison: same model, same rules, no tools. My guess before the run: 29 to 31 errors of 36. The result: 27, then 28 with a second chance.
3. They do not miss the same errors. The simple call even found one that nobody knew.
4. Why ask for a proof, and what it may hide.
5. The combination: one call suspects, the agent proves. To be written once it is measured.

**Sources in this repository**: [the evaluation](reviewer-evaluation.md).
