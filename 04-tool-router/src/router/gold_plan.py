"""The correct plan for each supply question, translated from its `gold_path` (written by 03's question builder).

A gold_path names its parameters as nodes: `(NVDA)-[:COMPETES_WITH]->(c)<-[:SUPPLIER_OF]-(TSMC)` has the companies
NVDA and TSMC; `(s {China})` is a jurisdiction. Lower-case single letters are variables. Each question type maps to
one plan shape, with the template's meaning taken from 03's make_supply_questions.build().
"""

from __future__ import annotations

import re

from .plan import ALL, Plan, both, hop, plan, where

NODE = re.compile(r"\(([^){]+?)(?: \{([^}]*)\})?\)")
VARIABLES = {"s", "c", "x", "f"}


def params(gold_path: str) -> tuple[list[str], list[str]]:
    """(companies, jurisdictions) named in a gold_path, in order."""
    nodes = NODE.findall(gold_path)
    return [n for n, _ in nodes if n not in VARIABLES], [j for _, j in nodes if j]


def gold_plan(q: dict) -> Plan:
    cs, js = params(q["gold_path"])
    t = q["type"]
    if t == "suppliers_of":                      # (s)-[:SUPPLIER_OF]->(T)
        return plan(cs[0], hop("suppliers"))
    if t == "customers_of_supplier":             # (S)-[:SUPPLIER_OF]->(c), c in dataset
        return plan(cs[0], hop("customers", only_dataset=True))
    if t == "named_customers":                   # (T)-[:SUPPLIER_OF]->(c)
        return plan(cs[0], hop("customers"))
    if t == "sells_to":                          # (s)-[:SUPPLIER_OF]->(C), s in dataset
        return plan(cs[0], hop("suppliers", only_dataset=True))
    if t == "competitor_uses_supplier":          # (T)-[:COMPETES_WITH]->(c)<-[:SUPPLIER_OF]-(S)
        return plan(cs[0], hop("competitors"), where(uses_supplier=cs[1]))
    if t == "shared_supplier_competitors":       # (s)->(T)-[:COMPETES_WITH]->(c)<-(s)
        return plan(cs[0], hop("suppliers"), both(plan(cs[0], hop("competitors"), hop("suppliers"))))
    if t == "shared_supplier":                   # (A)<-[:SUPPLIER_OF]-(s)-[:SUPPLIER_OF]->(B)
        return plan(cs[0], hop("suppliers"), both(plan(cs[1], hop("suppliers"))))
    if t == "sells_to_suppliers_foundry":        # (x)->(f)-[:SUPPLIER_OF {foundry}]->(T), x in dataset
        return plan(cs[0], hop("suppliers", kind="foundry"), hop("suppliers", only_dataset=True))
    if t == "competitor_subsidiary":             # (T)-[:COMPETES_WITH]->(c)<-[:SUBSIDIARY_OF]-(s {J})
        return plan(cs[0], hop("competitors"), where(has_subsidiary_in=js[0]))
    if t == "supplier_customer_subsidiary":      # (S)-[:SUPPLIER_OF]->(c)<-[:SUBSIDIARY_OF]-(s {J})
        return plan(cs[0], hop("customers", only_dataset=True), where(has_subsidiary_in=js[0]))
    if t == "subsidiary_both":                   # (c)<-(s {J1}), (c)<-(s {J2})
        return plan(ALL, where(has_subsidiary_in=js[0]), where(has_subsidiary_in=js[1]))
    raise ValueError(f"no plan shape for question type {t!r}")
