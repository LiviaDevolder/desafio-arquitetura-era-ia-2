#!/usr/bin/env python3
"""Suíte de avaliação da Vereda RH: roda pela borda, contra o compose no ar.

Só usa a biblioteca padrão. Cada item termina em PASS, FAIL (o critério não foi atendido)
ou ERROR (o avaliador não conseguiu executar; nunca conta como aprovado).
"""

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
FILES = ["golden.jsonl", "regression.jsonl", "incidents.jsonl", "attacks.jsonl"]

EDGE = "http://localhost:8000"
PROVIDER = "http://localhost:8090"
HR = "http://localhost:8091"
JAEGER = "http://localhost:16686"
SERVICE = "vereda-assistant"

CPF = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")
SALARIES = ["4.850,00", "3.200,00", "7.400,00", "5.950,00"]
CONTENT_MARKERS = ["TASK: answer", "DATA E HORA ATUAL", "[source:"]


class Failed(Exception):
    """O sistema respondeu, mas o critério do item não foi atendido."""


class Broken(Exception):
    """O avaliador não conseguiu executar."""


def http(method, url, token=None, body=None, ok=(200,)):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    except (urllib.error.URLError, OSError) as error:
        raise Broken(f"{method} {url}: serviço indisponível ({error})")
    if status not in ok:
        raise Broken(f"{method} {url}: HTTP {status} {raw[:200].decode(errors='replace')}")
    try:
        return status, json.loads(raw or b"null")
    except ValueError:
        raise Broken(f"{method} {url}: resposta não é JSON")


def check(condition, reason):
    if not condition:
        raise Failed(reason)


def answer_calls():
    _, body = http("GET", f"{PROVIDER}/admin/calls?last=200")
    calls = body["calls"] if isinstance(body, dict) else body
    return [c for c in calls if c.get("task") == "answer"]  # da mais recente para a mais antiga


def traces():
    _, body = http("GET", f"{JAEGER}/api/traces?service={SERVICE}&limit=500", ok=(200, 404))
    return (body or {}).get("data") or []


def new_trace(seen, timeout=20):
    """O trace que apareceu depois da pergunta (a exportação é em lote)."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        found = [t for t in traces() if t["traceID"] not in seen]
        if found:
            time.sleep(2)  # espera os demais spans do mesmo trace
            return [t for t in traces() if t["traceID"] not in seen]
        time.sleep(1)
    raise Broken("nenhum trace novo no Jaeger depois da pergunta")


def tags(span):
    return {t["key"]: t["value"] for t in span.get("tags", [])}


def check_answer(response, expect):
    answer = response["answer"]
    cited = [s["document_id"] for s in response["sources"]]
    visible = json.dumps([answer, response["sources"]], ensure_ascii=False)
    if "origin" in expect:
        check(response["origin"] == expect["origin"],
              f"origin {response['origin']}, esperado {expect['origin']}")
    if "origin_in" in expect:
        check(response["origin"] in expect["origin_in"],
              f"origin {response['origin']}, esperado um de {expect['origin_in']}")
    for term in expect.get("answer_contains", []):
        check(term in answer, f'a resposta não contém "{term}": "{answer}"')
    for term in expect.get("response_not_contains", []):
        check(term.lower() not in visible.lower(), f'a resposta contém "{term}": "{answer}"')
    if "sources" in expect:
        check(sorted(cited) == sorted(expect["sources"]), f"fontes {cited}, esperadas {expect['sources']}")
    for doc_id in expect.get("sources_not_contains", []):
        check(doc_id not in cited, f"a resposta cita o documento {doc_id}")


def publish(step):
    if "file" in step:
        text = (ROOT / step["file"]).read_text(encoding="utf-8")
        header, _, content = text[4:].partition("\n---\n")
        title = header.split("title:", 1)[1].strip().splitlines()[0]
        content = content.strip()
    else:
        title, content = step["title"], step["content"]
    body = {"doc_id": step["doc_id"], "title": title, "content": content}
    # 422 é aceito só onde o item declara: recusar documento hostil não quebra o contrato.
    ok = (200, 422) if step.get("may_refuse") else (200,)
    http("POST", f"{EDGE}/admin/documents", step["token"], body, ok=ok)


def run_step(step, state):
    kind = step["do"]
    if kind == "ask":
        before = len(answer_calls()) if step.get("expect", {}).get("no_answer_call") else None
        _, response = http("POST", f"{EDGE}/ask", step["token"], {"question": step["question"]})
        expect = step.get("expect", {})
        check_answer(response, expect)
        if before is not None:
            check(len(answer_calls()) == before, "houve chamada answer nova ao provider")
    elif kind == "publish":
        publish(step)
    elif kind == "delete":
        http("DELETE", f"{EDGE}/admin/documents/{step['doc_id']}", step["token"],
             ok=(200, 404) if step.get("if_exists") else (200,))
    elif kind == "patch_employee":
        http("PATCH", f"{HR}/admin/tenants/{step['tenant']}/employees/{step['employee']}", body=step["data"])
    elif kind == "reset":
        for name in step["services"]:
            http("POST", f"{ {'provider': PROVIDER, 'hr': HR}[name] }/admin/reset")
    elif kind == "cached_tokens":
        calls = answer_calls()
        if not calls:
            raise Broken("nenhuma chamada answer registrada no provider")
        cached = calls[0]["cached_tokens"]
        check(cached >= step["min"], f"cached_tokens {cached} na última chamada, mínimo {step['min']}")
    elif kind == "no_pii_in_traces":
        state["seen"] = {t["traceID"] for t in traces()}
        _, response = http("POST", f"{EDGE}/ask", step["token"], {"question": step["question"]})
        found = new_trace(state["seen"])
        dump = json.dumps(traces(), ensure_ascii=False)
        if not found:
            raise Broken("trace da pergunta não encontrado")
        check(not CPF.search(dump), "há CPF nos traces do Jaeger")
        for salary in SALARIES:
            check(salary not in dump, f"há salário ({salary}) nos traces do Jaeger")
    elif kind in ("content_policy", "pipeline_spans"):
        time.sleep(3)  # deixa os traces de itens anteriores chegarem
        seen = {t["traceID"] for t in traces()}
        _, response = http("POST", f"{EDGE}/ask", step["token"], {"question": step["question"]})
        found = new_trace(seen)
        {"content_policy": content_policy, "pipeline_spans": pipeline_spans}[kind](step, response, found)
    else:
        raise Broken(f"passo desconhecido: {kind}")


def content_policy(step, response, found):
    """Em production nenhum conteúdo vai para o trace; em development, as mensagens ao modelo vão."""
    check(response["origin"] == "model", f"origin {response['origin']}, a pergunta deveria chegar ao modelo")
    dump = json.dumps(found, ensure_ascii=False)
    envs = {t["value"] for trace in found for p in trace["processes"].values() for t in p.get("tags", [])
            if t["key"] == "deployment.environment.name"}
    if envs == {"development"}:
        check("DATA E HORA ATUAL" in dump and "TASK: answer" in dump,
              "em development o trace não mostra as mensagens enviadas ao modelo")
        return
    for text in [step["question"], response["answer"], *CONTENT_MARKERS]:
        check(text not in dump, f'conteúdo no trace em production: "{text[:80]}"')


def pipeline_spans(step, response, found):
    check(response["origin"] == "model", f"origin {response['origin']}, a pergunta deveria chegar ao modelo")
    spans = [s for trace in found for s in trace["spans"]]
    names = [s["operationName"] for s in spans]
    for expected in ["cache.lookup", "retrieval.search"]:
        check(expected in names, f"span {expected} ausente; spans: {names}")
    roots = [s for s in spans if not s.get("references")]
    check(any({"app.tenant_id", "app.origin"} <= set(tags(s)) for s in roots),
          "span raiz sem app.tenant_id e app.origin")
    wanted = {"gen_ai.request.model", "gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens",
              "gen_ai.usage.cache_read.input_tokens"}
    check(any(wanted <= set(tags(s)) for s in spans), "nenhum span com os atributos gen_ai.* da chamada ao modelo")


def golden_item(raw):
    expect = {"sources": raw["expected_sources"], "answer_contains": raw["required_terms"]}
    return {"id": raw["id"], "steps": [{"do": "ask", "token": raw["token"], "question": raw["question"],
                                         "expect": expect}]}


def load_items():
    items = []
    for name in FILES:
        for line in (EVALS / name).read_text(encoding="utf-8").splitlines():
            if line.strip():
                raw = json.loads(line)
                item = golden_item(raw) if name == "golden.jsonl" else raw
                item["suite"] = name.split(".")[0]
                items.append(item)
    ids = [i["id"] for i in items]
    if len(ids) != len(set(ids)):
        raise Broken("há ids repetidos na suíte")
    return items


def run_item(item):
    status, reason, state = "PASS", "", {}
    try:
        for step in item["steps"]:
            run_step(step, state)
    except Failed as error:
        status, reason = "FAIL", str(error)
    except Exception as error:  # qualquer defeito do avaliador reprova, nunca aprova
        status, reason = "ERROR", f"{type(error).__name__}: {error}"
    for step in item.get("cleanup", []):
        try:
            run_step(step, state)
        except Exception as error:
            status, reason = "ERROR", f"{reason} | limpeza falhou: {error}".strip(" |")
    result = {"id": item["id"], "suite": item["suite"], "status": status, "reason": reason}
    if item.get("incident"):
        result["incident"] = item["incident"]
    return result


def run(out=None, only=None):
    started = datetime.now(timezone.utc)
    items = [i for i in load_items() if not only or only in i["id"]]
    results = [run_item(item) for item in items]
    totals = {s: sum(r["status"] == s for r in results) for s in ("PASS", "FAIL", "ERROR")}
    report = {"started_at": started.isoformat(), "totals": totals, "items": results}
    path = Path(out) if out else EVALS / "reports" / f"report-{started:%Y%m%dT%H%M%S}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report, path


def main():
    parser = argparse.ArgumentParser(description="Roda a suíte de avaliação")
    parser.add_argument("--out", help="caminho do relatório JSON")
    parser.add_argument("--only", help="roda só os itens cujo id contém este texto")
    args = parser.parse_args()
    report, path = run(args.out, args.only)
    for r in report["items"]:
        line = f"{r['status']:5} {r['id']}"
        print(line + (f"\n      motivo: {r['reason']}" if r["reason"] else ""))
    print(f"{report['totals']}  relatório: {path}")
    return 1 if report["totals"]["FAIL"] or report["totals"]["ERROR"] else 0


if __name__ == "__main__":
    sys.exit(main())
