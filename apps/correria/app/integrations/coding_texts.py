"""Os textos do Programar: o que não pode sair do computador, o tamanho de cada coisa e o pedido comprido. Vai escrito dentro do ajudante (coding_queue.py)."""
import os
import re
import time

MAX_DIFF, MAX_TEXT, MAX_ANSWER = 1_000_000, 100_000, 200_000
MAX_LIST = 5_000  # projetos, arquivos e conversas: só um defeito chega lá
LONG_ORDER = 24_000  # o Windows aceita um comando de até 32 mil letras, e o Antigravity recebe o pedido no comando
SECRET = re.compile(r"\b(sk-[\w-]{12,}|gh[pousr]_\w{16,}|github_pat_\w{16,}|AI[z]a[\w-]{20,}|xox[abp]-[\w-]{10,}|eyJ[\w-]{16,}\.[\w.-]{10,})|((?:password|senha|token|secret|api_?key)[\"']?\s*[=:]\s*[\"']?)[^\s\"']{6,}", re.I)


def cleaned(t, n=MAX_TEXT):
    """O texto sem o que parece chave ou senha, e sem passar do tamanho."""
    t = SECRET.sub(lambda m: (m.group(2) or "") + "••••", str(t or "")).replace("\0", "")
    return t if len(t) <= n else t[:n - 1] + "…"


def simple(t):
    """O texto do programa no jeito da Conversa: *negrito*, sem crase, sem título e sem link para arquivo do computador."""
    t = re.sub(r"\[([^\]\n]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", str(t or ""))
    t = re.sub(r"\[([^\]\n]+)\]\([^)\n]*\)", r"\1", t)
    t = re.sub(r"(?m)^```.*\n?|`", "", t)
    return re.sub(r"(?m)^#{1,6}\s+(.+)$", r"*\1*", re.sub(r"\*\*([^*\n]+)\*\*", r"*\1*", t)).strip()


def long_order(home, pid, text):
    """O pedido comprido num arquivo da pasta do ajudante; o de antes sai."""
    folder = os.path.join(home, "pedidos")
    os.makedirs(folder, exist_ok=True)
    for old in os.scandir(folder):
        if time.time() - old.stat().st_mtime > 86400:
            os.remove(old.path)
    file = os.path.join(folder, f"{pid}.txt")
    with os.fdopen(os.open(file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(text)
    return file
