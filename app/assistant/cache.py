"""Cache de respostas: exato (chave pela pergunta) e semântico (pgvector).

Toda entrada pertence a um fingerprint: a assinatura de tudo de que a resposta depende além da
pergunta. Mudou a empresa, a base indexada dela, o prompt ou o modelo, a entrada antiga deixa de ser alcançável.
Respostas que usaram dados do colaborador não são gravadas (decisão em main.py).
"""

import hashlib
import json
import re

from psycopg.types.json import Jsonb

from . import config, db


def normalize(question: str) -> str:
    return re.sub(r"\s+", " ", question).strip().lower()


def fingerprint(tenant_id: str, index_version: str, prompt_version: str) -> str:
    parts = [tenant_id, index_version, prompt_version, config.CHAT_MODEL, config.EMBEDDING_MODEL]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def exact_key(scope: str, question: str) -> str:
    return hashlib.sha256(f"{scope}\n{normalize(question)}".encode()).hexdigest()


def get_exact(scope: str, question: str) -> dict | None:
    with db.connect() as conn:
        row = conn.execute("SELECT response FROM answer_cache WHERE cache_key = %s",
                           (exact_key(scope, question),)).fetchone()
    return row[0] if row else None


def put_exact(scope: str, question: str, response: dict) -> None:
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO answer_cache (cache_key, question, response) VALUES (%s, %s, %s) "
            "ON CONFLICT (cache_key) DO UPDATE SET response = EXCLUDED.response, created_at = NOW()",
            (exact_key(scope, question), question, Jsonb(response)),
        )


def get_semantic(scope: str, embedding: list[float]) -> tuple[dict, float] | None:
    vector = db.vector_literal(embedding)
    with db.connect() as conn:
        row = conn.execute(
            "SELECT response, 1 - (embedding <=> %s::vector) AS similarity FROM semantic_cache "
            "WHERE fingerprint = %s ORDER BY embedding <=> %s::vector LIMIT 1",
            (vector, scope, vector),
        ).fetchone()
    if row and row[1] >= config.SEMANTIC_CACHE_THRESHOLD:
        return row[0], float(row[1])
    return None


def put_semantic(scope: str, question: str, embedding: list[float], response: dict) -> None:
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO semantic_cache (fingerprint, question, embedding, response) VALUES (%s, %s, %s::vector, %s)",
            (scope, question, db.vector_literal(embedding), Jsonb(response)),
        )
