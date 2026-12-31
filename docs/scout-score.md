# Scout: scoring the articles

The second brick of [Scout](scout.md). A model scores each article against the [editorial line](../scout/editorial_line.md), and a script
compares these scores with my own labels.

## Run it

Create a `.env` file at the root of the repository with `SCW_SECRET_KEY=...`. The key needs the `GenerativeApisModelAccess` permission on
Scaleway. Then, in PowerShell:

```powershell
docker build -t nx-scout scout
docker run --rm --env-file .env -v "${PWD}/data:/app/data" nx-scout python evaluate.py mistral-small-3.2-24b-instruct-2506
```

It needs the two labelled files, `to_label.csv` and `to_label_business.csv`. It prints the results, writes each score to
`data/scores_<model>.csv`, and logs every completed call to `data/model_calls.jsonl`.

## The model call (`score.py`)

The model receives the editorial line, then the source, title and summary of one article. It answers with three fields:

| Field | Purpose |
| --- | --- |
| `reason` | One sentence, in French |
| `score` | From 0 to 10 |
| `small_dose` | True for news that is widely covered or causes anxiety |

**A score instead of yes or no.** Many articles are worth reading and a bulletin has five places. A score can rank them, a yes cannot.

**The reason comes before the score.** A model writes in order. This way it explains first and scores second, instead of justifying a score
it already gave.

**One call per article.** It is easier to debug, and a malicious article cannot influence the score of another one.

**The structure is imposed, then checked.** The API receives a JSON schema generated from a Pydantic class. This is not a guarantee: in a
first test, a model started a correct JSON, then wrote blank lines until it reached the token limit. So the code checks that the answer is
complete, then validates it again.

**The editorial line is a separate file.** The prompt loads it. Changing what Scout likes does not require touching the code.

## The evaluation (`evaluate.py`)

| Measure | Question |
| --- | --- |
| Worth reading in the top 5 | How many of the five best scores did I label `must` or `keep`? |
| `must` in the top 10 | How many of my favourites come first? |
| Ranking quality | Given one article I keep and one I drop, how often does the first score higher? |

Each one is shown next to the result of chance. When articles with the same score compete for the last places, the script counts the average.

## First results

On 66 articles (5 `must`, 24 `keep`, 37 `drop`):

| Model | Editorial line | Top 5 | `must` in top 10 | Ranking quality |
| --- | --- | --- | --- | --- |
| Chance | | 2.2 | 0.8 | 0.50 |
| gpt-oss-120b | 4 topics | 4.0 | 1.3 | 0.84 |
| deepseek-v4.1-flash | 4 topics | 4.3 | 1.5 | 0.78 |
| mistral-small-3.2 | 4 topics | 5.0 | 1.2 | 0.84 |
| mistral-small-3.2 | 5 topics | 5.0 | 0.7 | 0.87 |
| mistral-small-3.2 | 5 topics, tech must be the main subject | 5.0 | 0.9 | 0.89 |

The fifth topic, "useful finds", was added because all three models rejected two of my favourites: a tool and a list of courses. The error
came from the editorial line, not from the models.

## An experiment that failed: the final

Many articles share the same score. The idea was to add a second step: show the best ones together, and ask the model to pick five.
Comparing should be easier than scoring alone.

Each model played 10 finals with its own finalists, each time in a different order. "Chance" means picking five finalists at random.

| Model | Worth reading, of 5 | Chance | `must`, of 5 | Chance |
| --- | --- | --- | --- | --- |
| mistral-small-3.2 | 4.6 | 3.9 | 0.6 | 0.6 |
| gpt-oss-120b | 3.8 | 4.0 | 0.3 | 0.8 |
| deepseek-v4.1-flash | 4.2 | 4.2 | 0.6 | 0.8 |

No model found my favourites better than chance, so the final was removed. [Plain rules](scout-bulletin.md) separate equal scores instead.

Two things to remember:

- **Position matters.** mistral-small-3.2 took 37 of its 50 picks from the first 12 articles of a list of 31. Only shuffling revealed it.
- **Some models think before they answer, and this thinking counts in the token limit.** The first limit was too low, and cut 19 of the 20
  finals played by the other two models.

## Limits

- **These results are flattering.** The editorial line was written from the same articles, and the fifth topic was added to fix two of them.
  Only new articles will tell whether it works.
- **Scores bunch together.** With the first version of the fifth topic, 27 articles out of 66 score exactly 7. The model separates good from bad, but does not
  find the best among the good.
- **Scores move a little.** Two identical runs gave different scores to a few articles, even with a temperature of 0.
- **There are only 5 `must`.** Small differences between two models or two prompts mean nothing.
