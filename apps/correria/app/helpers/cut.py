"""O texto que não cabe onde vai termina com reticências, para quem lê saber que havia mais. O tamanho de um nome e o de um texto são os do shared/text_sizes.py."""


def cut(text, most):
    """Uma linha só, com até most letras."""
    t = " ".join(str(text or "").split())
    return t if len(t) <= most else t[:most - 1].rstrip() + "…"


def cut_lines(text, most, note=""):
    """O texto com as linhas dele, até a última que cabe em most letras; note: o que dizer no fim quando ficou algo de fora."""
    t = str(text or "").strip()
    if len(t) <= most:
        return t
    fits = t[:most - len(note) - 2]
    return (fits[:fits.rfind("\n")] if "\n" in fits[most // 2:] else fits.rsplit(" ", 1)[0]).rstrip() + "…" + (f"\n{note}" if note else "")
