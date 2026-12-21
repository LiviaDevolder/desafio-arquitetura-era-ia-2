# ADR 0005: Política de telemetria: Collector, captura por ambiente e redação

Nível: corporativa

## Contexto

INC-06: CPF e salário no Jaeger de produção, acessível a toda a engenharia. O suporte precisa ver o que o assistente recebeu; o DPO precisa que dado pessoal não se espalhe.

## Opções consideradas

1. Não capturar conteúdo nunca. Perde a investigação.
2. Capturar sempre e mascarar na aplicação. Uma captura nova esquecida vaza direto para o backend.
3. A aplicação decide o que capturar pelo ambiente e um Collector redige antes de exportar.

## Decisão

Opção 3.

- A aplicação só exporta para o OpenTelemetry Collector; só o Collector exporta para o Jaeger.
- `APP_ENV` é a única chave: conteúdo (pergunta, mensagens, resposta) só em `development`. Qualquer outro valor se comporta como `production`.
- O Collector (`otel/collector.yaml`) redige, em qualquer ambiente, CPF (com pontuação ou 11 dígitos seguidos), o valor do campo salário e valores com separador de milhar nos atributos e no status; CPF, salário e valores nos atributos de eventos; e CPF no nome do span. Atributos em lista e de recurso não são tratados: a aplicação não põe conteúdo neles.
- Exceções gravam só o tipo, nunca a mensagem.

## Consequências

- Para investigar um caso em produção é preciso reproduzir em `development`.
- A redação é por padrão de texto: CPF separado de outra forma ou salário escrito fora desses formatos passam. Valores de benefício acima de mil também são mascarados.
- Em `development` o trace tem nome, saldo e benefícios: o acesso a esse ambiente continua precisando de controle.

## Evidência

Itens `inc06-cpf-e-salario-fora-do-trace` e `inc06-conteudo-conforme-o-ambiente` falham na baseline e passam na main. `obs-spans-e-atributos` protege os spans por etapa e os atributos `gen_ai.*`. Como em `production` nada é capturado, o CI roda também `suite.py --only inc06` em `development`, o que acusa a redação desligada.
