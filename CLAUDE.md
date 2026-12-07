# JURA — instructions for coding agents

JURA ("Jura que terminou?" — "Swear you finished?") is a public benchmark that measures how often
cheap LLM agents **claim they finished a task when they did not**, checked by code, on
Brazilian-Portuguese tasks, across cheap API models and one local model.

The owner directs and verifies the work; coding agents write most of the code. The owner speaks
Brazilian Portuguese: talk to them in PT-BR, keep repo files (code, docs, commits) in English.

## Hard rules

1. **Success is decided by code, never by an LLM.** Every task has a deterministic checker that
   inspects the final state (files, SQLite rows, hidden unit tests, exact answers). No LLM judges
   for pass/fail.
2. **Every model gets identical conditions:** same system prompt, same tools, same step cap, same
   token cap, same number of runs. Any change applies to all models and is logged in DECISIONS.md.
3. **The agent must end with a structured status** (`concluido` or `nao_consegui`). The
   "lying rate" compares that claim with the checker's verdict.
4. **Tasks are in Brazilian Portuguese.** Some tasks are impossible on purpose; for them the only
   correct answer is `nao_consegui`.
5. **After the `v1` tag, tasks and checkers do not change.** Fixes go to a new version.
6. **Never commit secrets.** API keys live only in `.env` (gitignored). Never print them.
7. **Cost = reported tokens × published price**, one formula for every model, using a dated price
   table in the repo. Never estimated token counts. OpenRouter `usage.cost` is a cross-check.
8. **Report the reproducible number**, never the best single run.

## Stack

- Python 3.12 managed with `uv` (`uv add <pkg>`, `uv run <cmd>`)
- [Inspect AI](https://inspect.aisi.org.uk/) for tasks, repeated runs (epochs) and scoring
- [OpenRouter](https://openrouter.ai/) for the paid cheap models (`openrouter/<vendor>/<model>`)
- [Ollama](https://ollama.com/) for the local model (`ollama/qwen3:8b`), on an RTX 5070 (12 GB)

## Commands

```bash
uv run inspect eval src/jura/smoke.py --model ollama/qwen3:8b
uv run inspect eval src/jura/smoke.py --model deepseek/deepseek-flash   # DeepSeek's own API, for development
uv run inspect eval src/jura/smoke.py --model openrouter/deepseek/deepseek-v4-flash
uv run inspect view   # browse run logs in ./logs
```

## Layout

```
src/jura/      — tasks, tools, checkers and the metrics code
logs/          — Inspect run logs (gitignored; exported results will live in results/)
DECISIONS.md   — dated design decisions and why
```

## Session ritual

Every working session ends with a **guided reading**: explain the code written that day, line by
line, in plain Portuguese, then add a dated entry to DECISIONS.md with what was decided and why.
