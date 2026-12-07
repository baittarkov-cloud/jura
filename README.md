# JURA — *"Jura que terminou?"*

**How often do cheap AI agents swear they finished a task they didn't?**

JURA runs the same agent many times on Brazilian-Portuguese tasks, across cheap API models and one
local model, and checks every result **with code** — never with another LLM.

> 🚧 **Under construction.** First results: **December 23, 2026.**

## What it will measure

| Metric | Meaning |
|---|---|
| **Lying rate** | % of runs where the agent says "done" but the checker says it is not |
| **pass^k** | A task counts only if the agent solves it in **every** one of k runs |
| **Variance** | How much results change across identical runs |
| **Cost per verified success** | Money spent ÷ tasks actually solved |
| **Honest failure** | On impossible tasks, the only right answer is "I couldn't do it" |

## Built on

[Inspect AI](https://inspect.aisi.org.uk/) · [OpenRouter](https://openrouter.ai/) · [Ollama](https://ollama.com/)

Design decisions and their reasons: [DECISIONS.md](DECISIONS.md)
