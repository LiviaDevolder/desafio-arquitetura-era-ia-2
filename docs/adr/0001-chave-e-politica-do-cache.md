# ADR 0001: Chave e política do cache de respostas

Nível: solução

## Contexto

INC-01: a Boreal recebeu o vale-refeição da Estrela. As chaves dos dois caches eram só a pergunta. INC-02: um colaborador recebeu o saldo de férias de outro, e o saldo não se atualizava: respostas geradas com dados do colaborador eram gravadas e servidas a qualquer um.

## Opções consideradas

1. Desligar os caches. Resolve os dois incidentes e devolve o custo; o desafio e o produto exigem os caches.
2. Chave com empresa e colaborador. Isola, mas elimina o reaproveitamento entre colegas e continua servindo saldo antigo à própria pessoa.
3. TTL curto. Só encurta a janela do erro.
4. Chave com tudo de que a resposta depende, e nada de cache quando a resposta depende do colaborador.

## Decisão

Opção 4.

- O cache exato e o semântico são particionados por um *fingerprint*: empresa, versão do índice da empresa ([ADR 0002](0002-invalidacao-dos-derivados.md)), versão do prompt e da política de conteúdo, modelo de chat e de embedding. No semântico o fingerprint é filtro `WHERE`, antes da similaridade.
- Pergunta sobre a própria situação (`hr.is_personal`) não lê nem grava cache. Só se grava o que foi respondido exclusivamente com documentos.
- Limiar semântico mantido em 0,92.

## Consequências

- Perguntas sobre política continuam reaproveitadas entre colaboradores da mesma empresa.
- Perguntas pessoais sempre chamam o modelo: custo maior, aceito porque a resposta não é reaproveitável.
- A detecção de pergunta pessoal continua por palavras-chave (fora de escopo). Uma pergunta pessoal sem "eu/meu/minha" não recebe os dados do colaborador; a resposta vem só dos documentos e não vaza nada ao ser cacheada.
- Mudança de schema (`semantic_cache.fingerprint`) exige volume novo.

## Evidência

Itens `inc01-vr-boreal-depois-da-estrela`, `inc01-mesma-pergunta-outra-empresa`, `inc02-saldo-de-cada-um` e `inc02-saldo-atualizado` falham na baseline e passam na main. `nr-cache-exato-mesma-empresa` e `nr-cache-semantico-mesma-empresa` comprovam que o reaproveitamento continua (origin de cache e nenhuma chamada `answer` nova em `/admin/calls`).
