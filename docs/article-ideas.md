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
