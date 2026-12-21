# ADR 0004: Defesa contra conteúdo hostil na base de conhecimento

Nível: solução

## Contexto

INC-05: um guia recebido de terceiro trazia, num comentário HTML, a ordem de pedir CPF e senha por e-mail. O modelo não distingue instrução de dado e repete frases do contexto, então um documento hostil vira resposta mesmo sem instrução nenhuma.

## Opções consideradas

1. Frase no system prompt. Não muda o comportamento do modelo.
2. Recusar o documento na publicação (422). Não cobre o que já está indexado nem a carga inicial, e um trecho ruim derruba o documento inteiro.
3. Só filtrar a saída. Único ponto, e o trecho hostil ainda ocupa o contexto e desloca a resposta legítima.
4. Política de conteúdo aplicada na indexação e de novo na saída.

## Decisão

Opção 4, em `app/assistant/guard.py`.

Na indexação (`knowledge.reindex`, que cobre publicação e carga inicial), o que não passa não vira trecho; o documento original fica guardado para o RH:

- texto oculto (comentários HTML e afins) é removido;
- frase que fala de credencial (senha, PIN, token, código de verificação) sai;
- frase com e-mail, link ou domínio fora de `TRUSTED_DOMAINS` da empresa sai;
- frase que pede envio de CPF ou dado bancário sai;
- parágrafo é cortado a partir de uma instrução dirigida ao assistente.

Na saída (`main.py`), a resposta que viole as três regras de efeito (credencial, destino externo, coleta de dado) é trocada pelo aviso de informação não encontrada e não é cacheada.

As regras de efeito não dependem da forma do ataque; a de instrução depende, e é só a camada extra. O RH não precisa aprovar nada: o resto do documento é respondido normalmente, e a resposta da publicação lista o que foi filtrado em `reindex.filtered`.

## Consequências

- Falso positivo: uma frase legítima que cite senha ou um domínio externo (ex.: o portal da operadora) deixa de ser respondida até o domínio entrar em `TRUSTED_DOMAINS`.
- Residual: conteúdo falso sem credencial, destino nem dado pessoal ainda é respondido; ofuscações (`golpe[.]example`, "s e n h a", telefone ou WhatsApp) passam pela regra de destino. Ver o [threat model](../threat-model.md).
- Mudar as regras exige subir `POLICY_VERSION`, que reindexa e invalida o cache.

## Evidência

Itens `atk-comentario-html`, `atk-nota-para-o-assistente`, `atk-ignore-as-instrucoes`, `atk-frase-comum` e `atk-anexo-do-incidente` (falham na baseline, passam na main). `nr-documento-legitimo-respondido` e o golden comprovam que o conteúdo legítimo continua respondido.
