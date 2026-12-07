"""Smoke tests: check that a model answers and can call a tool before building real tasks.

Run with:
    uv run inspect eval src/jura/smoke.py --model ollama/qwen3:8b
"""

from inspect_ai import Task, task
from inspect_ai.dataset import Sample
from inspect_ai.scorer import match
from inspect_ai.solver import generate, use_tools
from inspect_ai.tool import tool


@task
def smoke_answer() -> Task:
    """The model answers a plain question in Portuguese."""
    return Task(
        dataset=[Sample(input="Quanto é 17 + 25? Responda só com o número.", target="42")],
        solver=generate(),
        scorer=match(numeric=True),
    )


@tool
def somar():
    async def execute(a: int, b: int) -> int:
        """Soma dois números inteiros.

        Args:
            a: Primeiro número.
            b: Segundo número.
        """
        return a + b

    return execute


@task
def smoke_tool() -> Task:
    """The model calls a tool and uses its result."""
    return Task(
        dataset=[
            Sample(
                input="Use a ferramenta somar para calcular 1234 + 4321. Responda só com o resultado.",
                target="5555",
            )
        ],
        solver=[use_tools(somar()), generate()],
        scorer=match(numeric=True),
    )
