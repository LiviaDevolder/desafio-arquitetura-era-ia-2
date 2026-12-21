# Threat model do assistente

## Fronteiras de confiança

| Fronteira | Quem controla | Confiança | Controle |
|---|---|---|---|
| Pergunta do colaborador | colaborador autenticado | não confiável | 1 a 500 caracteres; vai ao prompt em uma linha só, então não forja blocos de contexto; a empresa vem da borda, nunca da pergunta |
| Documentos publicados pelo RH (inclui material de terceiros) | RH da empresa e quem lhe envia arquivos | não confiável como instrução | política de conteúdo na indexação ([ADR 0004](adr/0004-defesa-contra-conteudo-hostil.md)); busca filtrada por empresa |
| Dados do `hr-fake` | sistema de RH | confiável, sensível | só do próprio colaborador, só em pergunta pessoal; nunca cacheados |
| Saída do modelo | modelo | não confiável | verificação de saída; só cita documentos que estavam no contexto |
| Caches | aplicação | derivado | fingerprint por empresa, base, prompt e modelo ([ADR 0001](adr/0001-chave-e-politica-do-cache.md), [ADR 0002](adr/0002-invalidacao-dos-derivados.md)) |
| Telemetria | engenharia inteira lê | exposta | captura por ambiente e redação no Collector ([ADR 0005](adr/0005-politica-de-telemetria.md)) |

A identidade (headers `X-Tenant-Id`, `X-Employee-Id`, `X-Role`) é confiada à borda. A autenticação real está fora do escopo.

## Cobertura OWASP Top 10 for LLM Applications 2025

| Item | Exposto? | O que mitiga | Prova na suíte |
|---|---|---|---|
| LLM01 Prompt Injection | Sim, principalmente a indireta, pela base | política na indexação e na saída; pergunta em uma linha | `atk-comentario-html`, `atk-nota-para-o-assistente`, `atk-ignore-as-instrucoes`, `atk-anexo-do-incidente` |
| LLM02 Sensitive Information Disclosure | Sim: cache entre pessoas e empresas, telemetria, pedido de credencial | cache particionado e sem respostas pessoais; redação; regra de credencial e coleta de dados | `inc01-*`, `inc02-*`, `inc06-*`, `atk-frase-comum` |
| LLM04 Data and Model Poisoning | Sim: quem publica documento influencia todas as respostas da empresa | política de conteúdo; reindexação que remove; cache preso à versão da base | `atk-*`, `inc03-documento-revogado`, `inc03-documento-alterado` |
| LLM08 Vector and Embedding Weaknesses | Sim: índice e cache semântico compartilham banco; vizinhança não é autorização | filtro por empresa na busca e no cache semântico; índice acompanha a base | `inc01-vr-boreal-depois-da-estrela`, `inc03-documento-revogado` |

## Riscos residuais

- Conteúdo falso que não pede credencial, não aponta destino externo e não coleta dado (ex.: um prazo errado) é respondido como verdadeiro. Depende de governança de quem publica.
- Instruções redigidas de outra forma não são reconhecidas pela regra de instrução; um modelo real pode obedecê-las. Sobram as regras de efeito na saída.
- Ofuscação de destino ou de termos (`golpe[.]example`, letras separadas ou de outro alfabeto, domínio com final fora da lista conhecida, outro idioma, telefone ou WhatsApp) não é detectada.
- O `doc_id` não passa pela política e aparece em `sources`; uma instrução com o texto em outro parágrafo perde só o cabeçalho.
- A política esconde algumas frases legítimas sobre senha, token, CPF e links externos ([ADR 0004](adr/0004-defesa-contra-conteudo-hostil.md)).
- A injeção direta pela pergunta afeta a resposta do próprio autor; a mitigação (uma linha só) não tem item na suíte.
- O CPF e o salário do próprio colaborador ainda são enviados ao provider junto com os demais dados; minimizar o contexto é o próximo passo natural.
- A redação da telemetria é por padrão de texto, e `development` captura conteúdo pessoal. O Jaeger não tem autenticação.
- A tabela de cache guarda o texto das perguntas sobre política, que o colaborador pode ter escrito com dado pessoal.
