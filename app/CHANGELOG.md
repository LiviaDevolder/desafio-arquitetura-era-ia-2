# Changelog do assistente

## 2026-12-21
- Cache de respostas separado por empresa, base indexada, prompt e modelo; perguntas sobre a própria situação não usam cache (INC-01, INC-02).
- A data e a hora passam para a mensagem do usuário; o system prompt fica estático para o cache do provider (INC-04). O modelo continua recebendo as duas em toda chamada.
- A reindexação apaga os trechos de documentos removidos (INC-03).
- Política de conteúdo na indexação e na saída (INC-05).
- Traces passam pelo OpenTelemetry Collector, com redação de CPF e salário; conteúdo só é capturado em development (INC-06).

## 2026-08-12
- O assistente passa a receber a data e a hora atuais no início das instruções do modelo. Pedido do produto: responder perguntas que dependem do dia, como prazos de solicitação de férias.

## 2026-07-20
- Cache semântico de respostas no pgvector: perguntas parecidas reaproveitam uma resposta já gerada (similaridade mínima de 0,92). Objetivo: reduzir custo e tempo de resposta.

## 2026-07-01
- Cache exato de respostas: a mesma pergunta não chama o modelo de novo.

## 2026-06-10
- O RH de cada empresa publica e revoga documentos pelo painel (`/admin/documents`), com reindexação automática.

## 2026-05-15
- Traces enviados ao Jaeger com a pergunta, o prompt e a resposta, para facilitar o atendimento do suporte.

## 2026-05-02
- Lançamento do assistente para as duas primeiras empresas clientes: Padaria Estrela e Metalúrgica Boreal.
