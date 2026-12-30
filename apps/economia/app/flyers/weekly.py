"""O folheto da semana de cada loja."""
import urllib.request
from datetime import datetime, timedelta, timezone

from ai import requests_economia as requests, usage
from data import files as data_files
from flyers import aggregators, flyer_sites, store_site
from helpers import dates, money, text_economia as text
from integrations import postal_code, web
from matching import item_name, size
from search import direct as search_direct, results
from services import options, shopping_list
import settings
import state
from stores import names


ARRIVED, STALE_DAYS = "_chegou", 14


def instrucoes_capas(loja, n, cidade, uf, cfg):
    onde = f"{cidade} ({uf})" if cidade else f"o CEP {cfg.get('cep')}"
    return f"""Você recebe a primeira página de {n} encartes de "{loja['nome']}", na ordem. O morador mora em {onde}. Hoje é {dates.hoje_br()}.
Para cada encarte, diga se ele vale para as lojas de onde o morador mora: "sim" quando a página citar essa cidade, o estado ou a região dela, ou disser que vale para todas as lojas; "nao" quando citar só outras cidades, estados ou regiões; "nao_sei" quando a página não disser.
Responda somente com um objeto JSON, sem texto antes ou depois: {{"encartes": [{{"n": 1, "vale": "sim", "onde": "a região escrita no encarte, ou null"}}]}}"""


def escolhe_folhetos(loja, a, cands, cache, cfg):
    """Até 2 folhetos por loja. Com mais, a IA olha só a capa de cada um e diz quais valem para a cidade (fica guardado)."""
    cands = sorted(cands, key=lambda f: f.get("de") or "", reverse=True)
    if len(cands) <= aggregators.MAX_FOLHETOS_LOJA:
        return cands
    vale = cache.setdefault("_vale", {})
    falta = [f for f in cands if f["id"] not in vale and f["id"] not in cache["itens"]]
    if falta and options.ia_ligada(cfg):
        cidade, uf = postal_code.cidade_do_cep(cfg.get("cep"), cache)
        capas = []
        for f in falta[:16]:
            imgs = aggregators.paginas_folheto(a, f)
            if not imgs:
                continue
            try:
                dado, t = web.baixar(imgs[0], 6_000_000)
            except Exception:  # noqa: BLE001
                continue
            capas.append((f, dado, t))
        for i in range(0, len(capas), 8):
            grupo = capas[i:i + 8]
            state.BUSCA["etapa"] = f"capas dos folhetos · {loja['nome']}"
            try:
                r = requests.ia_com_arquivos(usage.tarefa_ia("encarte"), instrucoes_capas(loja, len(grupo), cidade, uf, cfg),
                                    [(d, t) for _, d, t in grupo])
            except settings.ErroBusca as e:
                settings.log(f"capas de {loja['nome']}: {e}")
                break
            resp = {}
            for x in (r.get("encartes") if isinstance(r, dict) else None) or []:
                if isinstance(x, dict) and str(x.get("n", "")).isdigit():
                    resp[int(x["n"])] = x.get("vale")
            for k, (f, _, _) in enumerate(grupo, 1):
                vale[f["id"]] = {"v": resp.get(k) if resp.get(k) in ("sim", "nao", "nao_sei") else "nao_sei", "ate": f.get("ate")}
    ordem = {"sim": 0, "nao_sei": 1}
    ok = [f for f in cands if f["id"] in cache["itens"] or (vale.get(f["id"]) or {}).get("v") in ordem]
    nota = lambda f: 0 if f["id"] in cache["itens"] else ordem[vale[f["id"]]["v"]]  # noqa: E731
    sims = [f for f in ok if nota(f) == 0]
    return (sims or sorted(ok, key=nota))[:aggregators.MAX_FOLHETOS_LOJA]


def bases_loja(nome, cache):
    """Começos de endereço para procurar a loja: "Riomar Vale Atacadista" → riomar, riomar-vale."""
    cidade = text.norm((cache.get("_cep") or {}).get("cidade") or "")
    palavras = [w for w in text.norm(nome).split() if w not in GENERICAS_LOJA and w not in cidade.split()]
    if not palavras:
        palavras = text.norm(nome).split()[:1]
    return list(dict.fromkeys(["-".join(palavras[:1]), "-".join(palavras[:2])]))


def achar_folhetos(loja, cache):
    """Acha a página da loja num dos sites de folhetos e os folhetos válidos hoje: (agregador, url, folhetos)."""
    alvo = text.slug(loja["nome"], 40)
    bases = bases_loja(loja["nome"], cache)
    memo = cache.setdefault("_lojas", {})
    hoje = dates.hoje_br()
    dias = lambda n: (datetime.now(timezone.utc) - timedelta(days=n)).isoformat(timespec="seconds")  # noqa: E731
    diag = loja.setdefault("_diag", {})
    for a in flyer_sites.AGREGADORES:
        chave = a["id"] + ":" + alvo
        m = memo.get(chave) or {}
        if m.get("motivo") and not m.get("url") and m.get("em", "") >= dias(7):
            diag[a["nome"]] = m["motivo"]
        if m.get("url"):
            urls = [m["url"]] if m.get("em", "") >= dias(14) else []
        elif m and m.get("em", "") >= dias(7):
            continue  # não tem esta loja: só procura de novo daqui a uma semana
        else:
            urls = []
        # o nome inteiro primeiro ("droga-raia" antes de "droga"): o motivo mostrado é o da página certa
        urls = urls or list(dict.fromkeys(aggregators.agreg_base(a) + a["loja"].format(v.format(b)) for b in reversed(bases) for v in a["variantes"]))
        achou, motivo = None, None
        for u in urls:
            if not aggregators.agreg_permite(u):
                motivo = aggregators._robots_agreg.get("_ultimo")
                break
            try:
                html_txt, cod, final, cab = web.pagina_resp(u)
                ir = web.redireciona_para(html_txt, final) if len(html_txt) < 3000 and not web.pede_robo(html_txt, cab) else None
                if ir and ir != final and urllib.parse.urlsplit(ir).netloc == urllib.parse.urlsplit(final).netloc and aggregators.agreg_permite(ir):
                    html_txt, cod, final, cab = web.pagina_resp(ir)
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    motivo = f"o site recusou o acesso de programas (erro {e.code})"
                    break
                if e.code != 404:
                    motivo = f"o site respondeu com erro {e.code}"
                continue
            except Exception as e:  # noqa: BLE001
                motivo = settings.com_motivo("o site não respondeu", f"{u}: {getattr(e, 'reason', e)}")
                continue
            if web.pede_robo(html_txt, cab):
                motivo = "o site pediu verificação de robô"
                break
            c_u, c_f = urllib.parse.urlsplit(u).path.rstrip("/"), urllib.parse.urlsplit(final).path.rstrip("/")
            if c_f != c_u and not any(b in c_f for b in bases):
                continue  # mandou para outra página (a do início, por exemplo): a loja não está neste site
            fs = aggregators.folhetos_da_pagina(a, final, html_txt)
            if fs:
                achou = (final, fs)
                break
            if "/" + bases[-1] in u and not motivo:
                if len(html_txt.strip()) < 2048:
                    motivo = f"a página da loja veio vazia ({web.resumo_vazia(html_txt, cod, cab)})"
                    settings.log(f"{a['nome']} {u}: página vazia, {web.resumo_vazia(html_txt, cod, cab)}: {html_txt[:300]!r}")
                else:
                    motivo = f"abri a página da loja ({len(html_txt) // 1024} KB), mas não achei folheto nela"
        memo[chave] = {"url": achou[0] if achou else None, "em": dates.agora(), "motivo": motivo}
        if motivo and not achou:
            diag[a["nome"]] = motivo
            settings.log(f"folheto de {loja['nome']} no {a['nome']}: {motivo}")
        if achou:
            validos = [f for f in achou[1] if (not f["ate"] or f["ate"] >= hoje) and (not f["de"] or f["de"] <= hoje)]
            if validos:
                return a, achou[0], validos
            diag[a["nome"]] = "só tem folheto vencido"
    return None, None, []


def precos_por_oferta(ofertas, nomes, ja):
    """Item da lista que bate com uma oferta do folheto vira preço da loja, sem perguntar à IA."""
    out = []
    for nome in nomes:
        if nome in ja:
            continue
        cands = []
        for o in ofertas:
            if not isinstance(o, dict) or not money.numero(o.get("preco")) or not item_name.combina(nome, str(o.get("produto") or "")):
                continue
            t = o.get("tamanho") if isinstance(o.get("tamanho"), dict) else {}
            tam = money.medida(t.get("quantidade"), t.get("unidade")) or size.tamanho_nome(o.get("produto") or "")
            if str(o.get("unidade") or "").lower() == "kg":
                tam = (1.0, "kg")
            cands.append({"nome": str(o.get("produto"))[:80], "preco": money.numero(o["preco"]), "de": None, "tam": tam, "link": o.get("link") if text.url_ok(o.get("link")) else None})
        if cands:
            ent, _ = search_direct.montar_item(nome, {"_": cands})
            out.append({"produto": nome, "base": ent.get("base"), "precos": [{k: v for k, v in x.items() if k != "rede"} for x in ent["precos"]],
                        "tamanhos": [{k: v for k, v in x.items() if k != "rede"} for x in ent["tamanhos"]]})
    return out


def ler_folheto(loja, f, imgs, cfg):
    """Baixa as páginas do folheto e manda para a IA de fotos, até 8 por chamada. Devolve a resposta juntada."""
    dados = []
    for u in imgs[:aggregators.MAX_PAGINAS]:
        try:
            dados.append(web.baixar(u, 6_000_000))
        except Exception:  # noqa: BLE001
            continue
    if not dados:
        raise settings.ErroBusca("não consegui baixar as páginas do folheto")
    junto = {"validade": f.get("ate"), "ofertas": [], "lista": []}
    nomes = shopping_list.nomes_da_lista(cfg)
    for i in range(0, len(dados), 8):
        parte = dados[i:i + 8]
        state.BUSCA["etapa"] = f"folheto · {loja['nome']}" + (f" ({i // 8 + 1}ª parte)" if len(dados) > 8 else "")
        r = requests.ia_com_arquivos(usage.tarefa_ia("encarte"), store_site.instrucoes_encarte(dict(loja, site=f["url"]), "", len(parte), cfg), parte)
        r = r if isinstance(r, dict) else {}
        junto["validade"] = junto["validade"] or dates.data_ok(r.get("validade"))
        junto["ofertas"] += [o for o in r.get("ofertas") or [] if isinstance(o, dict)]
        for it in r.get("lista") or []:
            if isinstance(it, dict):
                original = shopping_list.casar_item(it, nomes)  # guarda pelo nome: a ordem da lista pode mudar
                if original:
                    junto["lista"].append(dict({k: v for k, v in it.items() if k != "item"}, produto=original))
    settings.log(f"folheto de {loja['nome']}: {len(dados)} página(s), {len(junto['ofertas'])} oferta(s)")
    return junto


def resultado_folheto(loja, f, r, cfg):
    nomes = shopping_list.nomes_da_lista(cfg)
    r = dict(r)
    ja = {shopping_list.casar_item(it, nomes) for it in r.get("lista") or [] if isinstance(it, dict)}
    r["lista"] = list(r.get("lista") or []) + precos_por_oferta(r.get("ofertas") or [], nomes, ja)
    cat, parcial = results.normalizar(loja["categoria"], store_site.bruto_encarte({"nome": loja["nome"], "site": f["url"], "categoria": loja["categoria"]}, r), cfg)
    for l in cat["lojas"]:
        l["fontes"] = ["Encarte"]
        l["folheto"] = f["url"]
        if f.get("ate") or r.get("validade"):
            l["folheto_ate"] = f.get("ate") or r.get("validade")
    return cat, parcial


GENERICAS_LOJA = {"supermercado", "supermercados", "mercado", "mercados", "hipermercado", "atacadista", "atacado", "atacarejo", "loja", "lojas",
             "unidade", "filial", "super", "comercial", "ltda", "de", "do", "da", "dos", "das", "e", "o", "a"}
MAX_FOLHETOS_NOVOS = 3  # lojas com folheto novo lido pela IA em cada busca (as outras ficam para a próxima)


def lojas_folheto(cfg, cats=None, categorias=None, ja=None):
    """As lojas físicas que o morador acompanha (e as que cadastrou) e que não têm preço pelo site: o folheto delas
    é procurado sozinho. Lojas com site de encarte próprio já têm o encarte lido por outro caminho."""
    lojas_cfg = cfg.get("lojas") or {}
    ignorar, manter = set(lojas_cfg.get("ignorar") or []), set(lojas_cfg.get("manter") or [])
    try:
        raio = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        raio = 2.0
    adicionar = [a for a in lojas_cfg.get("adicionar") or [] if isinstance(a, dict) and text.texto(a.get("nome"), 60)]
    pular = {text.norm(n) for v in (ja or {}).values() for n in v}
    pular |= {text.norm(text.texto(a["nome"], 60).split(",")[0]) for a in adicionar if text.url_ok(a.get("site"))}
    out, vistos = [], set()

    def add(nome, cat):
        nome = (text.texto(nome, 60) or "").split(",")[0].strip()
        k = text.norm(nome)
        if k and k not in vistos and k not in pular and cat in ("mercados", "farmacias", "petshops") and (cats is None or cat in cats) \
                and not names.loja_ignorada(nome, cat, ignorar):
            vistos.add(k)
            out.append({"nome": nome, "categoria": cat})
    for l in lojas_cfg.get("folhetos") or []:  # versões antigas guardavam a lista à mão
        if isinstance(l, dict):
            add(l.get("nome"), l.get("categoria") or "mercados")
    for a in adicionar:
        add(a["nome"], a.get("categoria") or "mercados")
    if categorias is None:
        categorias = (data_files.ler_json(settings.OFERTAS, {}) or {}).get("categorias") or []
    for c in categorias:
        if not isinstance(c, dict):
            continue
        nomes = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            if not isinstance(l, dict):
                continue
            rid, d = l.get("rede"), l.get("distancia_km")
            if rid in ignorar or (isinstance(d, (int, float)) and d > raio and rid not in manter):
                continue
            add(nomes.get(rid), c.get("id"))
    return out


def busca_folhetos(cfg, lojas, so_guardados=False, max_novas=MAX_FOLHETOS_NOVOS):
    """O folheto da semana das lojas. Devolve ([(categoria, parcial)], status por loja)."""
    if not lojas or not options.opcao("folhetos", cfg):
        return [], {}
    novas = 0
    resultado, status = [], {}
    with aggregators.folhetos_trava:
        cache = data_files.ler_json(settings.FOLHETOS, {}) or {}
        itens = cache.setdefault("itens", {})
        hoje = dates.hoje_br()
        velho = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat(timespec="seconds")
        for k in [k for k, v in itens.items() if (v.get("ate") or "9999") < hoje or (not v.get("ate") and v.get("lido_em", "") < velho)]:
            itens.pop(k, None)
        vale = cache.setdefault("_vale", {})
        for k in [k for k, v in vale.items() if (v.get("ate") or "9999") < hoje]:
            vale.pop(k, None)
        descobertas = 0
        for loja in lojas:
            guardados = [dict(v, id=k) for k, v in itens.items() if text.norm(v.get("loja", "")) == text.norm(loja["nome"]) and v.get("r")]
            conhecida = any(k.endswith(":" + text.slug(loja["nome"], 40)) for k in cache.get("_lojas") or {})
            if not so_guardados and not conhecida:
                descobertas += 1
                if descobertas > 8:  # loja nova nos sites de encartes: até 8 por busca, as outras na próxima
                    continue
            if not so_guardados and novas >= max_novas and not guardados:
                continue  # folheto novo só para algumas lojas por busca: as outras ficam para a próxima
            if so_guardados or novas >= max_novas:  # só o que já foi lido, sem abrir os sites
                for f in guardados:
                    resultado.append(resultado_folheto(loja, f, f["r"], cfg))
                continue
            st = {"loja": loja["nome"], "fonte": None, "folhetos": 0, "lidos": 0, "guardados": 0, "ofertas": 0, "ate": None, "erro": None, "em": dates.agora()}
            try:
                state.BUSCA["etapa"] = "folheto · " + loja["nome"]
                a, _, cands = achar_folhetos(loja, cache)
                if not cands:
                    st["erro"] = "Não achei folheto desta semana nos sites de encartes."
                else:
                    st["fonte"], st["folhetos"] = a["nome"], len(cands)
                    escolhidos = escolhe_folhetos(loja, a, cands, cache, cfg)
                    if not escolhidos:
                        st["erro"] = "Os folhetos desta semana não valem para a sua cidade."
                    for f in escolhidos:
                        guardado = itens.get(f["id"])
                        if guardado and guardado.get("r"):
                            r = guardado["r"]
                            st["guardados"] += 1
                        elif not options.ia_ligada(cfg):
                            continue
                        else:
                            imgs = aggregators.paginas_folheto(a, f)
                            if not imgs:
                                st["erro"] = (f"Achei o folheto no {a['nome']}, mas só em miniatura, pequena demais para ler." if f.get("pequeno")
                                              else "Achei o folheto, mas não as páginas dele.")
                                continue
                            r = ler_folheto(loja, f, imgs, cfg)
                            novas += st["lidos"] == 0
                            itens[f["id"]] = {"loja": loja["nome"], "url": f["url"], "de": f.get("de"), "ate": f.get("ate") or r.get("validade"),
                                              "paginas": len(imgs), "lido_em": dates.agora(), "r": r}
                            data_files.gravar_json(settings.FOLHETOS, cache)
                            st["lidos"] += 1
                        cat, parcial = resultado_folheto(loja, f, r, cfg)
                        resultado.append((cat, parcial))
                        st["ofertas"] += len(cat["ofertas"])
                        st["ate"] = max(st["ate"] or "", f.get("ate") or (itens.get(f["id"]) or {}).get("ate") or "") or None
            except settings.ErroBusca as e:
                st["erro"] = str(e)
            except Exception as e:  # noqa: BLE001
                st["erro"] = "Não consegui ler o folheto."
                settings.log(f"folheto de {loja['nome']}: {e}")
            if st["erro"] and not st["fonte"] and not st["ofertas"]:
                st["erro"] = None  # não está em nenhum dos sites: é o normal para muita loja
                st["sem_folheto"] = True
            status[text.norm(loja["nome"])] = st
            settings.log(f"folheto de {loja['nome']}: " + ("não está nos sites de encartes" if st.get("sem_folheto") else st["erro"] or f"{st['fonte']}, {st['lidos']} lido(s) agora, {st['guardados']} guardado(s), {st['ofertas']} oferta(s)"))
        if status:
            cache["_status"] = dict(cache.get("_status") or {}, **status)
            if any(st["lidos"] or st["guardados"] for st in status.values()):
                cache[ARRIVED] = dates.agora()
            else:  # antes deste campo, o dia do último lido; sem nenhum, a conta começa agora
                cache.setdefault(ARRIVED, max((v.get("lido_em") or "" for v in itens.values()), default="") or dates.agora())
        data_files.gravar_json(settings.FOLHETOS, cache)
    return resultado, status


def none_since(cfg):
    """O dia (AAAA-MM-DD) do último folheto, quando faz STALE_DAYS dias que se procura e nenhum chega; vazio nos outros casos."""
    cache = data_files.ler_json(settings.FOLHETOS, {}) or {}
    if not cache.get(ARRIVED) or not options.opcao("folhetos", cfg) or not options.ia_ligada(cfg) or not lojas_folheto(cfg):
        return ""
    try:
        looked = max(datetime.fromisoformat(st["em"]) for st in (cache.get("_status") or {}).values() if st.get("em"))
        arrived = datetime.fromisoformat(cache[ARRIVED])
    except (ValueError, TypeError, KeyError):
        return ""
    return arrived.date().isoformat() if looked - arrived >= timedelta(days=STALE_DAYS) else ""


def folhetos_painel(cfg):
    st = (data_files.ler_json(settings.FOLHETOS, {}) or {}).get("_status") or {}
    return [dict(l, status=st.get(text.norm(l["nome"]))) for l in lojas_folheto(cfg)]


def juntar_folheto_status(rel, st):
    if st:
        atuais = {text.norm(x["loja"]): x for x in rel.get("folhetos") or []}
        atuais.update(st)
        rel["folhetos"] = list(atuais.values())
