"""O teste de preço de cada loja."""
import os
import time
import urllib.request
from datetime import datetime

from data import files as data_files
from flyers import aggregators, instagram, weekly
from helpers import dates, money, text
from integrations import aliexpress, postal_code, serpapi, shopee
from matching import item_name, vocabulary
from search import merge, silent_stores
from services import options
import settings
from stores import benefits, catalog, direct as stores_direct, names, offers_page, sites

# ---------- teste de preço de cada loja (no Encontrar lojas): o que funciona sem IA e o que não ----------
SONDA_FILE = os.path.join(settings.DATA, "fontes_preco.json")
SONDA = {"rodando": False, "atual": 0, "total": 0, "loja": None, "terminou_em": None, "resumo": None}
TERMO_TESTE = {"farmacias": "dipirona", "mercados": "leite", "petshops": "ração"}


def chave_direta(origem):
    for k, v in stores_direct.todas_diretas().items():
        if stores_direct.origem_de(v.get("site") or "") == origem:
            return k
    return None


def lojas_acompanhadas(cfg, categorias):
    lojas_cfg = cfg.get("lojas") or {}
    ignorar, manter = set(lojas_cfg.get("ignorar") or []), set(lojas_cfg.get("manter") or [])
    try:
        raio = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        raio = 2.0
    out = []
    for c in categorias:
        if not isinstance(c, dict) or c.get("id") not in TERMO_TESTE:
            continue
        nomes = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            rid, d = l.get("rede"), l.get("distancia_km")
            if not nomes.get(rid) or rid in ignorar or (isinstance(d, (int, float)) and d > raio and rid not in manter):
                continue
            out.append((c["id"], rid, nomes[rid], l))
    return out


def passo_ia(cfg, barrado, de="desta loja"):
    """O último passo do teste, quando o preço só pode vir da busca na web da IA. Se o site barra programas (proteção ou
    robots.txt), diz que a IA pesquisa em seu nome, como o Google e o Claude fazem, sem forçar a entrada no site."""
    if options.ia_ligada(cfg):
        return f"✓ O preço {de} vem da busca na web da IA, que pesquisa em seu nome." if barrado else "Preço só pela busca na web com IA."
    return f"✗ Sem IA, não há de onde tirar o preço {de}. Ligue em Mais › Configurações › Integrações › Usar IA."


def quem_le(cfg, o_que):
    """Fim do passo de um folheto ou post achado: quem lê, e só se a busca vai mesmo ler (IA e Folhetos ligados;
    o Instagram também segue a opção Folhetos)."""
    if not options.ia_ligada(cfg):
        return f"; ler {o_que} precisa da IA."
    return "; a IA lê na próxima busca." if options.opcao("folhetos", cfg) else "; Folhetos desligados em Mais › Configurações › Opções."


def testa_preco_loja(cat_id, nome, l, memo, cidade, cache_f, cfg, buscas_folheto, forcar=False):
    """Tenta um preço de exemplo sem IA e diz, passo a passo, o que funcionou e o que não."""
    termo = TERMO_TESTE.get(cat_id, "leite")
    st = {"como": None, "exemplo": None, "site": None, "passos": [], "em": dates.agora(), "nome": nome}
    if l.get("_site_ia"):
        st["site_url"] = l["_site_ia"]
    manual = next((a["site"] for a in ((cfg.get("lojas") or {}).get("adicionar") or [])
                   if isinstance(a, dict) and text.url_ok(a.get("site")) and text.texto(a.get("nome"), 60)
                   and names.mesma_loja(text.texto(a["nome"], 60).split(",")[0], nome)), None)
    social_manual = manual if manual and names.rede_social(manual) else None
    if social_manual:
        manual = None
    site = manual or names.site_loja(l.get("site")) or stores_direct.site_da_rede(nome, cidade) or l.get("_site_ia")
    barrado = False
    if site:
        o = stores_direct.origem_de(site)
        st["site"] = o.split("://", 1)[-1].replace("www.", "")
        k0 = chave_direta(o)
        m = {"vtex": True, "permite": True} if k0 and stores_direct.todas_diretas()[k0].get("fixa") else memo.get(o) or {}
        if forcar and not (k0 and stores_direct.todas_diretas()[k0].get("fixa")):
            m = {}
        if not m or m.get("sem_resposta"):  # no Encontrar lojas, site que falhou é testado de novo na hora
            m = memo[o] = dict(stores_direct.testa_site(o, cfg.get("cep")), nome=nome, categoria=cat_id)
        barrado = bool(m.get("bloqueio")) or (not m.get("sem_resposta") and not (m.get("vtex") and m.get("permite")) and not m.get("paginas"))
        if m.get("sem_resposta"):  # tenta de novo amanhã; a proteção contra programas não costuma mudar, então nem promete
            st["passos"].append(f"✗ O site {st['site']} {m.get('erro') or 'não respondeu'}" + ("." if m.get("bloqueio") else ". Tento de novo amanhã."))
        elif m.get("vtex") and m.get("permite"):
            k = chave_direta(o)
            if not k:
                stores_direct.VTEX_ACHADAS[text.slug(nome, 30)] = {"nome": nome, "site": o, "categoria": cat_id}
                k = text.slug(nome, 30)
            try:
                reg, unidade = stores_direct.regiao_direta(k, cfg.get("cep"))
            except Exception as e:  # noqa: BLE001
                reg, unidade = None, None
                st["passos"].append(settings.com_motivo(f"✗ O site {st['site']} não disse qual loja atende o seu CEP.", e))
            if reg:
                st["passos"].append(f"✓ Site com busca direta, loja {unidade or 'do seu CEP'}.")
                try:
                    cands = [c for c in stores_direct.busca_vtex(k, termo, reg) if item_name.combina(termo, c["busca_em"])]
                except Exception:  # noqa: BLE001
                    cands = []
                if cands:
                    c = min(cands, key=lambda x: x["preco"])
                    st.update(como="site", exemplo=f"{c['nome'][:45]} por {money.br_preco(c['preco'])}")
                    st["passos"].append(f"✓ Achei \"{termo}\" no site: {st['exemplo']}.")
                else:
                    st["passos"].append(f"✗ A busca do site não trouxe \"{termo}\" com estoque.")
            elif reg is None and not st["passos"]:
                st["passos"].append(f"✗ O site {st['site']} não entrega no seu CEP.")
        elif not m.get("paginas"):
            st["passos"].append(f"✗ O site {st['site']} pede para programas não consultarem os preços.")
        else:
            try:
                ofs_b = offers_page.busca_do_site(o, m, termo, forcar)
            except Exception:  # noqa: BLE001
                ofs_b = []
            if ofs_b:
                ex = min(ofs_b, key=lambda x: x["preco"])
                st.update(como="busca_site", exemplo=f"{ex['produto'][:45]} por {money.br_preco(ex['preco'])}")
                st["passos"].append(f"✓ A busca do site traz os preços (sem IA): \"{termo}\", {st['exemplo']}.")
            else:
                st["passos"].append("✗ Não achei uma busca do site que mostre os preços para programas.")
        if not st["como"] and m and not m.get("sem_resposta") and not (m.get("vtex") and m.get("permite")) and m.get("paginas"):
            try:
                cat = catalog.baixa_catalogo(o, m)
            except Exception:  # noqa: BLE001
                cat = {"urls": []}
            if not cat.get("urls"):
                st["passos"].append(f"✗ O site {st['site']} não publica a lista de produtos (sitemap).")
            else:
                st["passos"].append(f"✓ Lista de produtos do site: {len(cat['urls'])} páginas.")
                achou = None
                for u in catalog.procura_catalogo(cat["urls"], termo, 3):
                    r = catalog.preco_produto(o, cat, u)
                    if r and r.get("preco") and r.get("disponivel"):
                        achou = r
                        break
                try:
                    data_files.gravar_json(catalog.arquivo_catalogo(o), cat)
                except OSError:
                    pass
                if not achou:  # a loja pode não vender o item de exemplo (cama, roupa de pet): tenta outros produtos
                    tentadas = set(catalog.procura_catalogo(cat["urls"], termo, 3))
                    resto = [x for x in cat["urls"] if x not in tentadas]
                    # o sitemap pode começar pelas categorias: vão primeiro os endereços com cara de produto
                    for u in sorted(resto[:5000], key=catalog.parece_produto, reverse=True)[:4]:
                        r = catalog.preco_produto(o, cat, u)
                        if r and r.get("preco") and r.get("disponivel"):
                            achou = r
                            st["passos"].append(f"Não achei \"{termo}\" no site; testei outro produto.")
                            break
                    try:
                        data_files.gravar_json(catalog.arquivo_catalogo(o), cat)
                    except OSError:
                        pass
                if achou:
                    st.update(como="paginas", exemplo=f"{(achou.get('nome') or termo)[:40]} por {money.br_preco(achou['preco'])}")
                    st["passos"].append(f"✓ Preço lido na página do produto: {st['exemplo']}.")
                else:
                    st["passos"].append("✗ Não consegui ler o preço nas páginas de produto do site.")
            if not st["como"]:  # sem lista de produtos: os preços que a própria página do site mostra
                pag = manual or site
                try:
                    ofs, lidas = offers_page.ofertas_do_site(pag if urllib.parse.urlsplit(pag).path not in ("", "/") else o + "/", m, forcar)
                except Exception as e:  # noqa: BLE001
                    ofs, lidas = [], []
                    st["passos"].append(settings.com_motivo("✗ Não consegui abrir a página do site.", f"{o}: {e}"))
                if ofs is None:
                    st["passos"].append("✗ O site pede para programas não lerem essa página.")
                elif ofs:
                    alvo = next((x for x in ofs if item_name.combina(termo, x["produto"])), None)
                    ex = alvo or ofs[0]
                    st.update(como="ofertas_site", url=lidas[0], exemplo=f"{ex['produto'][:45]} por {money.br_preco(ex['preco'])}")
                    st["passos"].append(f"✓ A página do site mostra {len(ofs)} produto(s) com preço, lidos sem IA" + (f" ({len(lidas)} páginas)" if len(lidas) > 1 else "") + ".")
                    st["passos"].append(f"✓ Achei \"{termo}\": {st['exemplo']}." if alvo else
                                        f"Não tem \"{termo}\" nas ofertas de hoje. A cada busca, os itens da sua lista são procurados nelas.")
                elif lidas:
                    st["passos"].append(f"✗ Não achei preços no texto da página {lidas[0].split('://', 1)[-1][:50]} (o site monta os preços no navegador).")
    elif names.rede_social(social_manual or l.get("social") or l.get("site")):
        u = social_manual or l.get("social") or l.get("site")
        if not instagram.insta_handle(u):
            st["passos"].append(f"✗ O site desta loja no mapa é {names.rede_social(u)} ({u.split('://', 1)[-1][:40]}), sem preços para ler.")
    else:
        st["passos"].append("✗ O mapa não traz o site desta loja." + ("" if options.ia_ligada(cfg) or sites.brave_chave() else
                                                                        " Com a chave do Brave em Mais fontes de preço, ou com a IA ligada, o app procura o site."))
    h = instagram.insta_handle(social_manual) or instagram.insta_handle(l.get("social"))
    if h and not st["como"]:
        st["instagram"] = h
        if instagram.insta_pronto():
            cache_i = data_files.ler_json(instagram.INSTAGRAM, {}) or {}
            posts, erro = instagram.insta_posts(h, cache_i, forcar)
            data_files.gravar_json(instagram.INSTAGRAM, cache_i)
            lido = [v for v in (cache_i.get("lidos") or {}).values()
                    if v.get("handle") == h and v.get("r") and (v.get("ate") or "9999") >= dates.hoje_br()]
            if lido:
                st["como"] = "instagram"
                st["passos"].append(f"✓ Encarte do Instagram (@{h}) já lido, guardado até {datetime.fromisoformat(max(v['ate'] for v in lido)).strftime('%d/%m')}.")
            elif erro:
                st["passos"].append(f"✗ Instagram @{h}: {erro}.")
            else:
                enc = instagram.posts_encarte(posts)
                if enc:
                    st["como"] = "instagram_novo"
                    st["passos"].append(f"✓ Instagram @{h}: post de oferta de {datetime.fromisoformat(enc[0]['de']).strftime('%d/%m')}" + quem_le(cfg, "o post"))
                else:
                    st["passos"].append(f"✗ Instagram @{h}: nenhum post de oferta nos últimos {instagram.INSTA_DIAS} dias.")
        else:
            st["passos"].append(f"Tem Instagram (@{h}): ligue o Instagram em Mais › Configurações › Integrações › Mais fontes de preço para ler os encartes.")
    if not st["como"]:
        guardados = [v for v in (cache_f.get("itens") or {}).values() if text.norm(v.get("loja", "")) == text.norm(nome) and v.get("r")]
        if guardados:
            st["como"] = "folheto"
            st["passos"].append("✓ Folheto da semana já lido, guardado até vencer.")
        elif buscas_folheto[0] < 8:
            buscas_folheto[0] += 1
            if forcar:  # procura a loja de novo nos sites de encartes, sem a memória de "não tem"
                for k in [k for k in (cache_f.get("_lojas") or {}) if k.endswith(":" + text.slug(nome, 40))]:
                    cache_f["_lojas"].pop(k, None)
            alvo_f = {"nome": nome, "categoria": cat_id}
            try:
                a, _, cands = weekly.achar_folhetos(alvo_f, cache_f)
            except Exception:  # noqa: BLE001
                a, cands = None, []
            diag_f = alvo_f.get("_diag") or {}
            if cands:
                st["como"] = "folheto_novo"
                st["passos"].append(f"✓ Tem folheto da semana no {a['nome']}" + quem_le(cfg, "o folheto"))
            else:
                sem = [x["nome"] for x in aggregators.AGREGADORES if x["nome"] not in diag_f]
                txt = ("✗ Sem folheto no " + ", ".join(sem[:-1]) + (" e " if len(sem) > 1 else "") + sem[-1]) if sem else "✗ Sem folheto"
                txt += "".join(f"; {k}: {v}" for k, v in diag_f.items())
                st["passos"].append(txt + ".")
    if not st["como"]:
        st["como"] = "ia" if options.ia_ligada(cfg) else "nenhum"
        st["passos"].append(passo_ia(cfg, barrado))
    return st


MAX_CLUBES_SONDA = 12  # redes por Encontrar lojas (uma pergunta à IA, com a busca na web, cada)
DIAS_CLUBE = 60  # os benefícios guardados valem por esse tempo


def clubes_das_lojas(cfg, alvos, maximo=MAX_CLUBES_SONDA):
    """No Encontrar lojas, os benefícios do clube de cada rede acompanhada (farmácias, mercados e pet shops),
    com a IA ligada: uma pergunta por rede ainda não procurada ou procurada há mais de DIAS_CLUBE dias. Devolve quantas."""
    if not options.ia_ligada(cfg):
        return 0
    todos = data_files.ler_json(benefits.CLUBES_FILE, {}) or {}
    limite = time.time() - DIAS_CLUBE * 86400
    feitos, vistos = 0, set()
    for cat_id, _, nome, _ in alvos:
        k = names.chave_loja(nome)
        if cat_id not in ("mercados", "farmacias", "petshops") or not k or k in vistos:
            continue
        vistos.add(k)
        r = todos.get(k)
        if isinstance(r, dict) and (dates._quando(r.get("em")) or 0) >= limite:
            continue
        if feitos >= maximo:
            break
        SONDA.update({"etapa": "clubes", "loja": nome})
        try:
            benefits.beneficios_clube({"nome": nome})
            feitos += 1
        except settings.ErroCota:
            break
        except settings.ErroBusca as e:
            settings.log(f"benefícios do clube de {nome}: {e}")
    return feitos


def sonda_lojas(cfg):
    SONDA.update({"rodando": True, "atual": 0, "total": 0, "loja": None, "resumo": None, "etapa": None})
    try:
        stores_direct.atualiza_diretas(cfg, max_novas=30)
        of = data_files.ler_json(settings.OFERTAS, {}) or {}
        alvos = lojas_acompanhadas(cfg, of.get("categorias") or [])
        SONDA["total"] = len(alvos)
        memo = data_files.ler_json(stores_direct.LOJAS_SITE, {}) or {}
        cache_f = data_files.ler_json(settings.FOLHETOS, {}) or {}
        cidade, _ = postal_code.cidade_do_cep(cfg.get("cep"), cache_f)
        faltam = [{"nome": nome, "endereco": l.get("endereco")} for _, _, nome, l in alvos if sites.sem_site(l, nome, cidade or "", cfg)]
        if faltam:
            SONDA["loja"] = "procurando o site das lojas"
            achados = sites.sites_por_ia(cfg, faltam)
            alvos = [(c, r, n, dict(l, _site_ia=achados[text.norm(n)]) if text.norm(n) in achados and sites.sem_site(l, n, cidade or "", cfg) else l)
                     for c, r, n, l in alvos]
        fontes = data_files.ler_json(SONDA_FILE, {}) or {}
        buscas_folheto = [0]
        conta, testes = {}, {}
        for i, (cat_id, _rid, nome, l) in enumerate(alvos, 1):
            SONDA.update({"atual": i, "loja": nome})
            try:
                st = testa_preco_loja(cat_id, nome, l, memo, cidade or "", cache_f, cfg, buscas_folheto)
            except Exception as e:  # noqa: BLE001
                st = {"como": "nenhum", "exemplo": None, "passos": [settings.com_motivo("✗ Não consegui testar esta loja.", f"{nome}: {e}")], "em": dates.agora()}
            fontes.setdefault(cat_id, {})[text.norm(nome)] = testes[nome] = st
            conta[st["como"]] = conta.get(st["como"], 0) + 1
            settings.log(f"teste de preço {nome}: {st['como']}" + (f" ({st['exemplo']})" if st.get("exemplo") else ""))
        data_files.gravar_json(stores_direct.LOJAS_SITE, memo)
        data_files.gravar_json(settings.FOLHETOS, cache_f)
        data_files.gravar_json(SONDA_FILE, fontes)
        silent_stores.voltou_a_responder(testes)
        with merge._mescla_trava:
            of = data_files.ler_json(settings.OFERTAS, {}) or {}
            sites.marca_fontes(of.get("categorias") or [])
            data_files.gravar_json(settings.OFERTAS, of)
        n_clubes = clubes_das_lojas(cfg, alvos)
        sem_ia = sum(conta.get(k, 0) for k in ("site", "paginas", "ofertas_site", "busca_site"))
        partes = [f"{sem_ia} com preço direto do site"] if sem_ia else []
        enc = sum(conta.get(k, 0) for k in ("folheto", "folheto_novo", "instagram", "instagram_novo"))
        if enc:
            partes.append(f"{enc} com folheto ou encarte no Instagram")
        if conta.get("ia"):
            partes.append(f"{conta['ia']} só pela busca com IA")
        if conta.get("nenhum"):
            partes.append(f"{conta['nenhum']} sem fonte de preço sem IA")
        SONDA["resumo"] = (("Testei " + str(len(alvos)) + (" loja: " if len(alvos) == 1 else " lojas: ") + ", ".join(partes) + ".") if alvos else "Nenhuma loja para testar.") \
            + (f" Benefícios do clube de {n_clubes} rede{'s' if n_clubes != 1 else ''}." if n_clubes else "")
    except Exception as e:  # noqa: BLE001
        SONDA["resumo"] = settings.com_motivo("O teste parou. Tente de novo.", e)
    finally:
        SONDA.update({"rodando": False, "loja": None, "terminou_em": dates.agora()})
        try:
            vocabulary.grava_vocab()
        except OSError:
            pass


TERMO_ONLINE = "café"


def testa_marketplace(cfg, mid, nome, memo):
    """Teste de preço de um marketplace (botão Testar agora em Online): API de afiliados, busca do site, senão só IA.
    A lista de produtos (sitemap) fica de fora: num marketplace ela tem milhões de páginas."""
    termo = TERMO_ONLINE
    st = {"como": None, "exemplo": None, "site": None, "passos": [], "em": dates.agora(), "nome": nome}
    if mid == "shopee":
        if shopee.shopee_pronta():
            try:
                nodes = shopee.shopee_produtos(termo + " 500 g", 5)
            except shopee.ErroShopee as e:
                nodes = None
                st["passos"].append(f"✗ API de afiliados da Shopee: {e}")
            x = next((n for n in nodes or [] if money.numero(n.get("priceMin"))), None)
            if x:
                st.update(como="api", exemplo=f"{text.texto(x.get('productName'), 45)} por {money.br_preco(money.numero(x['priceMin']))}")
                st["passos"].append(f"✓ API de afiliados da Shopee: \"{termo}\", {st['exemplo']}.")
                return st
            if nodes is not None:
                st["passos"].append("✗ A API de afiliados da Shopee não trouxe produtos no teste.")
        else:
            st["passos"].append("A Shopee tem API de afiliados, que dá preço sem IA: ligue em Mais › Configurações › Integrações › Mais fontes de preço.")
    if mid == "aliexpress":
        if aliexpress.aliexpress_pronta():
            ta = "garrafa térmica"  # café quase não tem lá
            try:
                ps = aliexpress.aliexpress_produtos(ta, 5)
            except aliexpress.ErroAliExpress as e:
                ps = None
                st["passos"].append(f"✗ API de afiliados do AliExpress: {e}")
            x = next((p for p in ps or [] if aliexpress.aliexpress_preco(p)), None)
            if x:
                st.update(como="api", exemplo=f"{text.texto(x.get('product_title'), 45)} por {money.br_preco(aliexpress.aliexpress_preco(x))}")
                st["passos"].append(f"✓ API de afiliados do AliExpress: \"{ta}\", {st['exemplo']}.")
                return st
            if ps is not None:
                st["passos"].append("✗ A API de afiliados do AliExpress não trouxe produtos no teste.")
        else:
            st["passos"].append("O AliExpress tem API de afiliados, que dá preço sem IA: ligue em Mais › Configurações › Integrações › Mais fontes de preço.")
    if mid in serpapi.SERPAPI_LOJAS:  # Com a chave do SerpApi, os preços vêm por ele, e as Lojas diziam que não havia de onde tirar
        de, ligada, achados = serpapi.SERPAPI_LOJAS[mid]
        if ligada(cfg):
            try:
                xs = list(achados(cfg, termo))
            except serpapi.ErroSerpApi as e:
                xs = None
                st["passos"].append(f"✗ SerpApi: {e}")
            x = next((x for x in xs or [] if x["preco"] and item_name.combina(termo, str(x["nome"] or ""))), None)
            if x:
                st.update(como="api", exemplo=f"{text.texto(x['nome'], 45)} por {money.br_preco(x['preco'])}")
                st["passos"].append(f"✓ SerpApi: \"{termo}\", {st['exemplo']}.")
                return st
            if xs is not None:
                st["passos"].append("✗ O SerpApi não trouxe produtos no teste.")
        elif not serpapi.serpapi_chave():
            st["passos"].append(f"O SerpApi traz os preços {de} sem IA: ligue em Mais › Configurações › Integrações › Mais fontes de preço.")
    o, barrado = settings.MKT_SITES.get(mid), False
    if o:
        st["site"] = o.split("://", 1)[-1].replace("www.", "")
        m = dict(stores_direct.testa_site(o, cfg.get("cep")), nome=nome, categoria="online", marketplace=True)
        barrado = bool(m.get("bloqueio")) or (not m.get("sem_resposta") and not m.get("paginas"))
        if m.get("sem_resposta"):
            st["passos"].append(f"✗ O site {st['site']} {m.get('erro') or 'não respondeu'}.")
        elif not m.get("paginas"):
            st["passos"].append(f"✗ O site {st['site']} pede para programas não consultarem os preços.")
        else:
            try:
                ofs = offers_page.busca_do_site(o, m, termo, True)
            except Exception:  # noqa: BLE001
                ofs = []
            if ofs:
                ex = min(ofs, key=lambda x: x["preco"])
                st.update(como="busca_site", exemplo=f"{ex['produto'][:45]} por {money.br_preco(ex['preco'])}")
                st["passos"].append(f"✓ A busca do site traz os preços (sem IA): \"{termo}\", {st['exemplo']}.")
                memo[o] = m  # a busca do site entra nas próximas buscas (só ela; a lista de produtos não)
            else:
                st["passos"].append(f"✗ A busca do site {st['site']} não mostra os preços para programas (ou o robots.txt não deixa).")
    if not st["como"]:
        st["como"] = "ia" if options.ia_ligada(cfg) else "nenhum"
        st["passos"].append(passo_ia(cfg, barrado, "deste marketplace"))
    return st


def sonda_loja(cfg, cat_id, rid):
    """O teste de preço de uma loja só, de novo e sem o que ficou guardado (botão Testar agora)."""
    SONDA.update({"rodando": True, "atual": 1, "total": 1, "loja": None, "resumo": None})
    try:
        of = data_files.ler_json(settings.OFERTAS, {}) or {}
        cat = next((c for c in of.get("categorias") or [] if isinstance(c, dict) and c.get("id") == cat_id), None)
        nomes = {r.get("id"): r.get("nome") for r in (cat or {}).get("redes") or [] if isinstance(r, dict)}
        l = next((x for x in (cat or {}).get("lojas") or [] if isinstance(x, dict) and x.get("rede") == rid), None)
        mid = rid[4:] if rid.startswith("mkt:") else (names.mkt_id(nomes.get(rid) or "") if cat_id == "online" else None)
        if mid and mid not in settings.MARKETPLACES:
            mid = None
        if not mid and (not l or not nomes.get(rid)):
            SONDA["resumo"] = "Não achei essa loja."
            return
        nome = nomes.get(rid) or settings.MARKETPLACES[mid]
        SONDA["loja"] = nome
        memo = data_files.ler_json(stores_direct.LOJAS_SITE, {}) or {}
        cache_f = data_files.ler_json(settings.FOLHETOS, {}) or {}
        cidade, _ = postal_code.cidade_do_cep(cfg.get("cep"), cache_f)
        if not mid and sites.sem_site(l, nome, cidade or "", cfg):
            achados = sites.sites_por_ia(cfg, [{"nome": nome, "endereco": l.get("endereco")}], forcar=True)
            if achados.get(text.norm(nome)):
                l = dict(l, _site_ia=achados[text.norm(nome)])
        try:
            st = testa_marketplace(cfg, mid, nome, memo) if mid else testa_preco_loja(cat_id, nome, l, memo, cidade or "", cache_f, cfg, [0], forcar=True)
        except Exception as e:  # noqa: BLE001
            st = {"como": "nenhum", "exemplo": None, "passos": [settings.com_motivo("✗ Não consegui testar esta loja.", f"{nome}: {e}")], "em": dates.agora(), "nome": nome}
        data_files.gravar_json(stores_direct.LOJAS_SITE, memo)
        data_files.gravar_json(settings.FOLHETOS, cache_f)
        fontes = data_files.ler_json(SONDA_FILE, {}) or {}
        fontes.setdefault(cat_id, {})[text.norm(nome)] = st
        if mid:
            fontes[cat_id]["mkt:" + mid] = st  # para o marketplace que ainda não tem loja na última busca
        data_files.gravar_json(SONDA_FILE, fontes)
        silent_stores.voltou_a_responder({nome: st})
        with merge._mescla_trava:
            of = data_files.ler_json(settings.OFERTAS, {}) or {}
            sites.marca_fontes(of.get("categorias") or [])
            data_files.gravar_json(settings.OFERTAS, of)
        settings.log(f"teste de preço {nome} (só ela): {st['como']}" + (f" ({st['exemplo']})" if st.get("exemplo") else ""))
        SONDA["resumo"] = f"{nome}: " + (st["exemplo"] and f"achei {st['exemplo']}." or "veja em Como foi testado.")
    except Exception as e:  # noqa: BLE001
        SONDA["resumo"] = settings.com_motivo("O teste parou. Tente de novo.", e)
    finally:
        SONDA.update({"rodando": False, "loja": None, "terminou_em": dates.agora()})
        try:
            vocabulary.grava_vocab()
        except OSError:
            pass
