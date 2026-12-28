"""Comparar uma oferta com as outras lojas."""
import os
import re

from ai import usage
from data import config, files as data_files
from helpers import dates, money, text
from matching import item_name, size, vocabulary
from search import focused, queue, results, silent_stores, without_ai
from services import options
import settings
import state
from stores import site_age


def comparacoes_da_tela():
    """Os Comparar preço guardados, com o dia nos preços de um site novo."""
    comp, novos = comparacoes(), site_age._os_novos()
    for c in comp.values() if novos else []:
        for p in (c.get("precos") if isinstance(c, dict) else None) or []:
            d = novos.get(site_age.site_do_link(p.get("fonte"))) if isinstance(p, dict) and p.get("online") else None
            if d:
                p["site_novo"] = d
    return comp


# ---------- comparar uma oferta com as outras lojas ----------
# A oferta pode ser "−49%" numa loja e ainda assim mais cara que o preço normal de outra. O Comparar preço procura o
# mesmo produto nas outras lojas, como o Buscar item (primeiro os sites, a IA só se faltar), sem pôr na lista.
COMPARACOES = os.path.join(settings.DATA, "comparacoes.json")
MAX_COMPARACOES = 60
OFERTA_SUMIU = "Essa oferta não está mais nas ofertas. Toque em Buscar para atualizar."


def acha_oferta(oid):
    """(categoria, oferta, nome da loja) de uma oferta do ofertas.json, pelo id; (None, None, "") se não houver."""
    of = data_files.ler_json(settings.OFERTAS, {}) or {}
    for c in of.get("categorias") or []:
        if not isinstance(c, dict):
            continue
        for o in c.get("ofertas") or []:
            if isinstance(o, dict) and o.get("id") == oid and o.get("produto") and money.numero(o.get("preco_oferta")):
                nomes = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
                return c.get("id"), o, nomes.get(o.get("rede")) or ""
    return None, None, ""


def termo_da_oferta(produto):
    """O que procurar: o nome da oferta, sem o tamanho que vem depois do " · " ("Protetor Nivea FPS 50 · 200 ml")."""
    return " ".join(str(produto or "").split(" · ")[0].split())[:100]


def tamanho_da_oferta(o):
    """O tamanho da oferta numa unidade comum, para comparar pelo preço por quilo, litro ou unidade; None se não souber."""
    if o.get("unidade"):  # preço por quilo ou por litro
        return money.medida(1, o["unidade"])
    t = o.get("tamanho") if isinstance(o.get("tamanho"), dict) else {}
    return money.medida(t.get("quantidade"), t.get("unidade")) or size.tamanho_nome(str(o.get("produto") or "").replace(" · ", " "))


N_EM_1 = re.compile(r"\b(\d)\s*(?:em|in)\s*(\d)\b", re.I)  # "4 em 1", "2in1": o produto é outro com outro número


def palavras_produto(t):
    """As palavras que dizem qual é o produto (sem tamanho, números e palavras vazias), com o "4 em 1" numa palavra só."""
    return [w for w in vocabulary.palavras_busca(N_EM_1.sub(r"\1em\2", str(t or ""))) if len(w) >= 3]


def nunca_produto(cfg, produto):
    """A oferta tem uma das palavras que a pessoa nunca quer ver ("energético", em Configurações › Casa › Nunca mostrar), no começo de uma palavra do
    nome, em qualquer loja e tamanho? A mesma regra do termoNunca da página."""
    n = " " + text.norm(produto or "") + " "
    termos = ((cfg.get("perfil") or {}).get("nunca_produtos") or []) if isinstance(cfg, dict) else []
    return any(t and (" " + t) in n for t in (text.norm(x) for x in termos if isinstance(x, str)))


RESTR_TAG = {"lactose": "lactose", "gluten": "gluten", "vegetariano": "carnes", "acucar": "acucar"}


def _qtd(v):
    try:
        return max(0, int(float(v)))
    except (TypeError, ValueError):
        return 0


def oferta_escondida(cfg, o):
    """A oferta que a tela esconde (em Escondidas, nas Ofertas): a que a pessoa escondeu, a do Nunca mostrar, a de uma etiqueta que ela não quer, a
    de bebê numa casa sem crianças, a de pet sem pets (ou de outro bicho) e a que bate com uma restrição. A mesma regra do escondida da página,
    para a Conversa e as ferramentas não falarem de oferta que a tela não mostra."""
    cfg = cfg if isinstance(cfg, dict) else {}
    p = cfg.get("perfil") if isinstance(cfg.get("perfil"), dict) else {}
    if (o.get("id") or f'{o.get("rede")}|{o.get("produto")}') in set(cfg.get("ocultas") or []):
        return True
    if nunca_produto(cfg, o.get("produto")):
        return True
    tags = [t for t in (o.get("tags") or []) if isinstance(t, str)]
    if any(t in tags for t in (p.get("nunca") or [])):
        return True
    if "bebe" in tags and _qtd(p.get("criancas")) + _qtd(p.get("bebes")) == 0:
        return True
    if "pet" in tags:
        v = p.get("pets")
        pets = {k: (1 if isinstance(v, list) and k in v else _qtd(v.get(k)) if isinstance(v, dict) else 0) for k in ("cachorro", "gato", "outros")}
        if not sum(pets.values()):
            return True
        bichos = [b for b in ("gato", "cachorro") if b in tags]
        if bichos and not any(pets[b] > 0 for b in bichos):
            return True
    return any(r in RESTR_TAG and RESTR_TAG[r] in tags for r in (p.get("restricoes") or []))


def outro_produto(oferta, nome):
    """O produto achado numa loja é outro, não o da oferta? Comparar preço só junta o mesmo produto (o "Creme Nivea Men 4 em 1" não é o "Creme de
    Barbear Nivea Men Sensitive"). É outro quando o "N em 1" não bate (a oferta tem e o produto não, ou é outro número), ou quando o nome tem 2
    palavras ou mais que a oferta não tem e falta nele alguma palavra da oferta. Palavras a mais sozinhas (o "de Oliva" do azeite, "Rosto Barba
    Mãos") não bastam."""
    po, pn = palavras_produto(oferta), palavras_produto(nome)
    if not po or not pn:
        return False
    n_em_1 = [{w for w in ws if re.fullmatch(r"\dem\d", w)} for ws in (po, pn)]
    if n_em_1[0] and n_em_1[0] != n_em_1[1]:
        return True
    so_oferta = [w for w in po if not item_name.palavra_bate(w, pn)]
    so_nome = [w for w in pn if not item_name.palavra_bate(w, po)]
    return len(so_nome) >= 2 and len(so_oferta) >= 1


def comparar_precos(ent, nomes, o, loja):
    """Os preços das outras lojas para o produto da oferta, do mais barato para o mais caro (no máximo 6, um por loja).
    "equivale" é o preço no tamanho da oferta (outro tamanho vale pelo preço por quilo, litro ou unidade); medidas
    diferentes (quilo e litro) ficam de fora. A loja da própria oferta não entra."""
    tam = tamanho_da_oferta(o)
    base = ent.get("base") or {}
    links = ent.get("links") or {}
    propria = {text.norm(loja), str(o.get("rede") or "")[5:]}
    cands = [(rid, v, (base.get("quantidade"), base.get("unidade")) if base else None, links.get(rid)) for rid, v in (ent.get("precos") or {}).items()]
    cands += [(t.get("rede"), t, (t.get("quantidade"), base.get("unidade")), t.get("fonte"))
              for t in ent.get("tamanhos") or [] if isinstance(t, dict) and base and t.get("rede")]
    melhor = {}
    for rid, v, med, link in cands:
        nome = nomes.get(rid) or rid[5:]
        total = money.valor_total(v)
        if not total or text.norm(nome) in propria or rid[5:] in propria:
            continue
        if isinstance(v, dict) and v.get("obs") and outro_produto(o.get("produto"), v["obs"]):
            continue  # o que a loja tem é outro produto (outro tipo ou outra versão), não este
        equiv = total
        if tam and med and med[0] and med[1]:
            if med[1] != tam[1]:
                continue
            equiv = round(total / med[0] * tam[0], 2)
        p = {"loja": nome, "preco": total, "equivale": equiv}
        if med and med[0] and med[1] and not (tam and money.mesmo_tamanho(med[0], tam[0])):
            p.update(quantidade=med[0], unidade=med[1])
        if isinstance(v, dict) and v.get("carrinho"):
            p["carrinho"] = True
        if str(rid).startswith("onli-"):
            p["online"] = True  # A que não é do bairro: o toque mostra a nota do Reclame Aqui
        if isinstance(v, dict) and text.texto(v.get("obs"), 60):
            p["obs"] = text.texto(v.get("obs"), 60)
        if text.url_ok(link):
            p["fonte"] = link
        k = text.norm(nome)
        if k not in melhor or equiv < melhor[k]["equivale"]:
            melhor[k] = p
    return sorted(melhor.values(), key=lambda p: p["equivale"])[:6]


def comparacoes():
    d = data_files.ler_json(COMPARACOES, {}) or {}
    return d if isinstance(d, dict) else {}


def guarda_comparacao(oid, dado):
    todas = comparacoes()
    todas.pop(oid, None)
    todas[oid] = dado
    recentes = sorted(todas.items(), key=lambda kv: str((kv[1] or {}).get("em") or ""))[-MAX_COMPARACOES:]
    data_files.gravar_json(COMPARACOES, dict(recentes))


def comparar_oferta(oid):
    cfg = config.config_cru()
    usage._uso_local.chamadas = 0
    minha = state.BUSCA.get("vez")
    state.BUSCA.update({"rodando": True, "erro": None, "avisos": [], "atual": 1, "total": 1, "chamadas_ia": None, "etapa": None})
    silent_stores.zera_consulta()
    try:
        if not cfg.get("cep"):
            raise settings.ErroBusca("Salve o CEP em Configurações › Casa antes de buscar.")
        cat_id, o, loja = acha_oferta(oid)
        if not o:
            raise settings.ErroBusca(OFERTA_SUMIU)
        termo = termo_da_oferta(o["produto"])
        state.BUSCA["etapa"] = "o preço de " + termo.lower()
        ativas = [c for c in (cfg.get("categorias") or list(settings.CATEGORIAS)) if c in settings.CATEGORIAS]
        # a oferta de uma loja do bairro: as lojas do mesmo tipo e o online; a do online: todas
        cats = [c for c in ativas if c in (cat_id, "online")] if cat_id in ativas and cat_id != "online" else ativas
        cfg_c = dict(cfg, lista=[{"produto": termo}])
        resultado, _, _ = without_ai.busca_scripts(cfg_c, cats, [termo], ler_folhetos=False)

        def precos_de(res):
            nomes = {r["id"]: r["nome"] for c, _ in res for r in c.get("redes") or [] if isinstance(r, dict) and r.get("id")}
            ent = results.juntar_categorias([p for _, p in res]).get(termo)
            return comparar_precos(ent, nomes, o, loja) if ent else []

        precos, erro_ia = precos_de(resultado), None
        if len(precos) < 2 and options.ia_ligada(cfg):
            try:
                resultado = focused.busca_focada(cfg_c, [termo], cats) + resultado  # o site da loja por último: vale mais
                precos = precos_de(resultado)
            except settings.ErroBusca as e:
                erro_ia = queue._depois_do_e(e)
                settings.log(f"comparar {termo}: a IA falhou ({e}); ficam os preços dos sites")
        total = round(money.numero(o["preco_oferta"]) + (money.frete_ok(o.get("frete")) or 0), 2)
        guarda_comparacao(oid, {"em": dates.agora(), "produto": termo, "preco": total, "precos": precos})
        # O preço de um site com menos de 6 meses fica na lista, mas nunca é o menor
        site_age.perguntar_sites([site_age.site_do_link(p.get("fonte")) for p in precos if p.get("online")], len(precos))
        novos = site_age._os_novos()
        oferta_nova = results.cat_da_rede(o.get("rede")) == "online" and site_age.site_do_link(o.get("fonte")) in novos
        baratos = [p for p in precos if p["equivale"] < total - 0.005 and not (p.get("online") and site_age.site_do_link(p.get("fonte")) in novos)]
        # Sem preço nas outras lojas, nenhum aviso; só a falha da IA, que é um erro
        if baratos:
            aviso = f"{termo}: mais barato em {baratos[0]['loja']}."
        elif precos and oferta_nova:
            aviso = None
        elif precos:
            aviso = f"{termo}: a oferta é o menor preço."
        else:
            aviso = f"{termo}: {erro_ia}" if erro_ia else None
        state.BUSCA["avisos"] = [aviso] if aviso else []
        state.BUSCA["chamadas_ia"] = usage._uso_local.chamadas
        settings.log(f"comparar {termo}: {len(precos)} preço(s) em outras lojas, {len(baratos)} mais barato(s), {usage._uso_local.chamadas} chamada(s) de IA")
    except settings.ErroBusca as e:
        state.BUSCA["erro"] = str(e)
        settings.log(f"comparar falhou: {e}")
    except Exception as e:  # noqa: BLE001
        state.BUSCA["erro"] = settings.com_motivo(settings.BUSCA_FALHOU, e)
    finally:
        try:
            vocabulary.grava_vocab()
        except OSError:
            pass
        queue._solta(minha)
