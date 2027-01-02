"""O teste de preço de cada loja."""
import os
import time
import urllib.request
from datetime import datetime

from data import files as data_files
from flyers import aggregators, flyer_sites, instagram, weekly
from helpers import dates, money, text_economia as text
from integrations import aliexpress, page_browser, postal_code, serpapi, shopee
from matching import item_name, vocabulary
from search import merge, silent_stores
from services import options
import settings
from stores import benefits, catalog, direct as stores_direct, names, offers_page, sites, store_list
import contextlib

# ---------- teste de preço de cada loja (no Encontrar lojas): o que funciona sem IA e o que não ----------
PROBE_FILE = os.path.join(settings.DATA, "fontes_preco.json")
PROBE = {"rodando": False, "atual": 0, "total": 0, "loja": None, "terminou_em": None, "resumo": None}
TEST_TERM = {"farmacias": "dipirona", "mercados": "leite", "petshops": "ração"}


def direct_key(origin):
    for k, v in stores_direct.all_direct().items():
        if stores_direct.source_of(v.get("site") or "") == origin:
            return k
    return None


def tracked_stores(cfg, categories):
    stores_cfg = cfg.get("lojas") or {}
    ignore, keep = set(stores_cfg.get("ignorar") or []), set(stores_cfg.get("manter") or [])
    try:
        radius = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        radius = 2.0
    out = []
    for c in categories:
        if not isinstance(c, dict) or c.get("id") not in TEST_TERM:
            continue
        name_list = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            rid, d = l.get("rede"), l.get("distancia_km")
            if not name_list.get(rid) or rid in ignore or (isinstance(d, (int, float)) and d > radius and rid not in keep):
                continue
            out.append((c["id"], rid, name_list[rid], l))
    return out


def ai_step(cfg, blocked, src="desta loja"):
    """O último passo do teste, quando o preço só pode vir da busca na web da IA. Se o site barra programas (proteção ou
    robots.txt), diz que a IA pesquisa em seu nome, como o Google e o Claude fazem, sem forçar a entrada no site."""
    if options.is_ai_enabled(cfg):
        return f"✓ O preço {src} vem da busca na web da IA, que pesquisa em seu nome." if blocked else "Preço só pela busca na web com IA."
    return f"✗ Não há de onde tirar o preço {src}."


def who_reads(cfg, the_what):
    """Fim do passo de um folheto ou post achado: quem lê, e só se a busca vai mesmo ler (IA e Folhetos ligados;
    o Instagram também segue a opção Folhetos). Com a IA desligada, nada fala dela."""
    if not options.is_ai_enabled(cfg):
        return "."
    return "; a IA lê na próxima busca." if options.option("folhetos", cfg) else "; Folhetos desligados em Mais › Configurações › Opções."


def testa_preco_loja(cat_id, name, l, memo, city, cache_f, cfg, flyer_searches, force=False):
    """Tenta um preço de exemplo sem IA e diz, passo a passo, o que funcionou e o que não."""
    search_term = TEST_TERM.get(cat_id, "leite")
    st = {"como": None, "exemplo": None, "site": None, "passos": [], "em": dates.now(), "nome": name}
    if l.get("_site_ia"):
        st["site_url"] = l["_site_ia"]
    manual = next((a["site"] for a in ((cfg.get("lojas") or {}).get("adicionar") or [])
                   if isinstance(a, dict) and text.url_ok(a.get("site")) and text.clipped_text(a.get("nome"), 60)
                   and names.same_store(text.clipped_text(a["nome"], 60).split(",")[0], name)), None)
    social_manual = manual if manual and names.social_network(manual) else None
    if social_manual:
        manual = None
    site = manual or names.site_store(l.get("site")) or stores_direct.network_site(name, city) or l.get("_site_ia")
    blocked = False
    if site:
        o = stores_direct.source_of(site)
        st["site"] = o.split("://", 1)[-1].replace("www.", "")
        m = {} if force else memo.get(o) or {}
        if not m or m.get("sem_resposta"):  # no Encontrar lojas, site que falhou é testado de novo na hora
            m = stores_direct.test_again(memo, o, cfg.get("cep"), name, cat_id)
        blocked = bool(m.get("bloqueio")) or (not m.get("sem_resposta") and not (m.get("vtex") and m.get("permite")) and not m.get("paginas"))
        if m.get("sem_resposta"):  # tenta de novo amanhã; a proteção contra programas não costuma mudar, então nem promete
            st["passos"].append(f"✗ O site {st['site']} {m.get('erro') or 'não respondeu'}" + ("." if m.get("bloqueio") else ". Tento de novo amanhã."))
        elif m.get("vtex") and m.get("permite"):
            k = direct_key(o)
            if not k:
                stores_direct.VTEX_FOUND[text.slug(name, 30)] = {"nome": name, "site": o, "categoria": cat_id}
                k = text.slug(name, 30)
            try:
                reg, measure_unit = stores_direct.direct_region(k, cfg.get("cep"))
            except Exception as e:  # noqa: BLE001
                reg, measure_unit = None, None
                st["passos"].append(settings.with_reason(f"✗ O site {st['site']} não disse qual loja atende o seu CEP.", e))
            if reg:
                st["passos"].append(f"✓ Site com busca direta, loja {measure_unit or 'do seu CEP'}.")
                try:
                    cands = [c for c in stores_direct.search_vtex(k, search_term, reg) if item_name.combines(search_term, c["busca_em"])]
                except Exception:  # noqa: BLE001
                    cands = []
                if cands:
                    c = min(cands, key=lambda x: x["preco"])
                    st.update(como="site", exemplo=f"{c['nome'][:45]} por {money.br_price(c['preco'])}")
                    st["passos"].append(f"✓ Achei \"{search_term}\" no site: {st['exemplo']}.")
                else:
                    st["passos"].append(f"✗ A busca do site não trouxe \"{search_term}\" com estoque.")
            elif reg is None and not st["passos"]:
                st["passos"].append(f"✗ O site {st['site']} não entrega no seu CEP.")
        elif not m.get("paginas"):
            st["passos"].append(f"✗ O site {st['site']} pede para programas não consultarem os preços.")
        else:
            try:
                ofs_b = offers_page.site_search(o, m, search_term, force)
            except Exception:  # noqa: BLE001
                ofs_b = []
            if ofs_b:
                ex = min(ofs_b, key=lambda x: x["preco"])
                st.update(como="busca_site", exemplo=f"{ex['produto'][:45]} por {money.br_price(ex['preco'])}")
                st["passos"].append(f"✓ A busca do site traz os preços (sem IA): \"{search_term}\", {st['exemplo']}.")
            else:
                st["passos"].append("✗ Não achei uma busca do site que mostre os preços para programas.")
        if not st["como"] and m and not m.get("sem_resposta") and not (m.get("vtex") and m.get("permite")) and m.get("paginas"):
            try:
                cat = catalog.download_catalog(o, m)
            except Exception:  # noqa: BLE001
                cat = {"urls": []}
            if not cat.get("urls"):
                st["passos"].append(f"✗ O site {st['site']} não publica a lista de produtos.")
            else:
                st["passos"].append(f"✓ Lista de produtos do site: {len(cat['urls'])} páginas.")
                did_find = None
                for u in catalog.search_catalog(cat["urls"], search_term, 3):
                    r = catalog.product_price(o, cat, u)
                    if r and r.get("preco") and r.get("disponivel"):
                        did_find = r
                        break
                with contextlib.suppress(OSError):
                    data_files.write_json(catalog.catalog_file(o), cat)
                if not did_find:  # a loja pode não vender o item de exemplo (cama, roupa de pet): tenta outros produtos
                    tried = set(catalog.search_catalog(cat["urls"], search_term, 3))
                    rest = [x for x in cat["urls"] if x not in tried]
                    # o sitemap pode começar pelas categorias: vão primeiro os endereços com cara de produto
                    for u in sorted(rest[:5000], key=catalog.looks_like_product, reverse=True)[:4]:
                        r = catalog.product_price(o, cat, u)
                        if r and r.get("preco") and r.get("disponivel"):
                            did_find = r
                            st["passos"].append(f"Não achei \"{search_term}\" no site; testei outro produto.")
                            break
                    with contextlib.suppress(OSError):
                        data_files.write_json(catalog.catalog_file(o), cat)
                if did_find:
                    st.update(como="paginas", exemplo=f"{(did_find.get('nome') or search_term)[:40]} por {money.br_price(did_find['preco'])}")
                    st["passos"].append(f"✓ Preço lido na página do produto: {st['exemplo']}.")
                else:
                    st["passos"].append("✗ Não consegui ler o preço nas páginas de produto do site.")
            if not st["como"]:  # sem lista de produtos: os preços que a própria página do site mostra
                page_no = manual or site
                try:
                    ofs, read_items = offers_page.site_offers(page_no if urllib.parse.urlsplit(page_no).path not in ("", "/") else o + "/", m, force)
                except Exception as e:  # noqa: BLE001
                    ofs, read_items = [], []
                    st["passos"].append(settings.with_reason("✗ Não consegui abrir a página do site.", f"{o}: {e}"))
                if ofs is None:
                    st["passos"].append("✗ O site pede para programas não lerem essa página.")
                elif ofs:
                    target = next((x for x in ofs if item_name.combines(search_term, x["produto"])), None)
                    ex = target or ofs[0]
                    st.update(como="ofertas_site", url=read_items[0], exemplo=f"{ex['produto'][:45]} por {money.br_price(ex['preco'])}")
                    st["passos"].append(f"✓ A página do site mostra {len(ofs)} produto(s) com preço, lidos sem IA" + (f" ({len(read_items)} páginas)" if len(read_items) > 1 else "") + ".")
                    st["passos"].append(f"✓ Achei \"{search_term}\": {st['exemplo']}." if target else
                                        f"Não tem \"{search_term}\" nas ofertas de hoje. A cada busca, os itens da sua lista são procurados nelas.")
                elif read_items:
                    st["passos"].append(f"✗ Não achei preços no texto da página {read_items[0].split('://', 1)[-1][:50]} (o site monta os preços no navegador).{page_browser.advice()}")
    elif names.social_network(social_manual or l.get("social") or l.get("site")):
        u = social_manual or l.get("social") or l.get("site")
        if not instagram.insta_handle(u):
            st["passos"].append(f"✗ O site desta loja no mapa é {names.social_network(u)} ({u.split('://', 1)[-1][:40]}), sem preços para ler.")
    else:
        st["passos"].append("✗ O mapa não traz o site desta loja." + ("" if options.is_ai_enabled(cfg) or sites.brave_key() else
                                                                        " Com a chave do Brave em Mais fontes de preço, ou com a IA ligada, o EconomIA procura o site."))
    h = instagram.insta_handle(social_manual) or instagram.insta_handle(l.get("social"))
    if h and not st["como"]:
        st["instagram"] = h
        if instagram.insta_ready():
            cache_i = data_files.read_json(instagram.INSTAGRAM, {}) or {}
            posts, error = instagram.insta_posts(h, cache_i, force)
            data_files.write_json(instagram.INSTAGRAM, cache_i)
            read_data = [v for v in (cache_i.get("lidos") or {}).values()
                    if v.get("handle") == h and v.get("r") and (v.get("ate") or "9999") >= dates.today_br()]
            if read_data:
                st["como"] = "instagram"
                st["passos"].append(f"✓ Encarte do Instagram (@{h}) já lido, guardado até {datetime.fromisoformat(max(v['ate'] for v in read_data)).strftime('%d/%m')}.")
            elif error:
                st["passos"].append(f"✗ Instagram @{h}: {error}.")
            else:
                enc = instagram.flyer_posts(posts)
                if enc:
                    st["como"] = "instagram_novo"
                    st["passos"].append(f"✓ Instagram @{h}: post de oferta de {datetime.fromisoformat(enc[0]['de']).strftime('%d/%m')}" + who_reads(cfg, "o post"))
                else:
                    st["passos"].append(f"✗ Instagram @{h}: nenhum post de oferta nos últimos {instagram.INSTA_DAYS} dias.")
        else:
            st["passos"].append(f"Tem Instagram (@{h}): ligue o Instagram em Mais › Configurações › Integrações › Mais fontes de preço para ler os encartes.")
    if not st["como"]:
        stored = [v for v in (cache_f.get("itens") or {}).values() if text.norm(v.get("loja", "")) == text.norm(name) and v.get("r")]
        if stored:
            st["como"] = "folheto"
            st["passos"].append("✓ Folheto da semana já lido, guardado até vencer.")
        elif flyer_searches[0] < 8:
            flyer_searches[0] += 1
            if force:  # procura a loja de novo nos sites de encartes, sem a memória de "não tem"
                aggregators.forget_silence()
                for k in [k for k in (cache_f.get("_lojas") or {}) if k.endswith(":" + text.slug(name, 40))]:
                    cache_f["_lojas"].pop(k, None)
            target_f = {"nome": name, "categoria": cat_id}
            try:
                a, _, cands = weekly.find_flyers(target_f, cache_f)
            except Exception:  # noqa: BLE001
                a, cands = None, []
            diag_f = target_f.get("_diag") or {}
            if cands:
                st["como"] = "folheto_novo"
                st["passos"].append(f"✓ Tem folheto da semana no {a['nome']}" + who_reads(cfg, "o folheto"))
            else:
                without = [x["nome"] for x in flyer_sites.AGGREGATORS if x["nome"] not in diag_f]
                txt = ("✗ Sem folheto no " + ", ".join(without[:-1]) + (" e " if len(without) > 1 else "") + without[-1]) if without else "✗ Sem folheto"
                txt += "".join(f"; {k}: {v}" for k, v in diag_f.items())
                st["passos"].append(txt + ".")
    if not st["como"]:
        st["como"] = "ia" if options.is_ai_enabled(cfg) else "nenhum"
        st["passos"].append(ai_step(cfg, blocked))
    return st


MAX_CLUBS_PROBE = 12  # redes por Encontrar lojas (uma pergunta à IA, com a busca na web, cada)
CLUB_DAYS = 60  # os benefícios guardados valem por esse tempo


def store_clubs(cfg, targets, maximum=MAX_CLUBS_PROBE):
    """No Encontrar lojas, os benefícios do clube de cada rede acompanhada (farmácias, mercados e pet shops),
    com a IA ligada: uma pergunta por rede ainda não procurada ou procurada há mais de CLUB_DAYS dias. Devolve quantas."""
    if not options.is_ai_enabled(cfg):
        return 0
    all_items = data_files.read_json(benefits.CLUBS_FILE, {}) or {}
    limit = time.time() - CLUB_DAYS * 86400
    done, seen_items = 0, set()
    for cat_id, _, name, _ in targets:
        k = names.store_key(name)
        if cat_id not in ("mercados", "farmacias", "petshops") or not k or k in seen_items:
            continue
        seen_items.add(k)
        r = all_items.get(k)
        if isinstance(r, dict) and (dates._when(r.get("em")) or 0) >= limit:
            continue
        if done >= maximum:
            break
        PROBE.update({"etapa": "clubes", "loja": name})
        try:
            benefits.club_benefits({"nome": name})
            done += 1
        except settings.QuotaError:
            break
        except settings.SearchError as e:
            settings.log(f"benefícios do clube de {name}: {e}")
    return done


def probe_stores(cfg):
    PROBE.update({"rodando": True, "atual": 0, "total": 0, "loja": None, "resumo": None, "etapa": None})
    try:
        stores_direct.refreshes_direct(cfg, max_novas=30)
        of = data_files.read_json(settings.OFFERS, {}) or {}
        targets = tracked_stores(cfg, of.get("categorias") or [])
        PROBE["total"] = len(targets)
        memo = data_files.read_json(stores_direct.SITE_STORES, {}) or {}
        cache_f = data_files.read_json(settings.FLYERS, {}) or {}
        aggregators.forget_silence()
        city, _ = postal_code.cep_city(cfg.get("cep"), cache_f)
        left = 0
        still_missing = [{"nome": name, "endereco": l.get("endereco")} for _, _, name, l in targets if sites.without_site(l, name, city or "", cfg)]
        if still_missing:
            PROBE["loja"] = "procurando o site das lojas"
            left = sites.left_to_ask(still_missing, cfg)
            findings = sites.sites_by_ai(cfg, still_missing)
            targets = [(c, r, n, dict(l, _site_ia=findings[text.norm(n)]) if text.norm(n) in findings and sites.without_site(l, n, city or "", cfg) else l)
                     for c, r, n, l in targets]
        sources = data_files.read_json(PROBE_FILE, {}) or {}
        flyer_searches = [0]
        account, testes = {}, {}
        for i, (cat_id, _rid, name, l) in enumerate(targets, 1):
            PROBE.update({"atual": i, "loja": name})
            try:
                st = testa_preco_loja(cat_id, name, l, memo, city or "", cache_f, cfg, flyer_searches)
            except Exception as e:  # noqa: BLE001
                st = {"como": "nenhum", "exemplo": None, "passos": [settings.with_reason("✗ Não consegui testar esta loja.", f"{name}: {e}")], "em": dates.now()}
            sources.setdefault(cat_id, {})[text.norm(name)] = testes[name] = st
            account[st["como"]] = account.get(st["como"], 0) + 1
            settings.log(f"teste de preço {name}: {st['como']}" + (f" ({st['exemplo']})" if st.get("exemplo") else ""))
        data_files.write_json(stores_direct.SITE_STORES, memo)
        weekly.keep_searched(cache_f)
        data_files.write_json(PROBE_FILE, sources)
        silent_stores.responds_again(testes)
        with merge._blend_lock:
            of = data_files.read_json(settings.OFFERS, {}) or {}
            sites.mark_sources(of.get("categorias") or [])
            data_files.write_json(settings.OFFERS, of)
        n_clubs = store_clubs(cfg, targets)
        without_ai = sum(account.get(k, 0) for k in ("site", "paginas", "ofertas_site", "busca_site"))
        parts = [f"{without_ai} com preço direto do site"] if without_ai else []
        enc = sum(account.get(k, 0) for k in ("folheto", "folheto_novo", "instagram", "instagram_novo"))
        if enc:
            parts.append(f"{enc} com folheto ou encarte no Instagram")
        if account.get("ia"):
            parts.append(f"{account['ia']} só pela busca com IA")
        if account.get("nenhum"):
            parts.append(f"{account['nenhum']} sem fonte de preço sem IA")
        PROBE["resumo"] = (("Testei " + str(len(targets)) + (" loja: " if len(targets) == 1 else " lojas: ") + ", ".join(parts) + ".") if targets else "Nenhuma loja para testar.") \
            + (f" Benefícios do clube de {n_clubs} rede{'s' if n_clubs != 1 else ''}." if n_clubs else "") \
            + (f" Falta procurar o site de {left} loja{'s' if left != 1 else ''}: toque de novo em Encontrar lojas." if left else "")
    except Exception as e:  # noqa: BLE001
        PROBE["resumo"] = settings.with_reason("O teste parou. Tente de novo.", e)
    finally:
        PROBE.update({"rodando": False, "loja": None, "terminou_em": dates.now()})
        with contextlib.suppress(OSError):
            vocabulary.write_vocab()


ONLINE_TERM = "café"


def testa_marketplace(cfg, mid, name, memo):
    """Teste de preço de um marketplace (botão Testar agora em Online): API de afiliados, busca do site, senão só IA.
    A lista de produtos (sitemap) fica de fora: num marketplace ela tem milhões de páginas."""
    search_term = ONLINE_TERM
    st = {"como": None, "exemplo": None, "site": None, "passos": [], "em": dates.now(), "nome": name}
    if mid == "shopee":
        if shopee.shopee_ready():
            try:
                nodes = shopee.shopee_products(search_term + " 500 g", 5)
            except shopee.ShopeeError as e:
                nodes = None
                st["passos"].append(f"✗ API de afiliados da Shopee: {e}")
            x = next((n for n in nodes or [] if money.number(n.get("priceMin"))), None)
            if x:
                st.update(como="api", exemplo=f"{text.clipped_text(x.get('productName'), 45)} por {money.br_price(money.number(x['priceMin']))}")
                st["passos"].append(f"✓ API de afiliados da Shopee: \"{search_term}\", {st['exemplo']}.")
                return st
            if nodes is not None:
                st["passos"].append("✗ A API de afiliados da Shopee não trouxe produtos no teste.")
        else:
            st["passos"].append("A Shopee tem API de afiliados, que dá preço sem IA: ligue em Mais › Configurações › Integrações › Mais fontes de preço.")
    if mid == "aliexpress":
        if aliexpress.aliexpress_ready():
            ta = "garrafa térmica"  # café quase não tem lá
            try:
                ps = aliexpress.aliexpress_products(ta, 5)
            except aliexpress.AliExpressError as e:
                ps = None
                st["passos"].append(f"✗ API de afiliados do AliExpress: {e}")
            x = next((p for p in ps or [] if aliexpress.aliexpress_price(p)), None)
            if x:
                st.update(como="api", exemplo=f"{text.clipped_text(x.get('product_title'), 45)} por {money.br_price(aliexpress.aliexpress_price(x))}")
                st["passos"].append(f"✓ API de afiliados do AliExpress: \"{ta}\", {st['exemplo']}.")
                return st
            if ps is not None:
                st["passos"].append("✗ A API de afiliados do AliExpress não trouxe produtos no teste.")
        else:
            st["passos"].append("O AliExpress tem API de afiliados, que dá preço sem IA: ligue em Mais › Configurações › Integrações › Mais fontes de preço.")
    if mid in serpapi.SERPAPI_STORES:  # com a chave do SerpApi, os preços vêm por ele
        src, is_enabled, findings = serpapi.SERPAPI_STORES[mid]
        if is_enabled(cfg):
            try:
                xs = list(findings(cfg, search_term))
            except serpapi.SerpApiError as e:
                xs = None
                st["passos"].append(f"✗ SerpApi: {e}")
            x = next((x for x in xs or [] if x["preco"] and item_name.combines(search_term, str(x["nome"] or ""))), None)
            if x:
                st.update(como="api", exemplo=f"{text.clipped_text(x['nome'], 45)} por {money.br_price(x['preco'])}")
                st["passos"].append(f"✓ SerpApi: \"{search_term}\", {st['exemplo']}.")
                return st
            if xs is not None:
                st["passos"].append("✗ O SerpApi não trouxe produtos no teste.")
        elif not serpapi.serpapi_key():
            st["passos"].append(f"O SerpApi traz os preços {src} sem IA: ligue em Mais › Configurações › Integrações › Mais fontes de preço.")
    o, blocked = store_list.MKT_SITES.get(mid), False
    if o:
        st["site"] = o.split("://", 1)[-1].replace("www.", "")
        m = dict(stores_direct.testa_site(o, cfg.get("cep")), nome=name, categoria="online", marketplace=True)
        blocked = bool(m.get("bloqueio")) or (not m.get("sem_resposta") and not m.get("paginas"))
        if m.get("sem_resposta"):
            st["passos"].append(f"✗ O site {st['site']} {m.get('erro') or 'não respondeu'}.")
        elif not m.get("paginas"):
            st["passos"].append(f"✗ O site {st['site']} pede para programas não consultarem os preços.")
        else:
            try:
                ofs = offers_page.site_search(o, m, search_term, True)
            except Exception:  # noqa: BLE001
                ofs = []
            if ofs:
                ex = min(ofs, key=lambda x: x["preco"])
                st.update(como="busca_site", exemplo=f"{ex['produto'][:45]} por {money.br_price(ex['preco'])}")
                st["passos"].append(f"✓ A busca do site traz os preços (sem IA): \"{search_term}\", {st['exemplo']}.")
                memo[o] = m  # a busca do site entra nas próximas buscas (só ela; a lista de produtos não)
            else:
                st["passos"].append(f"✗ O site {st['site']} não deixa o EconomIA ler os preços.")
    if not st["como"]:
        st["como"] = "ia" if options.is_ai_enabled(cfg) else "nenhum"
        st["passos"].append(ai_step(cfg, blocked, "deste marketplace"))
    return st


def probe_store(cfg, cat_id, rid):
    """O teste de preço de uma loja só, de novo e sem o que ficou guardado (botão Testar agora)."""
    PROBE.update({"rodando": True, "atual": 1, "total": 1, "loja": None, "resumo": None})
    try:
        of = data_files.read_json(settings.OFFERS, {}) or {}
        cat = next((c for c in of.get("categorias") or [] if isinstance(c, dict) and c.get("id") == cat_id), None)
        name_list = {r.get("id"): r.get("nome") for r in (cat or {}).get("redes") or [] if isinstance(r, dict)}
        l = next((x for x in (cat or {}).get("lojas") or [] if isinstance(x, dict) and x.get("rede") == rid), None)
        mid = rid[4:] if rid.startswith("mkt:") else (names.mkt_id(name_list.get(rid) or "") if cat_id == "online" else None)
        if mid and mid not in store_list.MARKETPLACES:
            mid = None
        if not mid and (not l or not name_list.get(rid)):
            PROBE["resumo"] = "Não achei essa loja."
            return
        name = name_list.get(rid) or store_list.MARKETPLACES[mid]
        PROBE["loja"] = name
        memo = data_files.read_json(stores_direct.SITE_STORES, {}) or {}
        cache_f = data_files.read_json(settings.FLYERS, {}) or {}
        city, _ = postal_code.cep_city(cfg.get("cep"), cache_f)
        if not mid and sites.without_site(l, name, city or "", cfg):
            findings = sites.sites_by_ai(cfg, [{"nome": name, "endereco": l.get("endereco")}], force=True)
            if findings.get(text.norm(name)):
                l = dict(l, _site_ia=findings[text.norm(name)])
        try:
            st = testa_marketplace(cfg, mid, name, memo) if mid else testa_preco_loja(cat_id, name, l, memo, city or "", cache_f, cfg, [0], force=True)
        except Exception as e:  # noqa: BLE001
            st = {"como": "nenhum", "exemplo": None, "passos": [settings.with_reason("✗ Não consegui testar esta loja.", f"{name}: {e}")], "em": dates.now(), "nome": name}
        data_files.write_json(stores_direct.SITE_STORES, memo)
        weekly.keep_searched(cache_f)
        sources = data_files.read_json(PROBE_FILE, {}) or {}
        sources.setdefault(cat_id, {})[text.norm(name)] = st
        if mid:
            sources[cat_id]["mkt:" + mid] = st  # para o marketplace que ainda não tem loja na última busca
        data_files.write_json(PROBE_FILE, sources)
        silent_stores.responds_again({name: st})
        with merge._blend_lock:
            of = data_files.read_json(settings.OFFERS, {}) or {}
            sites.mark_sources(of.get("categorias") or [])
            data_files.write_json(settings.OFFERS, of)
        settings.log(f"teste de preço {name} (só ela): {st['como']}" + (f" ({st['exemplo']})" if st.get("exemplo") else ""))
        PROBE["resumo"] = f"{name}: " + (st["exemplo"] and f"achei {st['exemplo']}." or "veja em Como foi testado.")
    except Exception as e:  # noqa: BLE001
        PROBE["resumo"] = settings.with_reason("O teste parou. Tente de novo.", e)
    finally:
        PROBE.update({"rodando": False, "loja": None, "terminou_em": dates.now()})
        with contextlib.suppress(OSError):
            vocabulary.write_vocab()
