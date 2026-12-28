"""A busca mais solta, quando a loja não tem o item igual."""
import os
import re

from ai import meaning
from data import files as data_files
from helpers import text
from matching import item_name, match, vocabulary
import settings
from stores import direct as stores_direct

# ----------
# O diagnóstico, com um lava-louças em pó comum nas lojas com busca no site: os sites responderam (200) e acharam o produto;
# o que caía era o casamento, quando a pessoa escreve o tipo de outro jeito que a loja ("sabão em pó para lava-louças" contra
# "Detergente em Pó para Lava-Louças"): a loja devolvia o produto certo e o tipo (a primeira palavra) não batia. O item que
# não acha nada pelo nome inteiro é procurado de novo, cada vez mais solto (termos_relaxados): sem o tamanho e a embalagem
# ("1 kg", "3 em 1", "pote", "refil"); a marca e o tipo (sem o que vem depois da marca ou de um "com"); só o tipo. O casamento
# solto (casa_solto) pede a marca (quando o item tem) e as palavras do termo menos a primeira, o tipo, que é o que a loja escreve
# de outro jeito (de 3 palavras para cima; com menos, todas), com a palavra parecida só até 2 letras de diferença ("louça" e
# "louças", não "lavagem"); "lava-roupas em pó" não é "lava-louças em pó". Nunca deixa de fora uma
# restrição ("sem lactose"). O achado assim é «parecido» (PARECIDOS, por loja; não ensina o código de barras nem a seção) e
# a tela diz. Só no Buscar item (até MAX_FOCADA itens): na busca de tudo, dezenas de itens, seriam centenas de pedidos a
# mais (o item que ficou sem preço tem o Buscar item), e o Comparar procura o mesmo produto, não um parecido.
PARECIDOS = os.path.join(settings.DATA, "parecidos.json")
GRANEL_SECOES = ("limpeza", "higiene", "pet", "bebida", "mercearia")


def _maiores(chave, nome, reg, cand):
    """O item de limpeza, higiene, pet, bebidas ou mercearia que só achou embalagens pequenas busca também a
    grande ("<item> 5 L"), para o Comparar tamanhos ter o galão e o fardo."""
    tams = [c["tam"] for c in cand if c.get("tam") and c["tam"][1] in ("L", "kg")]
    if not tams or not any(s in (c.get("secao") or "") for c in cand for s in GRANEL_SECOES):
        return []
    un = max({t[1] for t in tams}, key=[t[1] for t in tams].count)
    maior = max(t[0] for t in tams if t[1] == un)
    if maior >= 5:
        return []
    termo = " ".join(stores_direct.UNIDADE_NOME.sub(" ", str(nome)).split()) + (" 5 L" if un == "L" else " 5 kg")
    res = stores_direct.busca_vtex(chave, termo, reg, 12)
    return [c for c, ok in zip(res, match.casa_lista(nome, [c["busca_em"] for c in res], nomes=[c["nome"] for c in res]))
            if ok and c.get("tam") and c["tam"][1] == un and c["tam"][0] > maior]
EMBALAGEM = re.compile(r"\b(?:\d+\s*em\s*\d+|potes?|refil|pacotes?|caixas?|embalage(?:m|ns)|sach[eê]s?|frascos?|latas?|garrafas?|pack|econ[oô]mica|unidades?|unid|und)\b", re.I)


# 1.110.0 (o «Lava-louças em pó» que virou um limpador cremoso numa farmácia): a busca solta pode tirar a marca, as
# variantes ("3 em 1", "com secante") e o tamanho, nunca o tipo do produto: o nome até a forma ("Lava-louças em pó",
# "Sabão líquido", "Detergente em gel") ou, sem forma, a primeira palavra inteira ("Amaciante", "Lava-louças")
FORMA_TIPO = re.compile(r"\b(?:em\s+p[oó]|em\s+gel|em\s+c[aá]psulas?|em\s+barras?|em\s+tabletes?|em\s+pastilhas?|em\s+creme|em\s+spray|"
                        r"l[ií]quid[oa]s?|cremos[oa]s?)\b", re.I)


def tipo_nucleo(item):
    """O tipo do produto do item, que a busca solta mantém ("" sem nome)."""
    base = " ".join(EMBALAGEM.sub(" ", stores_direct.UNIDADE_NOME.sub(" ", str(item or ""))).split())
    m = FORMA_TIPO.search(base)
    if m and 1 <= len(vocabulary.palavras_busca(base[:m.start()])) <= 3:
        return base[:m.end()].strip()
    ws = base.split()
    # 1.110.2 (a simulação: o «Extrato de tomate» virava "Extrato" e achava o «Extrato de Própolis»): "<tipo> de <x>" fica inteiro
    if len(ws) >= 3 and text.norm(ws[1]) in match.DE_LIGA and vocabulary.palavras_busca(ws[2]) and text.norm(ws[2]) not in vocabulary.vocab()["marcas"]:
        return " ".join(ws[:3])
    return ws[0] if ws else ""


def palavras_tipo(item):
    """As palavras do tipo que a busca solta exige: as do tipo_nucleo; com "para <uso>" logo depois da forma ("Sabão em pó
    para lava louças"), a forma e o uso, sem o nome da frente, que a loja escreve de outro jeito ("Detergente em Pó para
    Lava-Louças")."""
    base = " ".join(EMBALAGEM.sub(" ", stores_direct.UNIDADE_NOME.sub(" ", str(item or ""))).split())
    m = FORMA_TIPO.search(base)
    resto = base[m.end():].split() if m else []
    if resto and text.norm(resto[0]) == "para" and len(resto) > 1:
        uso, marcas = [resto[1]], vocabulary.vocab()["marcas"]
        if "-" not in resto[1] and len(resto) > 2 and text.norm(resto[2]) not in marcas and not any(ch.isdigit() for ch in resto[2]):
            uso.append(resto[2])
        return vocabulary.palavras_busca(m.group(0)) + vocabulary.palavras_busca(" ".join(uso))
    return vocabulary.palavras_busca(tipo_nucleo(item))


def termos_relaxados(item):
    """[(termo, marcas)]: as buscas cada vez mais soltas de um item que não achou nada pelo nome inteiro (sem repetir)."""
    base = " ".join(EMBALAGEM.sub(" ", stores_direct.UNIDADE_NOME.sub(" ", str(item or ""))).split()).strip(" ,;-")
    ws, marcas_v = base.split(), vocabulary.vocab()["marcas"]
    mi = [i for i, w in enumerate(ws) if text.norm(w) in marcas_v and not item_name.eh_tipo(text.norm(w))]
    if len(mi) > 1 and mi[0] == 0:  # a primeira palavra é o tipo ("Sabão … Brilhex"), mesmo que alguma loja tenha a marca "Sabão"
        mi = mi[1:]
    marcas = [text.norm(ws[i]) for i in mi]
    out = []

    def poe(termo, ms):
        termo = " ".join(termo.split()).strip(" ,;-")
        if vocabulary.palavras_busca(termo) and text.norm(termo) != text.norm(item) and text.norm(termo) not in [text.norm(x) for x, _ in out]:
            out.append((termo, ms))
    poe(base, marcas)
    tipo = re.split(r"\s+(?:com|sabor|aroma|fragr[aâ]ncia)\s+", " ".join(ws[:mi[0]] if mi else ws), flags=re.I)[0]
    if mi:
        poe(tipo + " " + " ".join(ws[i] for i in mi), marcas)
    poe(tipo, [])
    poe(tipo_nucleo(item), [])  # Por fim só o tipo, sem a marca que o vocabulário não conhece e sem as variantes
    if qualificador(item):  # E a primeira palavra do "<tipo> de <x>", com o casa_solto conferindo o x
        poe(tipo_nucleo(item).split()[0], [])
    return out


def _bate_perto(w, pp):
    """palavra_bate, mas a parecida só com até 2 letras de diferença ("lava" e "lavar", não "lavagem")."""
    if w in item_name.EQUIVALENTES:
        return any(x in item_name.EQUIVALENTES[w] for x in pp)
    return any(x == w or (len(w) >= 4 and len(x) >= 4 and (x.startswith(w) or w.startswith(x)) and abs(len(x) - len(w)) <= 2) for x in pp)


def qualificador(item):
    """(tipo, x) do item "<tipo> de <x>" ("Extrato de tomate" → ("extrato", "tomate")), ou None."""
    ws = text.norm(tipo_nucleo(item)).split()
    return (ws[0], ws[2]) if len(ws) == 3 and ws[1] in match.DE_LIGA else None


def _outro_de(pp, ql):
    """O produto é "<tipo> de <outro tipo>" ("Extrato de Própolis" no «Extrato de tomate», "Pão de Açúcar" no «Pão de queijo»)."""
    t, q = ql
    return any(item_name.palavra_bate(t, [pp[i]]) and pp[i + 1] in match.DE_LIGA and not item_name.palavra_bate(q, [pp[i + 2]]) and item_name.eh_tipo(pp[i + 2])
               for i in range(len(pp) - 2))


def _outro_especifico(it_ws, pp):
    """1.112.2 (a simulação: «Escova dental» no «Escova de cabelo», «Fralda de pano» na «Fralda descartável»): na busca solta,
    o item diz qual é e o produto, sem nenhuma dessas palavras, diz outra logo depois do tipo: depois de "de" ("Fralda de
    pano"), ou outra palavra ("Escova dental", "Água mineral"). É outro produto, nem parecido. Só quando os nomes vistos conhecem
    as duas formas (3 vezes ou mais): a do item e a do produto; a loja que escreve o item de outro jeito («Tábua de corte» na
    «Tábua de carne», «Esponja dupla face» na «Esponja de louça») ainda acha."""
    esp = [w for w in it_ws[1:] if w not in stores_direct.VAZIAS_BUSCA and not any(ch.isdigit() for ch in w)]
    if not it_ws or not esp or any(_bate_perto(w, pp) for w in esp):
        return False
    i = next((k for k, w in enumerate(pp) if item_name.palavra_bate(it_ws[0], [w])), None)
    if i is None:
        return False
    k = i + 1
    while k < len(pp) and pp[k] in stores_direct.VAZIAS_BUSCA:
        k += 1
    if k >= len(pp):
        return False
    y = pp[k]
    if ((len(y) < 3 and y != "po") or any(ch.isdigit() for ch in y) or y in vocabulary.vocab()["marcas"] or y in match.GENERICAS or item_name.palavra_bate(y, it_ws)
            or any(y[:4] == w[:4] for w in esp)):  # a mesma raiz: «Escova dental» é a «Escova de dentes»
        return False
    meu = " ".join(it_ws[:3] if len(it_ws) >= 3 and it_ws[1] in match.DE_LIGA else it_ws[:2])
    return _visto(meu) >= 3 and _visto(" ".join(pp[i:k + 1])) >= 3


def _visto(frase):
    """Em quantos nomes vistos a frase aparece (palavras inteiras; guardado até o vocabulário mudar)."""
    v = vocabulary.vocab()
    st = vocabulary.stats_vocab()
    if v.get("vistos_de") is not st:
        v.update(vistos_idx={}, vistos_de=st)
    c = v["vistos_idx"]
    if frase not in c:
        f = " " + frase + " "
        c[frase] = sum(1 for n in v["nomes"] if f in " " + n + " ")
    return c[frase]


def _outro_subtipo(it_ws, pp):
    """1.110.2 (a simulação): na busca solta do item "<tipo> <variedade>" ("Macarrão espaguete"), o produto "<tipo> <outra
    variedade>" que os nomes vistos conhecem bem ("Macarrão instantâneo", 5 vezes ou mais) é outro produto. Só quando a variedade
    do item também é conhecida assim (não "Leite LV" nem "Queijo mussarela", escritos de outro jeito)."""
    marcas = vocabulary.vocab()["marcas"]
    for i, w in enumerate(pp[:-1]):
        if item_name.palavra_bate(it_ws[0], [w]):
            x = pp[i + 1]
            return (len(x) >= 3 and not any(ch.isdigit() for ch in x) and x not in stores_direct.VAZIAS_BUSCA and x not in match.DE_LIGA and x not in marcas
                    and not item_name.palavra_bate(x, it_ws) and item_name.antes_de(x).get(w, 0) >= 5)
    return False


def _variedade_outra(it_ws, pp):
    """A variedade do produto logo depois do tipo ("instantâneo") quase nunca vem com a do item ("espaguete") nos nomes
    vistos (menos de 1 em 5): "Leite UHT Integral" ainda é o «Leite integral»; "Macarrão Instantâneo Espaguete" não é o
    «Macarrão espaguete»."""
    i = next((k for k, w in enumerate(pp) if item_name.palavra_bate(it_ws[0], [w])), None)
    if i is None or i + 1 >= len(pp):
        return False
    par, v = pp[i] + " " + pp[i + 1], it_ws[1]
    com = [n for n in vocabulary.vocab()["nomes"] if " " + par + " " in " " + n + " "]
    return bool(com) and sum(1 for n in com if item_name.palavra_bate(v, n.split())) < 0.2 * len(com)


def casa_solto(termo, textos, marcas=(), item="", nomes=None):
    """O casamento da busca solta: as marcas, as restrições do item e as palavras do termo (de 3 para cima, menos o tipo).
    No item "<tipo> de <x>", o x pode faltar, mas o produto não pode ser "<tipo> de <outro tipo>"."""
    pi = vocabulary.palavras_busca(termo)
    ql = qualificador(item)
    obrig = [w for w in vocabulary.palavras_busca(item) if w in item_name.RESTRICOES] + [w for w in palavras_tipo(item) if not ql or w != ql[1]]
    it_ws = text.norm(item).split()
    sub = (len(it_ws) >= 2 and it_ws[1] not in match.DE_LIGA and it_ws[1] not in stores_direct.VAZIAS_BUSCA and not any(ch.isdigit() for ch in it_ws[1])
           and item_name.antes_de(it_ws[1]).get(it_ws[0], 0) >= 5)
    out, toks = [], []
    for t in textos:
        pp = text.norm(vocabulary.DOSE.sub(r"\1\2", str(t))).split()
        toks.append(pp)
        if (not pi or not all(_bate_perto(w, pp) for w in list(marcas) + obrig) or (ql and _outro_de(pp, ql)) or (sub and _outro_subtipo(it_ws, pp))
                or _outro_especifico(it_ws, pp)):
            out.append(False)
            continue
        out.append(all(_bate_perto(w, pp) for w in (pi[1:] if len(pi) >= 3 else pi)))
    return match._sem_outros(item or termo, vocabulary.palavras_busca(item or termo) or pi, toks, out, nomes) if pi else out


def relaxa_vtex(chave, item, reg):
    """Os produtos da primeira busca mais solta que acha alguma coisa ([] se nenhuma)."""
    for termo, marcas in termos_relaxados(item):
        res = stores_direct.busca_vtex(chave, termo, reg, 24)
        cand = [c for c, ok in zip(res, casa_solto(termo, [c["busca_em"] for c in res], marcas, item, [c["nome"] for c in res])) if ok]
        if cand:
            settings.log(f"busca direta {chave} '{item}': nada pelo nome; parecido por '{termo}'")
            return cand
    return []


def guarda_parecidos(marcados):
    """{item: {loja: True (achado pela busca solta) | False (pelo nome)}} em /data/parecidos.json ({norm(item): [lojas]})."""
    if not marcados:
        return
    p = data_files.ler_json(PARECIDOS, {}) or {}
    for item, lojas in marcados.items():
        atual = set(p.get(text.norm(item)) or [])
        for loja, solto in lojas.items():
            (atual.add if solto else atual.discard)(loja)
        if atual:
            p[text.norm(item)] = sorted(atual)
        else:
            p.pop(text.norm(item), None)
    data_files.gravar_json(PARECIDOS, p)


def _casa_busca(nome, res, vet=None, rivais=(), segunda=False):
    """Os produtos de uma busca que são o item: as letras (casa_lista) e, com Comparar pelo sentido ligado (vet:
    _sentido_de), o sentido quando tem certeza (_pelo_sentido; 1.120.0). Sem nada ligado, nenhum pedido sai."""
    bate = match.casa_lista(nome, [c["busca_em"] for c in res], nomes=[c["nome"] for c in res], segunda=segunda)
    if vet and res:
        bate = meaning._pelo_sentido(nome, [c["nome"] for c in res], bate, vet, rivais)
    return [c for c, ok in zip(res, bate) if ok]
