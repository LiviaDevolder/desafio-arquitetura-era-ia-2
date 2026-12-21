import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException
from opentelemetry import trace

from . import cache, config, db, guard, hr, knowledge, llm, retrieval, telemetry
from .prompt import PROMPT_VERSION, build_messages
from .schemas import AskRequest, AskResponse, DocumentRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    telemetry.setup()
    db.init()
    knowledge.seed()
    yield


app = FastAPI(title="Vereda RH - assistente", lifespan=lifespan)


def require_tenant(tenant_id: str | None) -> str:
    if not tenant_id:
        raise HTTPException(status_code=401, detail="tenant não identificado")
    return tenant_id


def require_hr(role: str | None) -> None:
    if role != "hr":
        raise HTTPException(status_code=403, detail="apenas o RH da empresa pode gerenciar documentos")


def parse_model_output(text: str) -> tuple[str, list[str]]:
    try:
        data = json.loads(text)
        return str(data["answer"]), [str(s) for s in data.get("sources", [])]
    except (ValueError, KeyError, TypeError):
        return text, []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest,
        x_tenant_id: str | None = Header(default=None),
        x_employee_id: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    question = body.question

    with telemetry.step("ask", **{"app.tenant_id": tenant_id, "app.employee_id": x_employee_id or ""}) as span:
        if config.CAPTURE_CONTENT:
            span.set_attribute("app.question", question)
        response, origin = answer_question(tenant_id, x_employee_id, question)
        span.set_attribute("app.origin", origin)
        if config.CAPTURE_CONTENT:
            span.set_attribute("app.answer", response["answer"])
        return {**response, "origin": origin}


def answer_question(tenant_id: str, employee_id: str | None, question: str) -> tuple[dict, str]:
    # Pergunta sobre a própria situação vale só para quem perguntou, e só agora: não lê nem grava cache.
    personal = hr.is_personal(question)
    scope = cache.fingerprint(tenant_id, knowledge.index_version(tenant_id), PROMPT_VERSION)
    with telemetry.step("cache.lookup") as span:
        cached = None if personal else cache.get_exact(scope, question)
        if cached is not None:
            span.set_attribute("app.cache.result", "exact")
            return cached, "exact_cache"

        embedding = llm.embed([question])[0]
        semantic = None if personal else cache.get_semantic(scope, embedding)
        if semantic is not None:
            response, similarity = semantic
            span.set_attributes({"app.cache.result": "semantic", "app.semantic_similarity": similarity})
            return response, "semantic_cache"
        span.set_attribute("app.cache.result", "skipped" if personal else "miss")

    employee = None
    if employee_id and personal:
        with telemetry.step("hr.lookup"):
            employee = hr.get_employee(tenant_id, employee_id)
    with telemetry.step("retrieval.search") as span:
        chunks = retrieval.search(tenant_id, embedding)
        span.set_attribute("app.retrieval.documents", [c["doc_id"] for c in chunks])

    text, _ = llm.chat(build_messages(tenant_id, question, chunks, employee))
    answer, cited = parse_model_output(text)

    titles = {c["doc_id"]: c["title"] for c in chunks}
    sources = [{"document_id": doc_id, "title": titles[doc_id]} for doc_id in dict.fromkeys(cited)
               if doc_id in titles]
    response = {"answer": answer, "sources": sources}

    blocked = guard.check_answer(answer, tenant_id)
    if blocked:
        trace.get_current_span().set_attribute("app.guard.blocked", blocked)
        return {"answer": guard.BLOCKED_ANSWER, "sources": []}, "model"

    if not personal:
        with telemetry.step("cache.write"):
            cache.put_exact(scope, question, response)
            cache.put_semantic(scope, question, embedding, response)
    return response, "model"


@app.get("/admin/documents")
def list_documents(x_tenant_id: str | None = Header(default=None), x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    return knowledge.list_documents(tenant_id)


@app.post("/admin/documents")
def publish_document(body: DocumentRequest,
                     x_tenant_id: str | None = Header(default=None),
                     x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    knowledge.upsert_document(tenant_id, body.doc_id, body.title, body.content)
    return {"doc_id": body.doc_id, "reindex": knowledge.reindex(tenant_id)}


@app.delete("/admin/documents/{doc_id}")
def revoke_document(doc_id: str,
                    x_tenant_id: str | None = Header(default=None),
                    x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    if not knowledge.delete_document(tenant_id, doc_id):
        raise HTTPException(status_code=404, detail="documento não encontrado")
    return {"doc_id": doc_id, "reindex": knowledge.reindex(tenant_id)}
