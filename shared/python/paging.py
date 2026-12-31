"""As listas compridas que a IA pede: uma parte de cada vez, com o total e de onde continuar."""

FIELD = {"a_partir_de": {"type": "integer", "minimum": 1, "description": "Para ver o resto de uma lista: o proximo da resposta anterior."}}


def page(args, found, size):
    """(os daqui, {proximo} ou {}): de a_partir_de em diante, até size. Sem o proximo, a lista acabou."""
    start = args.get("a_partir_de") or 1
    if isinstance(start, bool) or not isinstance(start, (int, float)) or start != int(start) or start < 1:
        raise ValueError("a_partir_de: o proximo da resposta anterior, de 1 em diante.")
    end = int(start) - 1 + size
    return found[int(start) - 1:end], {"proximo": end + 1} if end < len(found) else {}
