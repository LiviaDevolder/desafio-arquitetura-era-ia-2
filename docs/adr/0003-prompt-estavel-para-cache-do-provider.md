# ADR 0003: Estrutura do prompt para o cache do provider

Nível: software

## Contexto

INC-04: desde 12/08 a data e a hora, com microssegundos, eram a primeira linha do system prompt. O cache do provider é por prefixo, então nenhuma chamada reaproveitava nada e a entrada inteira era cobrada a preço cheio.

## Opções consideradas

1. Retirar a data. Barato, mas desfaz uma feature pedida pelo produto.
2. Data sem hora. O prefixo quebraria uma vez por dia e o modelo perderia a hora.
3. Data ao fim do system prompt.
4. System prompt estático e data na mensagem do usuário, com o restante do que varia.

## Decisão

Opção 4. O system prompt é o manual, sem interpolação (cerca de 1.440 tokens no provider, acima do mínimo de 1.024). A data e a hora vão na mensagem do usuário, em toda chamada.

## Consequências

- O prefixo só é reaproveitado enquanto o manual for estático e ficar no início. Qualquer interpolação nova deve entrar na mensagem do usuário; o item da suíte acusa a regressão.
- Manual abaixo de 1.024 tokens também perderia o desconto.

## Evidência

Item `inc04-prefixo-no-cache-do-provider`: na baseline a segunda chamada tem `cached_tokens: 0`; na main, 1.024 ou mais. Em `development`, o atributo `gen_ai.input.messages` mostra `DATA E HORA ATUAL` na mensagem do usuário (item `inc06-conteudo-conforme-o-ambiente` confere nesse ambiente, num passo próprio do CI).
