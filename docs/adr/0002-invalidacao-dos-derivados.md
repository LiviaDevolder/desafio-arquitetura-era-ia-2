# ADR 0002: Invalidação dos derivados quando a base muda

Nível: solução

## Contexto

INC-03: o RH removeu o auxílio academia e o assistente continuou oferecendo. Havia dois derivados desatualizados: os trechos do índice (a reindexação não tratava remoção) e as respostas em cache (sem relação com a base).

## Opções consideradas

1. Apagar as linhas de cache da empresa a cada publicação ou remoção. Simples, mas uma requisição em andamento pode regravar a resposta antiga depois da limpeza.
2. TTL. O documento revogado continua valendo até expirar.
3. Versão do índice dentro da chave do cache, e reindexação que também remove.

## Decisão

Opção 3.

- `reindex` apaga os trechos de documentos que não existem mais e troca os trechos de um documento alterado numa única transação.
- `index_version` é o hash de (documento, hash do conteúdo e da política) do que está indexado. Ele entra no fingerprint do cache, então publicar ou remover torna as respostas antigas da empresa inalcançáveis, sem passo de limpeza.

## Consequências

- A invalidação é por empresa: uma publicação descarta o reaproveitamento de todas as perguntas daquela empresa. Invalidar só as respostas que citaram o documento erraria quando um documento novo passa a responder uma pergunta antiga.
- Linhas inalcançáveis ficam na tabela; uma limpeza periódica é assunto de operação.
- Se a base voltar exatamente ao estado anterior, as respostas daquele estado voltam a valer, o que é correto.
- Cada `/ask` faz uma consulta a mais para calcular a versão.

## Evidência

Itens `inc03-documento-revogado` (pergunta já feita e pergunta nova) e `inc03-documento-alterado`: falham na baseline e passam na main.
