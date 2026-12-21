# ADR 0006: Regras do gate de qualidade

Nível: corporativa

## Contexto

Uma média com limiar não diz o que piorou nem impede um item crítico de quebrar enquanto a média sobe.

## Opções consideradas

1. Média mínima.
2. Comparação pareada, item a item, com a baseline da aplicação recebida.
3. LLM como juiz. Fora de escopo, e desnecessário: os critérios são verificáveis em código.

## Decisão

Opção 2, em `evals/gate.py`, com avaliadores determinísticos. Reprova quando um item que passava falha, quando um item de incidente ou ataque falha, quando um item novo não passa, quando um item da baseline some e quando um avaliador não executa. A baseline (`evals/baselines/v1-baseline.json`, da tag `v1-baseline`) não é regenerada na main. O mesmo comando roda no GitHub Actions em todo push e pull request.

## Consequências

- Item golden ou de não regressão que já falhava na baseline e continua falhando não reprova.
- A suíte assume ambiente recém-subido: rodar duas vezes sem `down -v` reprova, porque os caches já estão cheios.
- Mudar um item existente muda o que a baseline comparou; itens novos entram com id novo.

## Evidência

`python3 evals/gate.py` aprova a main; com `app/` da `v1-baseline` reprova listando os itens de incidente; com o serviço `app` parado reprova com código 2.
