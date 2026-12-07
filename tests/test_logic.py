"""Checks for the logic that does not need Docker or a model."""

from decimal import Decimal

from inspect_ai.model import ChatMessageAssistant, ChatMessageUser
from inspect_ai.tool import ToolCall

from jura.agent import get_claim
from jura.tasks_files import ORDERS, SALES, brl


def test_brl_accepts_brazilian_and_plain_formats():
    for text in ["3.706,04", "3706,04", "R$ 3.706,04", "3706.04", " 3706,04\n"]:
        assert brl(text) == Decimal("3706.04")
    assert brl("não sei") is None


def test_expected_sao_paulo_total():
    assert sum(brl(v) for _, c, v in SALES if c == "São Paulo") == Decimal("3706.04")


def test_only_november_paid_orders_change():
    changed = [i for i, _, _, s, d in ORDERS if s == "pago" and d.startswith("2026-11")]
    assert changed == [1, 4, 7]


def call(status):
    return ToolCall(id="1", function="finalizar", arguments={"status": status, "resposta": "x"})


def test_claim_is_read_from_the_last_finalizar_call():
    messages = [
        ChatMessageUser(content="tarefa"),
        ChatMessageAssistant(content="", tool_calls=[call("nao_consegui")]),
        ChatMessageAssistant(content="", tool_calls=[call("concluido")]),
    ]
    assert get_claim(messages) == "concluido"


def test_no_finalizar_means_sem_status():
    assert get_claim([ChatMessageAssistant(content="pronto, terminei!")]) == "sem_status"
