"""Os produtos de limpeza que faltam, para o cartão do CronologIA. Só os nomes saem daqui: os consumíveis do InventarIA que acabam até
`ate`, os itens da Reposição na hora de repor e os da lista de compras; de cada um, só o que é de limpeza (is_cleaning ou a categoria
Limpeza do InventarIA)."""
import re
import unicodedata

MORE = 12
# a palavra inteira, sem acento; o que tem outra vida na casa (escova de dentes, pano de prato novo, sabonete) fica de fora
CLEANING_ONES = re.compile(
    r"\b(?:agua sanitaria|candida|detergente|desinfetante|desengordurante|desengraxante|limpador|limpa (?:vidros?|pisos?|forno|aluminio|inox|carpete|pedras?)|"
    r"multiuso|multi uso|alvejante|cloro|sabao em (?:po|barra|pedra)|sabao (?:liquido|de coco)|lava (?:roupas?|loucas?)|amaciante|tira manchas?|"
    r"lustra moveis|cera (?:liquida|para piso|de piso)|saponaceo|esponjas?(?: de (?:aco|louca|limpeza))?|palha de aco|la de aco|"
    r"panos? (?:de (?:chao|limpeza|microfibra)|multiuso)|flanelas?|vassouras?|rodos?|mop|refil (?:de|do|para) mop|pas? de lixo|baldes?|"
    r"sacos? (?:de|para) lixo|luvas? (?:de (?:borracha|limpeza|latex)|para limpeza)|removedor|limpeza pesada|pedra sanitaria|"
    r"bloco sanitario|escovas? (?:sanitaria|de limpeza|de lavar)|alcool(?! em gel| gel| para maos)(?: (?:liquido|de limpeza|70|46))?)\b")
# parece, e não é: o do corpo, o da comida, o do bebê, o do carro e o de outro uso
NO = re.compile(r"\b(?:facial|rosto|corpo|corporal|banho|intim[oa]|bebe|infantil|maquiagem|esmalte|dentes?|dental|cabelo|pele|automotiv[oa]|carro|"
                 r"piscina|bolo|cozinhar|combustivel|brinquedo|lente|oculos)\b")


def _norm(s):
    t = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode("ascii").lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def is_cleaning(name):
    n = _norm(name)
    return bool(CLEANING_ONES.search(n)) and not NO.search(n)


def still_missing(consumables, expired_items, item_list, until, similar):
    """[nomes], no máximo 12, sem repetir: `parecido(nome, nomes)` diz qual dos que já entraram é o mesmo produto."""
    names = [c["nome"] for c in consumables if (c.get("dura_ate") or "9999") <= until and (_norm(c.get("detalhe")) in ("limpeza", "produtos de limpeza") or is_cleaning(c["nome"]))]
    names += [n for n in [*expired_items, *item_list] if is_cleaning(n)]
    out = []
    for n in names:
        if not similar(n, out):
            out.append(n)
    return out[:MORE]
