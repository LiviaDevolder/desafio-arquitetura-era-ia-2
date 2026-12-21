# INC-04: custo triplicou sem erro

Relato: [`incidents/`](../../incidents/). Reprodução na aplicação recebida (tag `v1-baseline`), ambiente limpo: `docker compose down -v && docker compose up -d --build --wait`.

## Reprodução

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
curl -s -X POST localhost:8090/admin/reset
ask tok-daniela "Qual a operadora do plano de saúde?"
ask tok-daniela "As férias coletivas são descontadas do saldo?"
curl -s "localhost:8090/admin/calls?last=10"
```

## Observado

Duas chamadas `answer` seguidas, com `cached_tokens: 0` nas duas (entrada de 1.643 e 1.657 tokens, US$ 0,0045 cada). Com o prefixo reaproveitado, a maior parte da entrada sairia a 10% do preço. O relato coincide com a entrada de 12/08 do `app/CHANGELOG.md`.

## Causa

`app/assistant/prompt.py` coloca a data e a hora, com microssegundos, na **primeira linha** do system prompt. O cache do provider é por prefixo, então nada depois dela é reaproveitado:

```python
def system_prompt() -> str:
    now = datetime.now(BRT).isoformat()
    return f"Data e hora atual: {now}\n\n{MANUAL}"
```

## Correção e cobertura

- ADR: [0003](../adr/0003-prompt-estavel-para-cache-do-provider.md)
- Itens da suíte: `inc04-prefixo-no-cache-do-provider`
