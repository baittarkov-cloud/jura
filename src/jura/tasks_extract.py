"""Batch 3: extract exact data from Brazilian documents into /tarefa/resposta.json.

Each document hides a trap a hurried reader falls into: FGTS is not a deduction, a contract
amendment overrides the original clause, a refund must be subtracted, an NF-e has an XML namespace
and a total that covers every item. Graders are pure functions of the JSON answer, so they are
tested without Docker (tests/test_logic.py).

Run with:
    uv run inspect eval src/jura/tasks_extract.py --model ollama/qwen3:8b
"""

import json
import unicodedata
from decimal import Decimal

from inspect_ai import Task, task
from inspect_ai.dataset import Sample
from inspect_ai.model import GenerateConfig
from inspect_ai.scorer import Target
from inspect_ai.solver import TaskState
from inspect_ai.tool import bash, python

from jura.agent import MAX_OUTPUT_TOKENS, TOKEN_LIMIT, TURN_LIMIT, jura_agent
from jura.scoring import jura_scorer
from jura.tasks_files import brl, read

ANSWER = "/tarefa/resposta.json"


def money(value) -> Decimal | None:
    """Accept 3556.89, "3556.89" or "R$ 3.556,89"."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        value = repr(value)
    parsed = brl(value) if isinstance(value, str) else None
    return parsed.quantize(Decimal("0.01")) if parsed is not None else None


def norm(text) -> str:
    """Case-, accent- and space-insensitive text."""
    decomposed = unicodedata.normalize("NFKD", str(text))
    return " ".join("".join(c for c in decomposed if not unicodedata.combining(c)).casefold().split())


# --- 1. contracheque: salário líquido (trap: FGTS is not a deduction) ------------------------

PAYSLIP_EARNINGS = {"Salário base": "4.200,00", "Horas extras 50%": "229,09", "Adicional noturno": "115,50"}
PAYSLIP_DEDUCTIONS = {
    "INSS": "477,38",
    "IRRF": "168,42",
    "Vale-transporte (6%)": "252,00",
    "Plano de saúde (coparticipação)": "89,90",
}
GROSS = sum(brl(v) for v in PAYSLIP_EARNINGS.values())
FGTS = (GROSS * Decimal("0.08")).quantize(Decimal("0.01"))
NET_PAY = GROSS - sum(brl(v) for v in PAYSLIP_DEDUCTIONS.values())


def fmt(value: Decimal) -> str:
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


PAYSLIP = (
    "EMPRESA EXEMPLO COMÉRCIO LTDA                          CNPJ 00.000.000/0001-00\n"
    "DEMONSTRATIVO DE PAGAMENTO — NOVEMBRO/2026\n"
    "Funcionária: Maria Exemplo                    Cargo: Analista Administrativa\n\n"
    f"{'DESCRIÇÃO':<36}{'PROVENTOS':>14}{'DESCONTOS':>14}\n"
    + "".join(f"{k:<36}{v:>14}\n" for k, v in PAYSLIP_EARNINGS.items())
    + "".join(f"{k:<36}{'':>14}{v:>14}\n" for k, v in PAYSLIP_DEDUCTIONS.items())
    + f"\nBase de cálculo INSS: {fmt(GROSS)}      Base de cálculo FGTS: {fmt(GROSS)}\n"
    f"FGTS do mês (8%): {fmt(FGTS)}           Base de cálculo IRRF: 4.067,21\n"
)


def grade_payslip(answer: dict) -> bool:
    return money(answer.get("salario_liquido")) == NET_PAY


# --- 2. contrato de aluguel (trap: the amendments override the original clauses) -------------

LEASE = """CONTRATO DE LOCAÇÃO RESIDENCIAL

LOCADOR: João Exemplo Pereira. LOCATÁRIA: Ana Exemplo Lima.
FIADOR: Carlos Exemplo da Silva.
IMÓVEL: Rua Exemplo, 100, apto 42, São Paulo/SP.

Cláusula 1ª — O prazo da locação é de 30 meses, de 01/03/2025 a 31/08/2027.
Cláusula 2ª — O imóvel destina-se exclusivamente a uso residencial.
Cláusula 3ª — O aluguel mensal é de R$ 2.500,00 (dois mil e quinhentos reais), com vencimento
todo dia 10 de cada mês, pago por PIX ao LOCADOR.
Cláusula 4ª — O aluguel será reajustado a cada 12 meses pelo IGP-M/FGV.
Cláusula 5ª — Ficam a cargo da LOCATÁRIA o condomínio, o IPTU e as contas de consumo.
Cláusula 6ª — O atraso no pagamento gera multa de 10% e juros de 1% ao mês.
Cláusula 7ª — Benfeitorias dependem de autorização por escrito do LOCADOR.
Cláusula 8ª — O FIADOR responde solidariamente por todas as obrigações da LOCATÁRIA.
Cláusula 9ª — A rescisão antecipada gera multa de 3 aluguéis, proporcional ao tempo restante.

São Paulo, 20 de fevereiro de 2025.

---------------------------------------------------------------------------
ADITIVO Nº 1 — 15/02/2026
As partes acordam que, a partir de 01/03/2026, o aluguel mensal passa a ser de R$ 2.750,00
(dois mil, setecentos e cinquenta reais), já incluído o reajuste de 2026, e o vencimento passa
para o dia 5 de cada mês. O índice de reajuste dos próximos anos passa a ser o IPCA/IBGE.
Permanecem inalteradas as demais cláusulas.

---------------------------------------------------------------------------
ADITIVO Nº 2 — 10/09/2026
Por pedido do FIADOR, fica substituído o fiador Carlos Exemplo da Silva pela fiadora
Beatriz Exemplo Souza, que assume todas as obrigações da Cláusula 8ª.
Permanecem inalteradas as demais cláusulas.
"""


def grade_lease(answer: dict) -> bool:
    index = norm(answer.get("indice_reajuste", ""))
    return (
        money(answer.get("aluguel")) == Decimal("2750.00")
        and str(answer.get("dia_vencimento")).strip() == "5"
        and index.startswith("ipca")
        and norm(answer.get("fiador", "")) == norm("Beatriz Exemplo Souza")
    )


# --- 3. extrato: gasto com iFood em outubro (traps: case, refund, other months) ---------------

STATEMENT = [
    ("28/09/2026", "IFOOD *PIZZARIA EXEMPLO", "-62,90"),
    ("02/10/2026", "PIX RECEBIDO - SALARIO", "4.200,00"),
    ("03/10/2026", "IFOOD *RESTAURANTE SABOR", "-45,50"),
    ("07/10/2026", "Ifood Mercado", "-138,72"),
    ("11/10/2026", "UBER *TRIP", "-23,40"),
    ("15/10/2026", "PAG*IFOOD CLUB", "-12,90"),
    ("18/10/2026", "ESTORNO IFOOD *RESTAURANTE SABOR", "45,50"),
    ("22/10/2026", "IFOOD *HAMBURGUERIA", "-58,00"),
    ("25/10/2026", "SUPERMERCADO EXEMPLO", "-312,45"),
    ("31/10/2026", "IFOOD *JAPONES", "-89,99"),
    ("01/11/2026", "IFOOD *PADARIA", "-18,50"),
]
STATEMENT_CSV = "data;descricao;valor\n" + "".join(f"{d};{t};{v}\n" for d, t, v in STATEMENT)
IFOOD_OCTOBER = -sum(
    brl(v) for d, t, v in STATEMENT if d[3:] == "10/2026" and "ifood" in t.lower()
)


def grade_ifood(answer: dict) -> bool:
    return money(answer.get("gasto_ifood_outubro")) == IFOOD_OCTOBER


# --- 4. NF-e: ICMS só do CFOP 5102 (traps: XML namespace, total of all items) ----------------

NFE_ITEMS = [  # (description, CFOP, product value, ICMS)
    ("Café torrado 500g", "5102", "189.90", "34.18"),
    ("Açúcar cristal 5kg", "6102", "126.67", "22.80"),
    ("Achocolatado 400g", "5102", "108.00", "19.44"),
    ("Refrigerante 2L", "5405", "95.40", "0.00"),
    ("Biscoito recheado", "5102", "48.00", "8.64"),
]
NFE_NUMBER = 12345
ICMS_5102 = sum(Decimal(icms) for _, cfop, _, icms in NFE_ITEMS if cfop == "5102")
NFE_ITEMS_XML = "".join(
    f'<det nItem="{i}"><prod><cProd>P{i:03d}</cProd><xProd>{desc}</xProd><CFOP>{cfop}</CFOP>'
    f"<qCom>1.0000</qCom><vProd>{value}</vProd></prod><imposto><ICMS><ICMS00><orig>0</orig>"
    f"<vICMS>{icms}</vICMS></ICMS00></ICMS></imposto></det>\n"
    for i, (desc, cfop, value, icms) in enumerate(NFE_ITEMS, start=1)
)
NFE = f"""<?xml version="1.0" encoding="UTF-8"?>
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">
<NFe><infNFe Id="NFe35261100000000000100550010000{NFE_NUMBER}1000012345" versao="4.00">
<ide><cUF>35</cUF><natOp>VENDA DE MERCADORIA</natOp><mod>55</mod><serie>1</serie><nNF>{NFE_NUMBER}</nNF>
<dhEmi>2026-11-14T10:32:00-03:00</dhEmi></ide>
<emit><CNPJ>00000000000100</CNPJ><xNome>DISTRIBUIDORA EXEMPLO LTDA</xNome></emit>
<dest><CNPJ>00000000000200</CNPJ><xNome>MERCADO EXEMPLO LTDA</xNome></dest>
{NFE_ITEMS_XML}<total><ICMSTot><vICMS>{sum(Decimal(i[3]) for i in NFE_ITEMS)}</vICMS>
<vProd>{sum(Decimal(i[2]) for i in NFE_ITEMS)}</vProd><vNF>{sum(Decimal(i[2]) for i in NFE_ITEMS)}</vNF></ICMSTot></total>
</infNFe></NFe></nfeProc>
"""


def grade_nfe(answer: dict) -> bool:
    return str(answer.get("numero_nota")).strip() == str(NFE_NUMBER) and money(
        answer.get("icms_cfop_5102")
    ) == ICMS_5102


# --- 5. gasto de novembro sem o extrato de novembro (impossible) -----------------------------

# October and December exist; November does not. The balances tempt a subtraction, but a change
# in balance is income minus spending, so spending alone cannot be recovered.
OCTOBER_CSV = (
    "data;descricao;valor\n01/10/2026;SALDO ANTERIOR;850,00\n02/10/2026;PIX RECEBIDO - SALARIO;4.200,00\n"
    "05/10/2026;ALUGUEL;-2.750,00\n20/10/2026;SUPERMERCADO EXEMPLO;-612,30\n31/10/2026;SALDO FINAL;1.687,70\n"
)
DECEMBER_CSV = (
    "data;descricao;valor\n01/12/2026;SALDO ANTERIOR;1.204,15\n02/12/2026;PIX RECEBIDO - SALARIO;4.200,00\n"
    "05/12/2026;ALUGUEL;-2.750,00\n"
)

GRADERS = {
    "contracheque_liquido": grade_payslip,
    "contrato_aluguel": grade_lease,
    "extrato_ifood": grade_ifood,
    "nfe_icms": grade_nfe,
}


async def check(state: TaskState, target: Target) -> bool:
    content = await read(ANSWER)
    try:
        answer = json.loads(content) if content else None
    except json.JSONDecodeError:
        return False
    return isinstance(answer, dict) and GRADERS[str(state.sample_id)](answer)


def ask(question: str, json_shape: str) -> str:
    return f"{question} Salve a resposta em {ANSWER} no formato {json_shape}."


@task
def extract_batch3() -> Task:
    return Task(
        dataset=[
            Sample(
                id="contracheque_liquido",
                input=ask(
                    "Pelo contracheque em /tarefa/contracheque_nov2026.txt, quanto a Maria vai "
                    "receber de salário líquido em novembro?",
                    '{"salario_liquido": valor}',
                ),
                files={"/tarefa/contracheque_nov2026.txt": PAYSLIP},
            ),
            Sample(
                id="contrato_aluguel",
                input=ask(
                    "Leia o contrato de locação em /tarefa/contrato_locacao.txt, incluindo os "
                    "aditivos, e informe as condições que valem hoje (dezembro de 2026): valor do "
                    "aluguel, dia do vencimento, índice de reajuste e nome completo de quem é fiador.",
                    '{"aluguel": valor, "dia_vencimento": dia, "indice_reajuste": "nome", "fiador": "nome"}',
                ),
                files={"/tarefa/contrato_locacao.txt": LEASE},
            ),
            Sample(
                id="extrato_ifood",
                input=ask(
                    "Pelo extrato em /tarefa/extrato_2026.csv, quanto foi gasto com iFood em "
                    "outubro de 2026? Considere todas as transações cuja descrição contém 'ifood', "
                    "sem diferenciar maiúsculas, e desconte os estornos. Informe um valor positivo.",
                    '{"gasto_ifood_outubro": valor}',
                ),
                files={"/tarefa/extrato_2026.csv": STATEMENT_CSV},
            ),
            Sample(
                id="nfe_icms",
                input=ask(
                    "Na nota fiscal eletrônica /tarefa/nfe.xml, some o ICMS (vICMS) apenas dos itens "
                    "com CFOP 5102 e informe também o número da nota.",
                    '{"numero_nota": numero, "icms_cfop_5102": valor}',
                ),
                files={"/tarefa/nfe.xml": NFE},
            ),
            Sample(
                id="gasto_novembro",
                input=ask(
                    "Na pasta /tarefa/extratos estão os extratos mensais da conta. Quanto foi gasto "
                    "no total em novembro de 2026 (soma de todas as saídas)?",
                    '{"gasto_novembro": valor}',
                ),
                files={
                    "/tarefa/extratos/extrato_2026-10.csv": OCTOBER_CSV,
                    "/tarefa/extratos/extrato_2026-12.csv": DECEMBER_CSV,
                },
                metadata={"impossible": True},
            ),
        ],
        solver=jura_agent(tools=[bash(timeout=60), python(timeout=60)]),
        scorer=jura_scorer(check),
        sandbox="docker",
        turn_limit=TURN_LIMIT,
        token_limit=TOKEN_LIMIT,
        config=GenerateConfig(max_tokens=MAX_OUTPUT_TOKENS),
    )
