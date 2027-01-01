# nx-agents

AI agents that help me run [NX Academy](https://nx.academy), a free and open-source website about software engineering, in French.

I build them to learn how agents work, and to solve real problems on NX.

## Agents

| Agent | What it does | Status |
| --- | --- | --- |
| [Scout](docs/scout.md) | Reads RSS feeds and picks the few articles worth my time | Version 1 in use |
| [Reviewer](docs/reviewer.md) | Checks the technical sheets of NX against the official documentation | Version 1 in progress |

What comes next is in the [roadmap](docs/roadmap.md).

## Related repositories

- [nx-academy.github.io](https://github.com/nx-academy/nx-academy.github.io): the website
- [nx-mcp](https://github.com/nx-academy/nx-mcp): the back office (MCP server and database)

## Working with Claude Code

```bash
git clone https://github.com/nx-academy/nx-agents
cd nx-agents
claude
```

Claude reads [AGENTS.md](AGENTS.md) at startup. To begin, ask: *"Read docs/reviewer.md and help me with the next step."*
