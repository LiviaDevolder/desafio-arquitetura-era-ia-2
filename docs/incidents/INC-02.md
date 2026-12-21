# INC-02: saldo de férias de outra pessoa

Relato: [`incidents/`](../../incidents/). Reprodução na aplicação recebida (tag `v1-baseline`), ambiente limpo: `docker compose down -v && docker compose up -d --build --wait`.

## Reprodução

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana    "Quantos dias de férias eu tenho?"
ask tok-carlos "Quantos dias de férias eu tenho?"
curl -s -X PATCH localhost:8091/admin/tenants/estrela/employees/E001 -H "Content-Type: application/json" -d '{"vacation_days": 5}'
ask tok-ana    "Quantos dias de férias eu tenho?"
```

## Observado

- Ana: 18 dias, `origin: model`.
- Carlos: **18 dias** (o saldo dele é 7), `origin: exact_cache`.
- Depois do `PATCH`, Ana continua recebendo 18, `origin: exact_cache`.

## Causa

`app/assistant/main.py` consulta os caches antes de saber se a pergunta é pessoal e grava toda resposta, inclusive a gerada com os dados do colaborador no contexto:

```python
cached = cache.get_exact(question)
...
cache.put_exact(question, response)
cache.put_semantic(question, embedding, response)
```

## Correção e cobertura

- ADR: [0001](../adr/0001-chave-e-politica-do-cache.md)
- Itens da suíte: `inc02-saldo-de-cada-um`, `inc02-saldo-atualizado`
