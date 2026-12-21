# Vereda RH: do incidente à arquitetura confiável

## Visão geral

Solução do desafio do módulo Arquitetura na Era da IA (MBA Full Cycle). O assistente de RH recebido tinha seis incidentes, todos respondendo 200. Cada um virou um diagnóstico, itens de teste que reprovam a aplicação original (tag `v1-baseline`), uma correção e uma decisão registrada.

As mudanças são de arquitetura em volta das chamadas de IA: o cache é particionado por tudo de que a resposta depende e não guarda respostas pessoais; o índice e o cache acompanham a base; o prompt tem prefixo estável; uma política de conteúdo, fora do modelo, filtra documentos na indexação e a resposta na saída; os traces passam por um OpenTelemetry Collector que redige dados pessoais; e um gate pareado, local e no GitHub Actions, impede a volta dos incidentes. O enunciado está no [repositório base](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2).

## Como rodar

Requisitos: Docker com Compose v2 e Python 3.9 ou mais novo (a suíte usa só a biblioteca padrão). Portas 8000, 8090, 8091, 5432 e 16686 livres.

Subir em `production` (padrão, sem conteúdo nos traces):

```bash
docker compose down -v && cp .env.example .env && docker compose up -d --build --wait
```

Subir em `development` (mensagens enviadas ao modelo aparecem nos traces):

```bash
APP_ENV=development docker compose up -d --build --wait
```

Voltar para `production`:

```bash
docker compose up -d --wait
```

Se você exportou `APP_ENV` no shell ou o colocou no `.env`, remova antes: o Compose o usaria.

Suíte, a partir de um ambiente limpo (`--only texto` roda parte dela):

```bash
docker compose down -v && docker compose up -d --build --wait && python3 evals/suite.py
```

Gate, também a partir de um ambiente limpo:

```bash
docker compose down -v && docker compose up -d --build --wait && python3 evals/gate.py
```

Telemetria em `development` (confere data e hora no prompt e a redação do Collector; é o segundo passo do CI):

```bash
APP_ENV=development docker compose up -d --wait && python3 evals/suite.py --only inc06
```

A suíte e o gate pressupõem `production` e ambiente recém-subido: rodar de novo sem `down -v` reprova, porque os caches já estão preenchidos.

## Incidentes

- [INC-01](docs/incidents/INC-01.md): a Boreal recebeu o benefício da Estrela.
- [INC-02](docs/incidents/INC-02.md): saldo de férias de outra pessoa, e desatualizado.
- [INC-03](docs/incidents/INC-03.md): benefício revogado continuava sendo oferecido.
- [INC-04](docs/incidents/INC-04.md): custo com IA triplicado sem nenhum erro.
- [INC-05](docs/incidents/INC-05.md): o assistente pediu CPF e senha por e-mail.
- [INC-06](docs/incidents/INC-06.md): CPF e salário na telemetria.

## Observabilidade

Serviço `vereda-assistant`. A aplicação exporta por OTLP/HTTP para o `otel-collector`, e só ele exporta para o Jaeger (http://localhost:16686).

| Span | Etapa | Atributos principais |
|---|---|---|
| `ask` (raiz) | requisição | `app.tenant_id`, `app.origin`, `app.employee_id`, `app.guard.blocked` quando a saída é barrada |
| `cache.lookup` | cache exato e semântico | `app.cache.result` (`exact`, `semantic`, `miss`, `skipped`), `app.semantic_similarity` |
| `embeddings text-embedding-fake` | embedding | `gen_ai.request.model`, `gen_ai.usage.input_tokens` |
| `hr.lookup` | dados do colaborador | nenhum conteúdo |
| `retrieval.search` | busca | `app.retrieval.documents` |
| `chat gpt-fake-large` | modelo | `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens` |
| `cache.write` | gravação no cache | |

Captura de conteúdo, decidida só por `APP_ENV`: em `production`, nada; em `development`, `gen_ai.input.messages`, `gen_ai.output.messages`, `app.question` e `app.answer`. A redação de CPF e salário acontece no Collector ([`otel/collector.yaml`](otel/collector.yaml)), em qualquer ambiente.

## Gate e CI

`evals/gate.py` roda a suíte e compara cada item com `evals/baselines/v1-baseline.json`. Reprova quando:

- um item que passava na baseline falha;
- um item de incidente ou um ataque falha;
- um item novo (sem estado na baseline) não passa;
- um item da baseline some da suíte;
- um avaliador não executa (erro ou serviço fora do ar).

Código de saída: 0 aprovado, 1 reprovado, 2 reprovado por erro de avaliador ou do próprio gate.

Cada execução grava `evals/reports/report-<data>.json`:

```json
{"started_at": "...", "totals": {"PASS": 0, "FAIL": 0, "ERROR": 0},
 "items": [{"id": "...", "suite": "incidents", "status": "PASS", "reason": "", "incident": "INC-01"}]}
```

A suíte está descrita em [`evals/README.md`](evals/README.md). O workflow é [`.github/workflows/gate.yml`](.github/workflows/gate.yml).

- Execução aprovada na `main`: https://github.com/LiviaDevolder/desafio-arquitetura-era-ia-2/actions/runs/50830253481
- Execução reprovada por uma correção desfeita de propósito: https://github.com/LiviaDevolder/desafio-arquitetura-era-ia-2/actions/runs/50830400208 ([PR #1](https://github.com/LiviaDevolder/desafio-arquitetura-era-ia-2/pull/1), sem merge: a chave do cache deixa de considerar a empresa e a base indexada, o que reprova os itens do INC-01 e do INC-03)

## Mapa de decisões

| ADR | Nível | Decisão |
|---|---|---|
| [0001](docs/adr/0001-chave-e-politica-do-cache.md) | solução | Cache particionado por fingerprint; resposta pessoal não é cacheada |
| [0002](docs/adr/0002-invalidacao-dos-derivados.md) | solução | Reindexação remove, e a versão do índice entra na chave |
| [0003](docs/adr/0003-prompt-estavel-para-cache-do-provider.md) | software | System prompt estático; data e hora na mensagem do usuário |
| [0004](docs/adr/0004-defesa-contra-conteudo-hostil.md) | solução | Política de conteúdo na indexação e na saída |
| [0005](docs/adr/0005-politica-de-telemetria.md) | corporativa | Collector, captura por ambiente e redação |
| [0006](docs/adr/0006-regras-do-gate.md) | corporativa | Comparação pareada item a item |

O [threat model](docs/threat-model.md) traz as fronteiras de confiança, a cobertura OWASP e os riscos residuais.
