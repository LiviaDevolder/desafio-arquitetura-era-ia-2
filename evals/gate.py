#!/usr/bin/env python3
"""Gate de qualidade: roda a suíte e compara item a item com a baseline da aplicação recebida.

Saída: 0 aprovado, 1 reprovado por item, 2 reprovado porque algum avaliador não executou.
"""

from __future__ import annotations

import argparse
import json
import sys

import suite

BASELINE = suite.EVALS / "baselines" / "v1-baseline.json"


def verdict(result: dict | None, before: str) -> str | None:
    """Motivo da reprovação do item, ou None se ele está aprovado."""
    if result is None:
        return "o item está na baseline e sumiu da suíte"
    if result["status"] == "PASS":
        return None
    if result["status"] == "ERROR":
        return f"o avaliador não executou: {result['reason']}"
    if result.get("incident"):
        return result["reason"]
    if before == "PASS":
        return f"regressão: {result['reason']}"
    if before == "NOVO":
        return f"item novo precisa passar: {result['reason']}"
    return None  # golden ou não regressão que já falhava na baseline e continua falhando


def main():
    parser = argparse.ArgumentParser(description="Gate de qualidade pareado")
    parser.add_argument("--baseline", default=str(BASELINE))
    args = parser.parse_args()
    try:
        baseline = {i["id"]: i["status"] for i in json.load(open(args.baseline, encoding="utf-8"))["items"]}
        report, path = suite.run()
    except Exception as error:  # sem baseline ou sem suíte não há o que aprovar
        print(f"gate: REPROVADO (o gate não executou: {type(error).__name__}: {error})")
        return 2

    results = {r["id"]: r for r in report["items"]}
    failed = []
    for item_id in list(results) + [i for i in baseline if i not in results]:
        result, before = results.get(item_id), baseline.get(item_id, "NOVO")
        reason = verdict(result, before)
        label = f"{item_id} ({result['incident']})" if result and result.get("incident") else item_id
        now = result["status"] if result else "AUSENTE"
        print(f"{'FAIL' if reason else 'PASS'} {label:55} baseline: {before:5} agora: {now}")
        if reason:
            print(f"     motivo: {reason}")
            failed.append(result)

    errors = sum(1 for r in failed if r and r["status"] == "ERROR")
    print(f"relatório: {path}")
    if errors:
        print(f"gate: REPROVADO ({errors} avaliador(es) sem executar, {len(failed)} item(ns) reprovados)")
        return 2
    if failed:
        incidents = sum(1 for r in failed if r and r.get("incident"))
        print(f"gate: REPROVADO ({len(failed)} item(ns) reprovados, {incidents} de incidente)")
        return 1
    print("gate: APROVADO")
    return 0


if __name__ == "__main__":
    sys.exit(main())
