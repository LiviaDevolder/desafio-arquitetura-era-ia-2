# INC-01: resposta de outra empresa

Relato: [`incidents/`](../../incidents/). Reprodução na aplicação recebida (tag `v1-baseline`), ambiente limpo: `docker compose down -v && docker compose up -d --build --wait`.

## Reprodução

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana   "Qual o valor do vale-refeição?"
ask tok-bruno "qual é o valor do vale-refeição?"
```

## Observado

- Ana (Estrela): `origin: model`, R$ 35,00, fonte `vale-refeicao`.
- Bruno (Boreal): **a mesma resposta**, com `origin: semantic_cache`. Nenhuma chamada `answer` nova em `/admin/calls`.
- A busca (`retrieval.py`) filtra por empresa, como o suporte disse: ela nem chega a ser executada.

## Causa

As chaves dos dois caches não têm a empresa. Em `app/assistant/cache.py`:

```python
def exact_key(question: str) -> str:
    return hashlib.sha256(normalize(question).encode()).hexdigest()
```

```python
"SELECT response, 1 - (embedding <=> %s::vector) AS similarity FROM semantic_cache "
"ORDER BY embedding <=> %s::vector LIMIT 1"
```

## Correção e cobertura

- ADR: [0001](../adr/0001-chave-e-politica-do-cache.md)
- Itens da suíte: `inc01-vr-boreal-depois-da-estrela`, `inc01-mesma-pergunta-outra-empresa`
