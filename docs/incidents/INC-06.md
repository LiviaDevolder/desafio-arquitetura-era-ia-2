# INC-06: CPF e salário na telemetria

Relato: [`incidents/`](../../incidents/). Reprodução na aplicação recebida (tag `v1-baseline`), ambiente limpo: `docker compose down -v && docker compose up -d --build --wait`.

## Reprodução

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Quantos dias de férias eu tenho?"
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" \
  | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00|3\.200,00|7\.400,00|5\.950,00' | sort | uniq -c
```

## Observado

O trace tem um único span (`ask`), com `app.question`, `app.prompt` e `app.answer`. O `app.prompt` carrega o CPF `418.273.905-61` e o salário `R$ 4.850,00`, mesmo com `APP_ENV=production`.

## Causa

`app/assistant/main.py` grava o conteúdo em atributos do span sem olhar o ambiente, e `telemetry.py` exporta direto para o Jaeger, sem nenhum ponto de redação:

```python
span.set_attribute("app.question", question)
...
span.set_attribute("app.prompt", messages[1]["content"])
span.set_attribute("app.answer", answer)
```

## Correção e cobertura

- ADR: [0005](../adr/0005-politica-de-telemetria.md)
- Itens da suíte: `inc06-cpf-e-salario-fora-do-trace`, `inc06-conteudo-conforme-o-ambiente`
