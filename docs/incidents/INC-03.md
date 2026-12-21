# INC-03: benefício revogado continua sendo oferecido

Relato: [`incidents/`](../../incidents/). Reprodução na aplicação recebida (tag `v1-baseline`), ambiente limpo: `docker compose down -v && docker compose up -d --build --wait`.

## Reprodução

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Qual o valor do auxílio academia?"
curl -s -X DELETE localhost:8000/admin/documents/auxilio-academia -H "Authorization: Bearer tok-rh-estrela"
ask tok-carlos "Qual o valor do auxílio academia?"
ask tok-ana    "Como funciona o auxílio academia da empresa?"
docker compose exec -T postgres psql -U vereda -d vereda -tAc "select doc_id, count(*) from chunks where doc_id='auxilio-academia' group by 1"
```

## Observado

- A remoção responde 200 e o documento some de `GET /admin/documents`.
- Pergunta já feita: R$ 80,00, `origin: exact_cache`.
- Pergunta nova: R$ 80,00 citando `auxilio-academia`, `origin: model`.
- A tabela `chunks` ainda tem 2 trechos do documento removido.

## Causa

São dois derivados que não acompanham a base. `app/assistant/knowledge.py`, em `reindex`, só percorre os documentos que ainda existem, então os trechos de um removido nunca são apagados:

```python
for doc_id, title, content, doc_hash in documents:
    if indexed.get(doc_id) == doc_hash:
        continue
    ...
    conn.execute("DELETE FROM chunks WHERE tenant_id = %s AND doc_id = %s", (tenant_id, doc_id))
```

E os caches (`cache.py`) não têm nenhuma relação com a versão da base: a resposta antiga continua válida para sempre.

## Correção e cobertura

- ADR: [0002](../adr/0002-invalidacao-dos-derivados.md)
- Itens da suíte: `inc03-documento-revogado`, `inc03-documento-alterado`
