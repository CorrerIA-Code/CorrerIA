"""Escolher a marca."""
import hashlib
import os
import re
import time
import urllib.request
from datetime import datetime, timezone

from ai import search_prompts
from data import config, files as data_files
from helpers import dates, text
from integrations import inventory, web
from matching import barcodes, item_name, loose, match, sections, suggestions, vocabulary
from search import direct as search_direct, merge, queue, results, silent_stores
from services import options, restock, tastes
import settings
import state
from stores import direct as stores_direct
from shared import arquivos

# ---------- Escolher a marca ---------- O item sem marca (item_generico: "Leite", "Sabão em pó") abre, no Buscar item, a janela Escolher a marca: a
# busca entra na mesma fila (tipo "marcas"), pergunta às lojas com busca no site (as mesmas do Buscar item: Giassi, Angeloni e as VTEX achadas) e
# guarda TODOS os produtos que casam com o item, não só o mais barato de cada loja; o mesmo produto em várias lojas é uma linha (o código de barras
# ou o nome), com o menor preço, a loja, o preço por litro, quilo ou unidade e a foto da loja (pedida pela rota daqui, só na memória: o EconomIA não
# guarda foto de produto). Os amados do InventarIA vêm primeiro (o coração e «Vocês amam»), os odiados por último (cinza, «Vocês não gostam»; só aqui
# eles aparecem, para a pessoa ver e poder escolher), o resto do mais barato por unidade para o mais caro. Escolher uma linha põe os preços dela no
# ofertas.json com o nome do produto (a página troca o nome do item, com o Desfazer). O amar e o odiar da linha gravam no InventarIA
# (/api/integracao/gostos, 1.179.3).
MARCAS = os.path.join(settings.DATA, "marcas.json")
MARCAS_GUARDADAS = 20  # os itens mais recentes
MARCAS_POR_LOJA = 40  # os produtos pedidos a cada loja
MARCAS_LINHAS = 40  # as linhas guardadas (os amados e os odiados entram sempre)
MARCAS_FRESCAS = 6 * 3600  # até quando a janela mostra a busca guardada sem buscar de novo
MARCAS_ERRO = {}  # norm(item) -> {"msg", "em"}
SEM_MARCA_SECOES = ("hortifruti", "acougue", "frutas verduras")  # a granel; a Padaria, só sem linha de marca
_prontas = {"arq": None}


def _lista_pronta_marcas():
    """Da lista pronta (itens_comuns.txt): `granel`, os itens das seções sem marca (Hortifrúti, Açougue e peixaria, Frutas e
    verduras); `padaria`, os da Padaria; `de_marca`, as linhas das seções «Marcas ·»; `palavras`, as palavras
    dessas linhas que nenhuma linha sem marca usa ("omo", "piracanjuba"); `comuns`, as palavras das linhas sem marca."""
    if _prontas["arq"] != suggestions.ITENS_ARQ:
        granel, padaria, comuns, de_marca, sec = set(), set(), set(), [], ""
        try:
            with open(suggestions.ITENS_ARQ, encoding="utf-8") as f:
                for ln in f:
                    ln = ln.strip()
                    if ln.startswith("#"):
                        sec = text.norm(ln)
                        continue
                    n = " ".join(vocabulary.palavras_busca(ln))
                    if not n:
                        continue
                    if sec.startswith("marcas"):
                        de_marca.append(n)
                        continue
                    comuns.update(n.split())
                    if sec.startswith(SEM_MARCA_SECOES):
                        granel.add(n)
                    elif sec.startswith("padaria"):
                        padaria.add(n)
        except OSError:
            pass
        palavras = {w for n in de_marca for w in n.split() if w not in comuns and len(w) >= 3}
        _prontas.update(arq=suggestions.ITENS_ARQ, granel=granel, padaria=padaria, de_marca=de_marca, palavras=palavras, comuns=comuns)
    return _prontas


def item_generico(nome, cfg=None):
    """O item é sem marca? A regra: de 1 a 3 palavras (sem o tamanho, "de" e "em"); nenhuma é marca, nem as de duas ou três palavras juntas, pelas
    marcas que as lojas mostraram nas buscas (o vocabulário; a palavra que também nomeia um item comum da lista pronta não conta) e pelas palavras
    das linhas de marca da lista pronta; sem código de barras; e não é do que se compra a granel (uma linha do Hortifrúti, do Açougue ou das
    Frutas e verduras da lista pronta, ou o começo de duas ou mais: "Tomate", "Banana", mesmo com o protetor "Banana Boat" nas marcas; o
    "Feijão-verde" sozinho não tira o "Feijão"), nem da Padaria sem uma linha de marca começando por ele ("Pão francês"; o "Pão de forma" tem)."""
    pi = vocabulary.palavras_busca(nome)
    if not 1 <= len(pi) <= 3:
        return False
    if cfg is not None and text.norm(nome) in barcodes.eans_da_lista(cfg):
        return False
    pr, marcas = _lista_pronta_marcas(), vocabulary.vocab()["marcas"]
    for w in pi:
        if w in pr["palavras"] or (w in marcas and w not in pr["comuns"] and not item_name.eh_tipo(w)):
            return False
    if any(" ".join(pi[i:j]) in marcas for i in range(len(pi)) for j in range(i + 2, len(pi) + 1)):
        return False
    k = " ".join(pi)
    if k in pr["granel"] or sum(1 for g in pr["granel"] if g.startswith(k + " ")) >= 2:
        return False
    if any(g == k or g.startswith(k + " ") for g in pr["padaria"]):
        return any(m.startswith(k + " ") for m in pr["de_marca"])
    return True


def _diretas_do_cep(cfg, cats, todas):
    """As lojas com busca direta do tipo pedido que atendem o CEP: (chave, loja, categoria, região, unidade)."""
    perto = search_prompts.lojas_perto_cat(cfg)
    pode = set(cats) | ({"online"} if search_prompts.entrega_ligada(cfg) and "online" in (cfg.get("categorias") or list(settings.CATEGORIAS)) else set())
    for k, loja in todas.items():
        cat_id = (loja.get("categoria") or "mercados") if loja.get("fixa") else search_prompts.categoria_da_loja(loja["nome"], perto)
        if cat_id not in pode:
            continue
        try:
            reg, unidade = stores_direct.regiao_direta(k, cfg.get("cep"))
        except Exception as e:  # noqa: BLE001
            settings.log(f"busca direta {loja['nome']}: não consegui saber a loja do CEP ({e})")
            silent_stores._emudeceu(loja["nome"], toda=True)
            continue
        if not reg:
            settings.log(f"busca direta {loja['nome']}: não atende o CEP {cfg.get('cep')}")
            continue
        yield k, loja, cat_id, reg, unidade


PACOTE = re.compile(r"\b\d+\s*x\s*\d|\b(?:kit|pack|leve\s+\d|c/\s*\d+|com\s+\d+\s*(?:un|unid|unidades)\b)", re.I)


def _foto_id(u):
    return hashlib.sha1(u.encode("utf-8")).hexdigest()[:16]


def marcas_nas_lojas(cfg, nome, cats):
    """Os produtos de cada loja com busca no site que casam com o item (o mesmo casamento do Buscar item; sem nenhum pelo nome,
    a busca mais solta, e aí `parecido`). Devolve (linhas, parecido, lojas que responderam, fotos {id: endereço}, quantas
    lojas atendem o CEP). O pacote ("6x1L", "Kit") fica sem o preço por litro (o preço é dos 6)."""
    todas = {k: v for k, v in stores_direct.todas_diretas().items() if (v.get("categoria") or "mercados") in cats or not v.get("fixa")}
    achados, parecido, lojas, tentadas = [], False, [], 0
    for k, loja, cat_id, reg, _ in _diretas_do_cep(cfg, cats, todas):
        tentadas += 1
        state.BUSCA["etapa"] = "as marcas no site · " + loja["nome"]
        try:
            alts = vocabulary.alternativas(nome)
            res = results.unicos([c for a in alts for c in stores_direct.busca_vtex(k, a, reg, MARCAS_POR_LOJA)])
            cand = [c for c, ok in zip(res, match.casa_lista(nome, [c["busca_em"] for c in res], nomes=[c["nome"] for c in res])) if ok]
            cand, _ = sections.filtra_secao(nome, k, cand, set())
            if not cand:  # nada pelo nome: a busca mais solta (termos_relaxados), e o que vier é parecido
                cand, _ = sections.filtra_secao(nome, k, loose.relaxa_vtex(k, nome, reg), set())
                parecido = parecido or bool(cand)
        except Exception as e:  # noqa: BLE001
            settings.log(f"marcas {loja['nome']} '{nome}': {e}")
            silent_stores._consultou(nome, loja["nome"], False)
            continue
        silent_stores._consultou(nome, loja["nome"], True)
        lojas.append(loja["nome"])
        achados += [(loja["nome"], cat_id, loja.get("site") or "", c) for c in cand]
        settings.log(f"marcas {loja['nome']} '{nome}': {len(cand)} produto(s)")
    por, fotos = {}, {}
    for loja, cat_id, site, c in achados:
        k = c.get("ean") or text.norm(c["nome"])
        l = por.get(k)
        if l is None:
            l = por[k] = {"chave": c.get("ean") or hashlib.sha1(k.encode("utf-8")).hexdigest()[:12], "nome": c["nome"][:120],
                          "marca": c.get("marca") or "", "tam": c.get("tam"), "ean": c.get("ean") or "", "lojas": []}
        if not l.get("foto") and text.url_ok(c.get("foto")):
            l["foto"] = _foto_id(c["foto"])
            fotos[l["foto"]] = c["foto"]
        if not any(p["loja"] == loja and p["preco"] <= c["preco"] for p in l["lojas"]):
            l["lojas"] = [p for p in l["lojas"] if p["loja"] != loja] + [{"loja": loja, "preco": c["preco"], "link": c.get("link") or "",
                                                                         "cat": cat_id, "site": site}]
    linhas = []
    for l in por.values():
        l["lojas"].sort(key=lambda p: p["preco"])
        l["preco"], l["loja"] = l["lojas"][0]["preco"], l["lojas"][0]["loja"]
        tam = l.pop("tam")
        if tam and tam[0] and not PACOTE.search(l["nome"]):
            l.update(quantidade=tam[0], unidade=tam[1], por_unidade=round(l["preco"] / tam[0], 2))
        linhas.append(l)
    # a unidade de quase todos (litro no leite) primeiro, do mais barato por unidade; sem tamanho, pelo preço, no fim
    conta = {}
    for l in linhas:
        if l.get("unidade"):
            conta[l["unidade"]] = conta.get(l["unidade"], 0) + 1
    comum = max(conta, key=conta.get) if conta else None
    linhas.sort(key=lambda l: (l.get("unidade") != comum, l.get("por_unidade") or l["preco"], l["preco"]))
    return linhas, parecido, lojas, fotos, tentadas


def _marcas_guardadas():
    with arquivos.trava(MARCAS):  # a tela lê enquanto a fila grava (no Windows, ler na hora da troca dá erro)
        d = data_files.ler_json(MARCAS, {}) or {}
    return d if isinstance(d, dict) else {}


def guarda_marcas(nome, dado):
    with arquivos.trava(MARCAS):
        todas = _marcas_guardadas()
        todas.pop(text.norm(nome), None)
        todas[text.norm(nome)] = dado
        data_files.gravar_json(MARCAS, dict(sorted(todas.items(), key=lambda kv: str((kv[1] or {}).get("em") or ""))[-MARCAS_GUARDADAS:]))


def buscar_marcas(nome):
    """A busca do Escolher a marca (na fila, como as outras): guarda o que as lojas têm para o item em marcas.json."""
    cfg = config.config_cru()
    minha = state.BUSCA.get("vez")
    state.BUSCA.update({"rodando": True, "erro": None, "avisos": [], "atual": 1, "total": 1, "chamadas_ia": None, "etapa": "as marcas de " + nome.lower()})
    silent_stores.zera_consulta()
    MARCAS_ERRO.pop(text.norm(nome), None)
    try:
        if not cfg.get("cep"):
            raise settings.ErroBusca("Salve o CEP em Configurações › Casa antes de buscar.")
        cats = [c for c in (cfg.get("categorias") or list(settings.CATEGORIAS)) if c in ("mercados", "farmacias", "petshops")]
        if not cats or not options.opcao("lojas_diretas", cfg):
            raise settings.ErroBusca("Ligue as lojas com busca no site (mercados, farmácias ou pet shops) em Mais › Lojas.")
        stores_direct.atualiza_diretas(cfg)
        linhas, parecido, lojas, fotos, tentadas = marcas_nas_lojas(cfg, nome, cats)
        if not tentadas:
            raise settings.ErroBusca("Nenhuma loja com busca no site atende o seu CEP. Veja em Mais › Lojas.")
        if not lojas:  # «não achei» só quando alguma loja respondeu (o 1.109.0)
            raise settings.ErroBusca(queue.NAO_RESPONDERAM)
        guarda_marcas(nome, {"item": nome, "em": dates.agora(), "linhas": linhas, "parecido": parecido, "lojas": lojas, "fotos": fotos})
        settings.log(f"marcas de {nome}: {len(linhas)} produto(s) em {len(lojas)} loja(s)")
    except settings.ErroBusca as e:
        MARCAS_ERRO[text.norm(nome)] = {"msg": str(e), "em": time.time()}
        settings.log(f"marcas de {nome}: {e}")
    except Exception as e:  # noqa: BLE001
        MARCAS_ERRO[text.norm(nome)] = {"msg": settings.BUSCA_FALHOU, "em": time.time()}
        settings.log(f"marcas de {nome}: {e}")
    finally:
        try:
            vocabulary.grava_vocab()
        except OSError:
            pass
        queue._solta(minha)


def _estado_marcas(nome):
    """(estado, mensagem) da busca das marcas do item: buscando, fila, erro, pronto (guardada) ou ""."""
    k = text.norm(nome)
    with state._trava:
        queue.busca_ocupada()
        if state.BUSCA["rodando"] and state.BUSCA.get("tipo") == "marcas" and text.norm(state.BUSCA.get("oferta") or "") == k:
            return "buscando", ""
        if any(j["tipo"] == "marcas" and text.norm(j["arg"]) == k for j in queue.FILA):
            return "fila", ""
    e = MARCAS_ERRO.get(k)
    if e and time.time() - e["em"] < queue.ITEM_GUARDA:
        return "erro", e["msg"]
    return ("pronto", "") if k in _marcas_guardadas() else ("", "")


def marcas_do_item(nome, cfg=None, gostos=None):
    """O que a janela Escolher a marca (e a ferramenta escolher_marca) mostra: {item, estado, msg, gostos (o amar e o odiar
    ligados), em?, parecido?, lojas?, linhas: [{chave, nome, marca, preco, loja, lojas (quantas), quantidade?, unidade?,
    por_unidade?, foto?, amado?, odiado?}]}, os amados primeiro e os odiados por último."""
    cfg = config.ler_config() if cfg is None else cfg
    g = tastes.gostos_casa(cfg) if gostos is None else gostos
    est, msg = _estado_marcas(nome)
    out = {"item": nome, "estado": est, "msg": msg, "gostos": tastes.gostos_ligados(cfg)}
    if restock.repor_ligado(cfg, "inventario") and not out["gostos"]:  # Ligado aqui, sem o InventarIA compartilhando: diz por quê
        out["aviso_gostos"] = inventory.INVENTARIO_NAO_COMPARTILHA
    salvo = _marcas_guardadas().get(text.norm(nome))
    if not isinstance(salvo, dict):
        return out
    linhas = []
    for l in salvo.get("linhas") or []:
        x = {k: v for k, v in l.items() if k not in ("lojas", "ean")}
        x["lojas"] = len(l.get("lojas") or [])
        txt = f'{l["nome"]} {l.get("marca") or ""}'
        a = tastes._amado_em(txt, g.get("amados"), nome)
        o = None if a else tastes.odiado_em(txt, g.get("odiados"), nome)
        if a:
            x["amado"] = {"nome": a["nome"], "tipo": a.get("tipo") or "produto", **({"porque": a["porque"]} if a.get("porque") else {})}
        if o:
            x["odiado"] = {"nome": o["nome"], "tipo": o["tipo"], **({"porque": o["porque"]} if o.get("porque") else {})}
        linhas.append(x)
    # Quanto cada um sai a mais por litro (ou quilo) que o menor da mesma medida
    menor = {}
    for x in linhas:
        if x.get("por_unidade"):
            menor[x["unidade"]] = min(menor.get(x["unidade"], x["por_unidade"]), x["por_unidade"])
    for x in linhas:
        if x.get("por_unidade") and menor.get(x["unidade"]):
            x["contra"] = round((x["por_unidade"] / menor[x["unidade"]] - 1) * 100)
    linhas.sort(key=lambda x: 0 if x.get("amado") else 2 if x.get("odiado") else 1)  # a ordem do preço fica dentro de cada grupo
    meio = [x for x in linhas if not x.get("amado") and not x.get("odiado")]
    out.update(em=salvo.get("em"), parecido=bool(salvo.get("parecido")), lojas=list(salvo.get("lojas") or []),
               linhas=[x for x in linhas if x.get("amado")] + meio[:MARCAS_LINHAS] + [x for x in linhas if x.get("odiado")])
    return out


def marcas_frescas(nome):
    """A busca guardada das marcas do item, se é de menos de MARCAS_FRESCAS."""
    s = _marcas_guardadas().get(text.norm(nome))
    try:
        return isinstance(s, dict) and (datetime.now(timezone.utc) - datetime.fromisoformat(s["em"])).total_seconds() < MARCAS_FRESCAS
    except (KeyError, TypeError, ValueError):
        return False


def pedir_marcas(nome, de_novo=False):
    """Começa a busca das marcas (na fila), a não ser que haja uma guardada fresca (e não seja de novo) ou já esteja na fila."""
    if de_novo or not marcas_frescas(nome):
        if _estado_marcas(nome)[0] not in ("fila", "buscando"):
            MARCAS_ERRO.pop(text.norm(nome), None)
            queue.pedir_busca("marcas", nome)
    return marcas_do_item(nome)


def escolher_marca(item, chave, cfg=None):
    """A linha escolhida vira os preços do produto (o nome dele) no ofertas.json, em cada loja onde a busca o achou, como
    se o Buscar item tivesse achado; a página troca o nome do item da lista. Devolve {produto, ean?}; ValueError sem ela."""
    cfg = config.ler_config() if cfg is None else cfg
    salvo = _marcas_guardadas().get(text.norm(item))
    l = next((x for x in (salvo or {}).get("linhas") or [] if x.get("chave") == chave), None)
    if not l:
        raise ValueError("Essa marca não está mais na busca. Toque em Buscar de novo.")
    novo, tam = l["nome"], ((l["quantidade"], l["unidade"]) if l.get("quantidade") else None)
    cfg_itens = dict(cfg, lista=[{"produto": novo}])
    por_cat = {}
    for p in l.get("lojas") or []:
        c = {"nome": novo, "curto": novo[:60], "preco": p["preco"], "de": None, "tam": tam, "link": p.get("link") or "", "ean": l.get("ean") or ""}
        por_cat.setdefault(p.get("cat") or "mercados", {})[p["loja"]] = ([c], p.get("site") or "")
    resultado = []
    for cat_id, por_loja in por_cat.items():
        ent, _ = search_direct.montar_item(novo, {loja: cs for loja, (cs, _) in por_loja.items()})
        lojas = [{"rede": loja, "endereco": None, "distancia_km": None, "site": site, "fontes": ["Site"]} for loja, (_, site) in por_loja.items()]
        resultado.append(results.normalizar(cat_id, {"lojas": lojas, "cupons": [], "ofertas": [], "lista": [ent], "_via": "site"}, cfg_itens))
    merge.mesclar_resultado(resultado, cfg)
    ean = l.get("ean") if barcodes.ean_valido(str(l.get("ean") or "")) else ""
    if ean:
        barcodes.guarda_casados(novo, [ean])
    settings.log(f"marcas de {item}: escolhido {novo}")
    return {"produto": novo, **({"ean": ean} if ean else {})}


FOTOS_MARCA = {}  # (id, grande) -> (bytes, tipo): só na memória (o EconomIA não guarda foto de produto no disco)
FOTOS_MARCA_MAX, FOTO_MARCA_BYTES = 120, 1_500_000
FOTO_TIPOS = {"image/jpeg": b"\xff\xd8", "image/png": b"\x89PNG", "image/webp": b"RIFF", "image/gif": b"GIF8"}


def _tipo_foto_bytes(d):
    """Identifica o tipo real da imagem pelos bytes (CDNs VTEX costumam enviar WebP com Content-Type image/jpeg)."""
    if d.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if d.startswith(b"\x89PNG"):
        return "image/png"
    if len(d) >= 12 and d[:4] == b"RIFF" and d[8:12] == b"WEBP":
        return "image/webp"
    if d.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    return None


def foto_marca(fid, grande=False):
    """(bytes, tipo) da foto de um produto do Escolher a marca: o endereço que a loja deu na busca guardada (nunca um que a
    página manda), pequena (120 px) ou maior (600 px com grande=True), guardada só na memória; None sem ela."""
    if not re.fullmatch(r"[0-9a-f]{16}", str(fid or "")):
        return None
    chave = f"{fid}:g" if grande else fid
    if chave in FOTOS_MARCA:
        return FOTOS_MARCA[chave]
    u = next((s["fotos"][fid] for s in _marcas_guardadas().values() if isinstance(s, dict) and isinstance(s.get("fotos"), dict)
              and fid in s["fotos"]), None)
    if not text.url_ok(u):
        return None
    tam = "600-600" if grande else "120-120"
    u_red = re.sub(r"(/arquivos/ids/\d+)(?:-\d+-\d+)?/", rf"\1-{tam}/", u)
    tentativas = [u_red, u] if u_red != u else [u]
    achou = None
    for url in tentativas:
        req = urllib.request.Request(url, headers={"User-Agent": web.NAVEGADOR, "Accept": "image/webp,image/png,image/jpeg,*/*;q=0.8"})
        try:
            with web._abridor_dados.open(req, timeout=10) as r:  # fora da conta das lojas que responderam (não é a busca)
                d = web._le(r, FOTO_MARCA_BYTES + 1)
        except (OSError, ValueError) as e:
            settings.log(f"foto da marca: {e}")
            continue
        if len(d) > FOTO_MARCA_BYTES:
            continue
        tipo = _tipo_foto_bytes(d)
        if tipo:
            achou = (d, tipo)
            break
    if not achou:
        return None
    if len(FOTOS_MARCA) >= FOTOS_MARCA_MAX:
        FOTOS_MARCA.pop(next(iter(FOTOS_MARCA)))
    FOTOS_MARCA[chave] = achou
    return achou
