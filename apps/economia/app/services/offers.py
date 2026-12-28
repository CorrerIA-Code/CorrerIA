"""As ofertas da última busca: por item, por loja e as que valem hoje."""
import threading
from datetime import datetime, timedelta, timezone

from services import farmacia_popular
from ai import meaning
from data import config, export
from helpers import dates, money, text
from matching import match, size, vocabulary
from search import compare
from services import popular_pharmacy, restock, shopping_list
from stores import direct as stores_direct, site_age
from assistant import schema


def vistos_antes(ent, gerado=None):
    """{rede: dia} dos preços do item que não vieram na última busca (a de todos, `gerado`, ou a só dele, a do preço
    mais novo), como o vistoEm da página. A busca que passa da meia-noite é uma só: 1 hora de folga."""
    dia = lambda t: (datetime.fromtimestamp(t, timezone.utc) - timedelta(hours=3)).date().isoformat()  # noqa: E731
    em = {r: dates._quando(v.get("em")) for r, v in (ent.get("vistos") or {}).items() if isinstance(v, dict)}
    ult = max([t for t in [*em.values(), dates._quando(gerado)] if t], default=0)
    return {r: dia(t) for r, t in em.items() if t and ult - t > 3600 and dia(t) < dia(ult)}


def precos_da_lista(cfg, of):
    """{nome normalizado: preços} dos itens da última busca, como a tela mostra: o item que entrou na lista (desde: a hora dos dados de então, novo
    ou de volta do Histórico) só fica com o preço visto depois disso."""
    desde = {text.norm(config.nome_item(i)): dates._quando(i.get("desde")) for i in (cfg or {}).get("lista") or [] if isinstance(i, dict) and i.get("desde")}
    out = {}
    for i in (of or {}).get("lista") or []:
        if not isinstance(i, dict):
            continue
        k, ps, d = text.norm(i.get("produto")), i.get("precos") or {}, desde.get(text.norm(i.get("produto")))
        if d:
            vistos = i.get("vistos") or {}
            ps = {r: v for r, v in ps.items() if (dates._quando((vistos.get(r) or {}).get("em")) or 0) > d}
        out[k] = ps
    return out


def totais_por_loja(cfg, of, so_falta=False):
    """A conta da melhor loja (a do sensor e do Roteiro): para cada loja física acompanhada, quantos itens da
    lista têm preço nela e quanto dá (com a quantidade; o clube só onde a pessoa é sócia), e a economia contra a média.
    Da que tem mais itens e, entre elas, a de menor total. [(rede, {itens, total, economia})]. so_falta: só o que
    falta comprar, como no Roteiro da tela; o sensor da melhor loja segue com a lista toda."""
    info, acompanha = export.redes_acompanhadas(cfg, of)
    socios = set(cfg.get("clubes") or [])
    precos = precos_da_lista(cfg, of)
    itens = [(config.nome_item(it), config.qtd_item(it)) for it in cfg.get("lista") or [] if config.nome_item(it)]
    if so_falta:
        falta = restock.falta_comprar(cfg)
        itens = [x for x in itens if text.norm(x[0]) in falta]
    por_loja = {}
    for prod, q in itens:
        ps = {r: money.valor_loja(cfg, r, v, r in socios, info[r]["nome"]) for r, v in precos.get(text.norm(prod), {}).items() if acompanha(r) and info[r]["cat"] != "online"}
        ps = {r: v for r, v in ps.items() if v}
        media = sum(ps.values()) / len(ps) if ps else 0
        for r, v in ps.items():
            t = por_loja.setdefault(r, {"itens": 0, "total": 0.0, "economia": 0.0})
            t["itens"] += 1
            t["total"] += v * q
            t["economia"] += (media - v) * q
    return sorted(por_loja.items(), key=lambda kv: (-kv[1]["itens"], kv[1]["total"], text.norm(info[kv[0]]["nome"]))), len(itens), info


def ofertas_da_lista(cfg, of):
    """As ofertas vivas (_ofertas_vivas: as lojas acompanhadas, sem as escondidas e, desde a 1.114.0, sem as vencidas) que são um item da lista
    (ofertas_do_item: a regra do Buscar item e, com tamanho no nome do item, o mesmo tamanho), como no economia_preco. ([{item, produto, loja,
    preco, preco_normal, desconto, valido_ate}], {itens com oferta}), o maior desconto primeiro. O binary_sensor.economia_oferta e o
    economia_promocoes. Sem as de um site novo, que no sensor e no quadro do CorrerIA ficariam sem a etiqueta."""
    achadas, com = [], set()
    for prod, o in _pares_da_lista(cfg, [o for o in _ofertas_vivas(cfg, of)[0] if not o.get("site_novo")], shopping_list.nomes_da_lista(cfg)):
        com.add(prod)
        achadas.append({"item": prod, "produto": o["produto"], "loja": o["_loja"], "preco": money.numero(o["preco_oferta"]),
                        "preco_normal": money.numero(o.get("preco_normal")) or None, "desconto": money._pct(o) or None,
                        "valido_ate": o["valido_ate"] if dates.data_ok(o.get("valido_ate")) else None})
    achadas.sort(key=lambda x: (-(x["desconto"] or 0), x["preco"]))
    return achadas, com


def _pares_da_lista(cfg, ofertas, nomes):
    """[(item da lista, oferta)]: cada oferta que é um item da lista, pela regra do Buscar item (ofertas_do_item)."""
    return [(prod, o) for prod in nomes for o in ofertas_do_item(prod, ofertas, meaning._sentido_de(cfg), nomes)[0]]


def id_oferta(o):
    """O id de uma oferta, o mesmo da página (idOf)."""
    return str(o.get("id") or f'{o.get("rede")}|{o.get("produto")}')


_NA_LISTA = {"de": None, "itens": {}}  # {item: os ids das ofertas}: 60 itens e 900 ofertas levam uns 2 s; um item novo, só o dele
_na_lista_trava = threading.Lock()


def ofertas_na_lista(cfg, of, nomes):
    """{o id da oferta: [os itens da lista que ela é]}, das ofertas vivas, para a página. A regra é a do
    ofertas_da_lista (o binary_sensor.economia_oferta e o economia_promocoes): antes, o «Está na sua lista» da tela só via o nome
    que começava pelas mesmas três palavras. nomes: os itens da página, que podem não ter chegado aqui."""
    nomes = list(dict.fromkeys(x for x in (" ".join(str(n).split())[:120] for n in nomes) if x))
    vivas = _ofertas_vivas(cfg, of)[0]
    modo = meaning.sentido_modo(cfg)  # pelo sentido, os itens disputam a mesma oferta: a conta é da lista toda
    de = ([(id_oferta(o), o["produto"], o.get("tamanho"), o.get("unidade")) for o in vivas], modo, nomes if modo else None)
    r = {}
    with _na_lista_trava:  # duas páginas ao mesmo tempo: a segunda espera a conta da primeira
        if _NA_LISTA["de"] != de or len(_NA_LISTA["itens"]) > 1000:
            _NA_LISTA.update(de=de, itens={})
        itens = _NA_LISTA["itens"]
        for prod in nomes:
            if prod not in itens:
                itens[prod] = [id_oferta(o) for o in ofertas_do_item(prod, vivas, meaning._sentido_de(cfg), nomes)[0]]
            for i in itens[prod]:
                r.setdefault(i, []).append(prod)
    return r


def _ofertas_vivas(cfg, of):
    """As ofertas e os cupons das lojas acompanhadas, sem as escondidas, com o nome da loja e o tipo. Sem as ofertas vencidas (o valido_ate antes de
    hoje), como os cupons."""
    info, acompanha = export.redes_acompanhadas(cfg, of)
    hoje = dates.hoje_br()
    ofertas, cupons = [], []
    for c in of.get("categorias") or []:
        if not isinstance(c, dict):
            continue
        for o in c.get("ofertas") or []:
            if isinstance(o, dict) and o.get("produto") and money.numero(o.get("preco_oferta")) and acompanha(o.get("rede")) \
                    and not compare.oferta_escondida(cfg, o) and (not dates.data_ok(o.get("valido_ate")) or o["valido_ate"] >= hoje):
                ofertas.append(dict(o, _loja=info[o["rede"]]["nome"], _cat=c.get("id")))
        for k in c.get("cupons") or []:
            if isinstance(k, dict) and acompanha(k.get("rede")) and k.get("status") == "confirmado" and k.get("beneficio") \
                    and (not dates.data_ok(k.get("valido_ate")) or k["valido_ate"] >= hoje):
                cupons.append(dict(k, _loja=info[k["rede"]]["nome"]))
    for k in cfg.get("cupons_meus") or []:
        if isinstance(k, dict) and k.get("beneficio") and (not dates.data_ok(k.get("valido_ate")) or k["valido_ate"] >= hoje):
            cupons.append(dict(k, _loja=(info.get(k.get("rede")) or {}).get("nome") or k.get("rede") or "", _meu=True))
    ofertas.sort(key=lambda o: (-money._pct(o), money.numero(o["preco_oferta"])))
    return ofertas, cupons


def _linha_oferta(o):
    de, preco = money.numero(o.get("preco_normal")), money.numero(o["preco_oferta"])
    por = money.medida(1, o.get("unidade")) if o.get("unidade") else None  # o preço por quilo ou por litro
    t = f'- {o["produto"]}, no {o["_loja"]}: {money.br_preco(preco)}' + (f" por {UN_TXT.get(por[1], por[1])}" if por else "") \
        + (f" (era {money.br_preco(de)}, {money._pct(o)}% menos)" if money._pct(o) else "")
    tam = None if por else compare.tamanho_da_oferta(o)  # O tamanho e o preço por quilo, litro ou unidade, para comparar
    if tam:
        t += f", {tam_txt(tam)}" + (f" ({por_medida_txt(preco, tam)})" if por_medida_txt(preco, tam) else "")
    if o.get("tipo") == "clube":
        t += ", com o clube da loja"
    if isinstance(o.get("frete"), (int, float)):
        t += f', frete {money.br_preco(o["frete"])}' if o["frete"] else ", frete grátis"
    if dates.data_ok(o.get("valido_ate")):
        t += f', até {dates.br_data(o["valido_ate"])}'
    g = popular_pharmacy.de_graca_txt(farmacia_popular.confere(o["produto"][:200]) if o["_cat"] != "petshops" else None)
    return t + site_age.site_novo_txt(o) + (f", {g}" if g else "") + f' [{schema.CATS_CORRERIA.get(o["_cat"], o["_cat"])}]'


# ----------
# A oferta é o item? Antes, as letras do item dentro do nome da oferta («ovo» no «Ovomaltine», «leite» no «Leite condensado»,
# «arroz» na «Farinha de arroz»), sem o número («Arroz 5 kg» no de 1 kg). Agora, a regra do Buscar item (casa_lista: o tipo
# na frente, a palavra inteira, os COMPOSTOS e o «<x> de <item>»), o plural das palavras curtas («ovo» e «Ovos») e o tamanho.
UN_TXT = {"L": "litro", "kg": "kg", "un": "unidade", "m": "metro"}


def tam_txt(t):
    """("kg") → «500 g»; ("kg") → «1,6 kg»; ("L") → «200 ml»; ("un") → «12 un»."""
    q, u = t
    if u in ("kg", "L") and q < 1:
        return f"{round(q * 1000, 1):g} {'g' if u == 'kg' else 'ml'}".replace(".", ",")
    return f"{round(q, 3):g} {u}".replace(".", ",")


def por_medida_txt(preco, t):
    """«R$ 4,98 por kg» (litro, unidade, metro); None sem tamanho, ou com 1 da medida (o preço já é esse)."""
    if not t or not preco or t[0] <= 0 or abs(t[0] - 1) < 1e-9:
        return None
    return f"{money.br_preco(preco / t[0])} por {UN_TXT.get(t[1], t[1])}"


def _no_numero_do_item(item, texto):
    """O nome da oferta com as palavras do item no número do item («Ovos brancos», no item «ovo», → «ovo brancos»; «Pães de
    queijo», no «pão», → «pao de queijo»): a palavra inteira não junta o plural das curtas (de 4 letras para cima, o começo
    da palavra já junta «biscoito» e «biscoitos»)."""
    raiz = {shopping_list._singular(w): w for w in text.norm(item).split() if w not in stores_direct.VAZIAS_BUSCA and not any(ch.isdigit() for ch in w)}
    out = []
    for w in str(texto or "").split():  # a palavra com hífen fica inteira («Couve-flor» não é «couve flor»)
        n = text.norm(w)
        out.append(raiz[shopping_list._singular(n)] if " " not in n and shopping_list._singular(n) in raiz and raiz[shopping_list._singular(n)] != n else w)
    return " ".join(out)


def _tamanho_de_cada(ti, o):
    """O tamanho do item é o de cada unidade da oferta («Copo descartável 200 ml» na «Copo 200ml 100 Unidades», «Saco de lixo
    50 L» no «Saco 50 Litros 30 Unidades»): a oferta conta as unidades e o tamanho do item está no nome dela."""
    to = compare.tamanho_da_oferta(o)
    if not ti or ti[1] == "un" or not to or to[1] != "un":
        return False
    for m in stores_direct.UNIDADE_NOME.finditer(str(o.get("produto") or "")):
        x = money.medida(m.group(1).replace(",", "."), size._un_nome(m.group(2)))
        if x and x[1] == ti[1] and money.mesmo_tamanho(x[0], ti[0]):
            return True
    return False


def ofertas_do_item(item, ofertas, vetores_de=None, outros=()):
    """(mesmas, outras): as ofertas que são o item, pela regra do Buscar item (casa_lista, com o plural das palavras curtas
    pelo _no_numero_do_item). Com tamanho no nome do item («Arroz 5 kg»), a oferta de outro tamanho ou de outra medida vai
    para outras (para comparar pelo preço por quilo, litro ou unidade); a sem tamanho e a vendida por quilo contam.
    Com Comparar pelo sentido (vetores_de: _sentido_de), o sentido decide quando tem certeza (_pelo_sentido);
    outros: os outros itens da lista, que disputam a mesma oferta."""
    if not ofertas or not vocabulary.palavras_busca(item):
        return [], []
    termos = [_no_numero_do_item(item, compare.termo_da_oferta(o.get("produto"))) for o in ofertas]
    bate = match.casa_lista(item, termos, traduzir=False)
    if vetores_de:
        bate = meaning._pelo_sentido(item, termos, bate, vetores_de, outros)
    ti = size.tamanho_nome(item)
    mesmas, outras = [], []
    for o, b in zip(ofertas, bate):
        if b is not True:
            continue
        to = None if o.get("unidade") else compare.tamanho_da_oferta(o)
        outro = ti and to and (to[1] != ti[1] or not money.mesmo_tamanho(to[0], ti[0])) and not _tamanho_de_cada(ti, o)
        (outras if outro else mesmas).append(o)
    return mesmas, outras


def _bases_da_lista(of):
    """{item: (quantidade, unidade)}: o tamanho de sempre de cada item da lista nas lojas, da última busca."""
    out = {}
    for i in (of or {}).get("lista") or []:
        b = i.get("base") if isinstance(i, dict) and isinstance(i.get("base"), dict) else {}
        m = money.medida(b.get("quantidade"), b.get("unidade"))
        if m:
            out[text.norm(i.get("produto"))] = m
    return out


A_PARTE_TXT = {"tamanho": "sem tamanho no nome, à parte", "kit": "parece caixa ou kit, à parte", "baixo": "baixo demais, à parte",
               "confira": "muito diferente do outro preço, à parte", "novo": "site novo, fora do mais barato"}


def _linha_precos(dados, of):
    """«Arroz 5 kg (na lista, 5 kg), da busca de 12/12/2026: Solaris R$ 24,90 (R$ 4,98 por kg); Lume R$ 26,00 (R$ 5,20 por kg,
    de 10/12)»: cada loja com o preço por medida, o dia em que foi vista quando não é o da busca e o porquê do à parte."""
    tam = _bases_da_lista(of).get(text.norm(dados["produto"]))
    ent = next((i for i in (of or {}).get("lista") or [] if isinstance(i, dict) and text.norm(i.get("produto")) == text.norm(dados["produto"])), {})
    info = export.redes_acompanhadas({}, of)[0] if ent.get("vistos") else {}
    dia = {text.norm(info[r]["nome"]): str(v.get("em") or "")[:10] for r, v in (ent.get("vistos") or {}).items() if r in info and isinstance(v, dict)}
    geral = str((of or {}).get("gerado_em") or "")[:10]
    partes = []
    for p in dados["precos"][:8]:
        d = dia.get(text.norm(p["loja"])) or ""
        extra = [A_PARTE_TXT.get(p["a_parte"], "à parte") if p.get("a_parte") else por_medida_txt(p["preco"], tam),
                 f"de {dates.br_data(d)[:5]}" if dates.data_ok(d) and d != geral else None]
        extra = [x for x in extra if x]
        partes.append(f'{p["loja"]} {money.br_preco(p["preco"])}' + (f" ({', '.join(extra)})" if extra else ""))
    quando = dates._quando_busca(of) or "da última busca"
    return f'{dados["produto"]} (na lista' + (f", {tam_txt(tam)}" if tam else "") + f"), {quando}: " + "; ".join(partes) + "."


def _para_voce(cfg, ofertas, na_lista):
    """A ordem Para você da tela (a nota da página): as da lista, as de um interesse da casa e, entre elas, o maior desconto; a de
    um clube de que a casa não é vai para trás."""
    quer = set((cfg.get("perfil") if isinstance(cfg.get("perfil"), dict) else {}).get("interesses") or [])
    clubes = set(cfg.get("clubes") or [])

    def nota(o):
        return ((1000 if id_oferta(o) in na_lista else 0) + (500 if quer & {t for t in o.get("tags") or [] if isinstance(t, str)} else 0)
                + money._pct(o) - (300 if o.get("tipo") == "clube" and o.get("rede") not in clubes else 0))
    return sorted(ofertas, key=nota, reverse=True)
