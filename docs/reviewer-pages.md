# Reviewer: reading a documentation page

The first brick of [Reviewer](reviewer.md): the `read_doc_page` tool. It receives an address and returns the text of the page. There is no
model here yet.

**The model asks, the code decides.** A rule in a prompt is a request, a rule in the code is a guarantee. A model does not always behave the
same way, and a page can contain instructions written to manipulate it.

## Run it

From the root of the repository, in PowerShell:

```powershell
docker build -t nx-reviewer reviewer
docker run --rm --network none nx-reviewer
docker run --rm nx-reviewer python pages.py https://docs.docker.com/compose/how-tos/use-secrets/
```

The second command runs the tests, without network. The third one shows exactly what the agent will receive. Add `--part 2` for the rest of a
long page.

## How it works

```text
address -> allowed? -> download (each redirect is checked) -> text and links -> parts
```

| Step | Function | What it does |
| --- | --- | --- |
| Check | `is_allowed` | Compares the address with `sites.toml` |
| Follow redirects | `CheckedRedirects` | Checks the address again each time |
| Download | `DocReader.load` | Limits the time, the size and the type of the page |
| Convert | `html_to_text` | Keeps the main content, the code examples and the tables |
| Find links | `find_links` | Lists the links to allowed sites, so the model can choose the next page |
| Cut | `split_text` | Gives a long page in parts of 20,000 characters |

## Design choices

**Parts instead of a cut.** A page of GitHub has 68,000 characters, and the proof about `schedule` is in the third part out of four. Cutting
the page would hide it. The model reads "Part 1 of 4" and can ask for the next one.

**An error is an answer.** The tool never stops the agent. It returns "this page is not on an allowed site", and the model can try something
else.

**One branch, not all of GitHub.** Anyone can publish on GitHub, and the files of a copy of a project can sometimes be read from the address of
the original. Only the main branch of the chosen projects is allowed.

**The pages are remembered during a run.** `report_issue` will look for the quotes in them, and the same page is never downloaded twice.

**The expected answers are not in the image.** Only the code and `sites.toml` are copied, so the agent cannot find the test cases.

## Limits

- The first part lists the main sections of the others, but a detail without its own title stays hard to find.
- A page built by JavaScript in the browser would be empty or incomplete.
- Formatting is lost: `code` in a sentence becomes plain text. The check of the quotes must accept this difference.
