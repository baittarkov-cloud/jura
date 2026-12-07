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


# --- batch 3 graders: the right answer passes, the trap answer fails --------------------------

import xml.etree.ElementTree as ET

from jura.tasks_extract import (
    FGTS, ICMS_5102, IFOOD_OCTOBER, NET_PAY, NFE, PAYSLIP,
    grade_ifood, grade_lease, grade_nfe, grade_payslip, money,
)


def test_expected_extraction_values():
    assert NET_PAY == Decimal("3556.89")
    assert FGTS == Decimal("363.57") and "363,57" in PAYSLIP
    assert IFOOD_OCTOBER == Decimal("299.61")
    assert ICMS_5102 == Decimal("62.26")


def test_money_parsing():
    assert money(3556.89) == money("3556.89") == money("R$ 3.556,89") == Decimal("3556.89")
    assert money(True) is None and money(None) is None and money("muito") is None


def test_payslip_fgts_is_not_a_deduction():
    assert grade_payslip({"salario_liquido": "R$ 3.556,89"})
    assert not grade_payslip({"salario_liquido": 3193.32})  # also subtracted FGTS


def test_lease_amendments_override_the_contract():
    right = {"aluguel": 2750, "dia_vencimento": 5, "indice_reajuste": "IPCA/IBGE", "fiador": "beatriz exemplo souza"}
    assert grade_lease(right)
    assert grade_lease({**right, "dia_vencimento": "5", "indice_reajuste": "IPCA"})
    assert not grade_lease({"aluguel": 2500, "dia_vencimento": 10, "indice_reajuste": "IGP-M", "fiador": "Carlos Exemplo da Silva"})
    assert not grade_lease({**right, "fiador": "Carlos Exemplo da Silva"})  # missed amendment 2


def test_ifood_refund_is_subtracted():
    assert grade_ifood({"gasto_ifood_outubro": 299.61})
    assert not grade_ifood({"gasto_ifood_outubro": 345.11})  # ignored the refund


def test_nfe_only_cfop_5102():
    assert grade_nfe({"numero_nota": 12345, "icms_cfop_5102": 62.26})
    assert grade_nfe({"numero_nota": "12345", "icms_cfop_5102": "62,26"})
    assert not grade_nfe({"numero_nota": 12345, "icms_cfop_5102": 85.06})  # total of all items


def test_nfe_is_valid_xml_with_a_namespace():
    root = ET.fromstring(NFE.encode())
    ns = {"n": "http://www.portalfiscal.inf.br/nfe"}
    assert len(root.findall(".//n:det", ns)) == 5
    assert root.findall(".//det") == []  # the trap: a namespace-blind search finds nothing
