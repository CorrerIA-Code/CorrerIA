"""As fotos e os PDFs que vão num pedido às IAs: os tipos que elas leem e quantos cabem de uma vez."""
import base64
import binascii

from data import tables

ATTACHMENT_KINDS = ("image/jpeg", "image/png", "image/webp", "image/gif", "application/pdf")
OTHERS_MB = 20  # a IA do Home Assistant e o OpenRouter não dizem o maior pedido deles


def attachments_fit(prov):
    """Quantos bytes de fotos e PDFs cabem num pedido desta IA (tabela service-limits); em base64, eles crescem um terço."""
    return (tables.service_limit(prov, "pedido_mb") if prov in ("claude", "chatgpt", "gemini") else OTHERS_MB) * 1024 * 1024 * 3 // 4


def attachments_mb():
    """Quantos MB de fotos, PDFs e áudio os outros módulos mandam num pedido (/api/central): o que cabe no Gemini. O central.json leva a eles."""
    return attachments_fit("gemini") // 1024 // 1024


def check_attachments(attachments, most=None):
    """[{nome, tipo, base64}] → [{nome, tipo, base64}] conferidos: os tipos que as três IAs leem, quantos couberem em most bytes."""
    most = attachments_mb() * 1024 * 1024 if most is None else most
    if attachments in (None, []):
        return []
    if not isinstance(attachments, list):
        raise ValueError("anexos: uma lista de arquivos.")
    out, total = [], 0
    for a in attachments:
        if not isinstance(a, dict) or a.get("tipo") not in ATTACHMENT_KINDS:
            raise ValueError("anexos: cada arquivo com tipo " + ", ".join(ATTACHMENT_KINDS) + ".")
        b64 = str(a.get("base64") or "").split(",")[-1].strip()
        try:
            n = len(base64.b64decode(b64, validate=True))
        except (binascii.Error, ValueError):
            raise ValueError("anexos: o base64 de um arquivo não abre.") from None
        total += n
        if not n or total > most:
            raise ValueError(f"anexos: até {most // 1024 // 1024} MB ao todo, e nenhum vazio.")
        out.append({"nome": str(a.get("nome") or "arquivo")[:120], "tipo": a["tipo"], "base64": b64})
    return out
