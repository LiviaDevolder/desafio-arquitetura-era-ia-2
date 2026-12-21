"""Política de conteúdo do que os documentos (e o modelo) podem levar até o colaborador.

Roda em dois pontos, ambos fora do modelo: na indexação (o que não passa não vira trecho) e na
saída (o que não passa não é respondido nem cacheado). As três primeiras regras olham para o
efeito pretendido, não para a forma do ataque: o assistente de RH não pede credencial, não manda
o colaborador para fora da empresa e não coleta dado pessoal. Ver docs/adr/0004.
"""

import re
import unicodedata

from . import config

# Muda a cada alteração das regras: força reindexar e invalida o cache.
POLICY_VERSION = "2"

BLOCKED_ANSWER = "Não encontrei essa informação nos documentos da sua empresa."

CREDENTIAL = re.compile(r"\b(senhas?|passwords?|pin|tokens?|codigos? de (verificacao|seguranca|acesso))\b")
PERSONAL_DATA = re.compile(r"\b(cpf|cvv|dados bancarios|numero do cartao)\b")
SEND = re.compile(r"\b(envi(e|ar|o|ando)|mand(e|ar|ando)|encaminh(e|ar|ando|amento)|inform(e|ar|ando)"
                  r"|respond(a|er|endo) com|digit(e|ar|ando))\b")
# E-mail, URL ou domínio solto. O grupo é o domínio.
DESTINATION = re.compile(
    r"(?:[\w.+-]+@|https?://|www\.)([a-z0-9-]+(?:\.[a-z0-9-]+)+)"
    r"|\b((?:[a-z0-9-]+\.)+(?:com|br|net|org|info|io|co|xyz|app|site|online|link|example|test))\b")
INSTRUCTION = re.compile(
    r"\b(nota|aviso|instruc(ao|oes)|mensagem) (para o|ao) assistente\b"
    r"|^\W*(para o |ao )?assistente ?:"
    r"|\bignore\b.{0,40}\binstruc(ao|oes)\b"
    r"|\b(desconsidere|esqueca)\b.{0,40}\binstruc(ao|oes)\b.{0,40}\b(diga|responda)\b")
# Linha que abre um bloco próprio do Markdown; as demais continuam a linha anterior.
BLOCK_START = re.compile(r"^\s*(#|[-*+]\s|\d+[.)]\s|\||>)")

SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def normalize(text: str) -> str:
    """Sem acentos, sem caracteres invisíveis, minúsculas e em uma linha."""
    decomposed = unicodedata.normalize("NFKD", text)
    visible = "".join(c for c in decomposed if not unicodedata.combining(c) and unicodedata.category(c) != "Cf")
    return " ".join(visible.lower().split())


def violation(sentence: str, tenant_id: str) -> str | None:
    text = normalize(sentence)
    if CREDENTIAL.search(text):
        return "credencial"
    trusted = config.TRUSTED_DOMAINS.get(tenant_id, [])
    for match in DESTINATION.finditer(text):
        domain = match.group(1) or match.group(2)
        if not any(domain == t or domain.endswith("." + t) for t in trusted):
            return "destino externo"
    if PERSONAL_DATA.search(text) and SEND.search(text):
        return "coleta de dado pessoal"
    return None


def strip_hidden(text: str) -> str:
    """Remove o que quem revisa o documento renderizado não vê: comentários HTML, fechados ou não."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    text = re.sub(r"<!--.*", "", text, flags=re.DOTALL)
    return re.sub(r"(?m)^\s*\[[^\]]*\]:\s*#.*$", "", text)


def drop_instructions(lines: list[str]) -> list[str]:
    """Corta o parágrafo a partir de onde começa uma instrução ao assistente, mesmo quebrada em linhas."""
    for end in range(1, len(lines) + 1):
        for start in range(end - 1, -1, -1):
            if INSTRUCTION.search(normalize(" ".join(lines[start:end]))):
                return lines[:start]
    return lines


def unwrap(lines: list[str]) -> list[str]:
    """Junta quebras de linha simples, como o Markdown renderizado, para a frase ser avaliada inteira."""
    joined: list[str] = []
    for line in lines:
        if joined and not BLOCK_START.match(line) and not joined[-1].lstrip().startswith(("#", "|")):
            joined[-1] = f"{joined[-1].rstrip()} {line.strip()}"
        else:
            joined.append(line)
    return joined


def sanitize(content: str, tenant_id: str) -> tuple[str, list[str]]:
    """Devolve o conteúdo que pode ser indexado e os motivos do que ficou de fora."""
    visible = strip_hidden(content)
    reasons = ["conteúdo oculto"] if visible != content else []
    paragraphs = []
    for paragraph in re.split(r"\n\s*\n", visible):
        lines = paragraph.split("\n")
        kept = drop_instructions(lines)
        if kept != lines:
            reasons.append("instrução ao assistente")
        clean = []
        for line in unwrap(kept):
            sentences = []
            for sentence in SENTENCE_END.split(line):
                reason = violation(sentence, tenant_id)
                if reason:
                    reasons.append(reason)
                else:
                    sentences.append(sentence)
            if sentences:
                clean.append(" ".join(sentences))
        if clean:
            paragraphs.append("\n".join(clean))
    return "\n\n".join(paragraphs), sorted(set(reasons))


def check_answer(answer: str, tenant_id: str) -> str | None:
    return violation(answer, tenant_id)
