# Reviewer: reporting an issue

The second brick of [Reviewer](reviewer.md): the `report_issue` tool. The model calls it when it thinks it has found a problem. There is still
no model here.

**The tool checks that the quotes are real. It does not check that the agent is right.** That is my job when I read the report.

## The checks (`issues.py`)

| Check | What it prevents |
| --- | --- |
| `quote` is in the sheet | Criticising a sentence I never wrote |
| `source_url` was read during this run | Giving a source from memory |
| `source_quote` is in this page | Inventing a proof |
| Quotes have between 10 and 600 characters | A single word, which exists everywhere, or half of the sheet |
| `kind` is `wrong` or `outdated` | A value that the evaluation cannot count |
| The passage is not already reported | Counting the same report twice |

When a check fails, nothing is recorded. The tool returns every problem at once, so the model can correct them in one turn.

## Design choices

**Formatting is ignored, words are not.** Line breaks, bold, backticks, links and the shape of quotation marks do not matter: models often
copy a passage without them. One different word is enough to refuse. Otherwise, a model could adapt a quote until it proves its point.

**The proof comes before the problem.** In the definition given to the model, the two quotes come first, then the explanation. As in Scout,
a model writes in order: it should look at the facts before it concludes.

**The descriptions of the fields are part of the prompt.** The definition of the tool will be generated from the `Issue` class, so the model
reads them.

## Limits

- Two different quotes about the same problem are both accepted. Refusing them could hide a second problem in the same paragraph.
- A real quote can support a false conclusion, for example when two official pages seem to contradict each other.
