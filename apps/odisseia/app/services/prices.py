"""O menor preço dos jogos que a casa quer."""
import threading
from datetime import datetime

from ai import ai_odisseia as IA
from integrations import game_stores as LJ
from integrations import game_prices as PR
from services import title_rules as R
from data import store
from services import covers
from services import news
from services import releases
from services import stores
import settings

# ---------------------------------------------------------------- o menor preço (IsThereAnyDeal; sem a chave, CheapShark)

def salvar_itad(corpo):
    chave = "".join(str(corpo.get("chave") or "").split())
    with stores.LOJAS_TRAVA:
        ss = stores.lojas_sessoes()
        if not chave:
            ss.pop("itad", None)
        else:
            if not PR.ITAD_CHAVE_RE.match(chave):
                raise ValueError("A chave do IsThereAnyDeal tem só letras e números. Copie de novo.")
            ss["itad"] = {"chave": chave}
        stores._gravar_json(stores.LOJAS_ARQ, ss)
        p = stores.precos_ler()
        p.update(erro="", tipo="")
        stores._gravar_json(stores.PRECOS_ARQ, p)
    return stores.estado_lojas()["itad"]


def precos_alvos(d, b=None):
    """Os jogos dos preços: os de Quero jogar (sem os que a casa já tem numa loja nem os Jogando) e a lista de desejos da
    Steam. O número da Steam, quando a biblioteca ou a lista de desejos dizem."""
    b = b or stores.bib_ler()
    lig = R.lojas_ligadas(d)
    tem, appid = set(), {}
    for loja in lig:
        x = b["lojas"].get(loja) or {}
        for j in x.get("jogos") or []:
            tem.add(PR.norm(j["nome"]))
            if j.get("appid"):
                appid[PR.norm(j["nome"])] = j["appid"]
        for w in x.get("desejos") or []:
            if w.get("appid"):
                appid[PR.norm(w["nome"])] = w["appid"]
    out, vistos = [], set()
    for t in R.visiveis(d):
        n = PR.norm(t["nome"])
        if t["tipo"] == "jogo" and t["situacao"] == "quero" and not t.get("jogando") and n not in tem and n not in vistos:
            vistos.add(n)
            out.append({"k": t["id"], "nome": t["nome"], "appid": appid.get(n) or appid.get(PR.norm(t.get("original")))})
    if "steam" in lig:
        for w in (b["lojas"].get("steam") or {}).get("desejos") or []:
            n = PR.norm(w["nome"])
            if n not in vistos and n not in tem and not w.get("gratis"):  # O desejo que a casa já tem em outra loja fica de fora
                vistos.add(n)
                out.append({"k": "d:" + n, "nome": w["nome"], "appid": w.get("appid")})
    return out[:stores.PRECOS_MAX]


def precos_estado(d=None):
    d = d or store.ler()
    p = stores.precos_ler()
    pre, gra = R.precos_ligados(d), R.gratis_ligado(d)
    nomes = {a["k"]: a["nome"] for a in precos_alvos(d)} if pre else {}
    jogos = {k: dict(v, promo=PR.em_promocao(v), nome=nomes[k]) for k, v in p["jogos"].items() if k in nomes}
    g = p["gratis"]
    return {"precos": pre, "gratis_ligado": gra, "jogos": jogos, "alvos": list(nomes), "ultima": p["ultima"] if pre else {}, "erro": str(p.get("erro") or "") if pre else "",
            "ativo": stores.PRECOS_JOB["ativo"], "fonte": "itad" if stores.itad_chave() else "cheapshark",
            "gratis": {"itens": g.get("itens") or [], "em": g.get("em", ""), "erro": g.get("erro", "")} if gra else {"itens": []}}


def precos_conferir(auto=False):
    """Os preços de agora e o menor de todos dos jogos que a casa quer; os que entraram em promoção (com desconto e até 10%
    acima do menor de todos) vão no aviso da conferência sozinha, uma vez por queda."""
    d = store.ler()
    if not R.precos_ligados(d):
        return []
    with stores.LOJAS_TRAVA:
        p = stores.precos_ler()
    alvos = precos_alvos(d)
    agora, chave = settings.agora_iso(), stores.itad_chave()
    try:
        if chave:
            novos = PR.itad_precos(chave, PR.itad_ids(chave, alvos, p["itad"]), agora)
        else:
            if not p.get("cs_lojas") or not str(p.get("cs_lojas_em") or "").startswith(agora[:7]):
                p["cs_lojas"], p["cs_lojas_em"] = PR.cs_lojas(), agora
            novos = PR.cs_precos(PR.cs_ids(alvos, p["cs"]), p["cs_lojas"], agora)
    except LJ.ErroLoja as e:
        msg = "A chave do IsThereAnyDeal não vale mais. Ponha de novo." if e.tipo == "sessao" else str(e)
        with stores.LOJAS_TRAVA:
            p2 = stores.precos_ler()
            p2.update(erro=msg, tipo=e.tipo, itad=p["itad"], cs=p["cs"])
            stores._gravar_json(stores.PRECOS_ARQ, p2)
        settings.log("Preços:", msg)
        return []
    validos = {a["k"]: a["nome"] for a in alvos}
    entraram = []
    with stores.LOJAS_TRAVA:
        p2 = stores.precos_ler()
        jogos = {k: v for k, v in {**p2["jogos"], **novos}.items() if k in validos}
        for k, pr in jogos.items():
            if PR.em_promocao(pr):
                v = pr["atual"]["valor"]
                if k not in p2["avisados"] or v < p2["avisados"][k] - 0.005:
                    entraram.append((validos[k], pr))
                    p2["avisados"][k] = v
            else:
                p2["avisados"].pop(k, None)
        p2.update(jogos=jogos, itad=dict(list(p["itad"].items())[-2000:]), cs=dict(list(p["cs"].items())[-2000:]), erro="", tipo="",
                  cs_lojas=p.get("cs_lojas") or {}, cs_lojas_em=p.get("cs_lojas_em", ""),
                  ultima={"at": agora, "jogos": len(alvos), "promo": sum(1 for v in jogos.values() if PR.em_promocao(v))})
        stores._gravar_json(stores.PRECOS_ARQ, p2)
    if auto and entraram:
        avisar_para("pre_para", "pre_aviso", PR.aviso_promocao(entraram), "odisseia-promocao", "/biblioteca", "Promoções dos jogos")
    return entraram


def precos_comecar():
    with stores.LOJAS_TRAVA:
        if stores.PRECOS_JOB["ativo"]:
            return precos_estado()
        stores.PRECOS_JOB["ativo"] = True
    threading.Thread(target=precos_seguro, daemon=True).start()
    return precos_estado()


def precos_seguro(auto=False):
    try:
        precos_conferir(auto)
    except Exception as e:  # noqa: BLE001
        settings.log("Preços:", e)
    finally:
        stores.PRECOS_JOB["ativo"] = False


def gratis_atualizar():
    """Os grátis de agora na Epic; os que apareceram depois da primeira olhada vão no aviso (com o Avisar ligado)."""
    if not R.gratis_ligado(store.ler()):
        return []
    try:
        itens = PR.epic_gratis(datetime.fromisoformat(settings.agora_iso()).astimezone())
    except LJ.ErroLoja as e:
        with stores.LOJAS_TRAVA:
            p = stores.precos_ler()
            p["gratis"].update(erro=str(e), tipo=e.tipo, tentativa=settings.agora_iso())
            stores._gravar_json(stores.PRECOS_ARQ, p)
        settings.log("Grátis na Epic:", e)
        return []
    with stores.LOJAS_TRAVA:
        p = stores.precos_ler()
        g = p["gratis"]
        primeira = not isinstance(g.get("vistos"), list)
        vistos = set(g.get("vistos") or [])
        novos = [x for x in itens if x["id"] not in vistos]
        g.update(itens=itens, em=settings.agora_iso(), erro="", tipo="", vistos=list(dict.fromkeys([*(g.get("vistos") or []), *(x["id"] for x in itens)]))[-200:])
        stores._gravar_json(stores.PRECOS_ARQ, p)
    if novos and not primeira:
        avisar_para("gra_para", "gra_aviso", PR.aviso_gratis(novos), "odisseia-gratis", "/", "Grátis na Epic")
    return novos


def avisar_para(chave_para, chave_aviso, texto, tag, caminho, canal, para=None, teste=False):
    """O aviso no celular de quem recebe (Quem recebe do Menor preço ou do Grátis na Epic); devolve quantos celulares."""
    a = store.ler()["ajustes"]
    if not teste and not a.get(chave_aviso):
        return 0
    para = para if para is not None else a.get(chave_para) or []
    if not texto or not para:
        return 0
    try:
        ps = {p["id"]: p for p in news.AVISOS.pessoas()}
    except (*covers.ERROS, IA.ErroIA, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    alvos = list(dict.fromkeys(c for pid in para for c in (ps.get(pid) or {}).get("celulares", [])))
    return news.AVISOS.enviar(alvos, texto, tag, caminho=caminho, canal=canal) if alvos else 0


def avisos_precisa(d):
    """Quem recebe: com as Novidades dos jogos, o Menor preço, o Grátis na Epic, o aviso do que sai ou o dos streamings ligados."""
    if R.precos_ligados(d) or R.gratis_ligado(d) or d["ajustes"]["sai_aviso"] or d["ajustes"]["ser_aviso"] or d["ajustes"]["ser_saida"]:
        return
    news.nov_precisa(d)


def precos_testar(qual, usuario):
    """Testar no meu celular: o aviso de exemplo do Menor preço (pre) ou do Grátis na Epic (gra)."""
    d = store.ler()
    if not (R.precos_ligados(d) if qual == "pre" else R.gratis_ligado(d)):
        raise ValueError("Ligue primeiro em Configurações › Integrações.")
    eu_ = releases.eu_com_celular(usuario)
    texto = (PR.aviso_promocao([("Jogo de exemplo", {"atual": {"valor": 9.9, "moeda": "BRL", "loja": "Loja de exemplo", "corte": 80}, "menor": {"valor": 9.9, "moeda": "BRL"}})])
             if qual == "pre" else PR.aviso_gratis([{"nome": "Jogo de exemplo", "ate": settings.agora_iso()[:16]}]))
    n = avisar_para(qual + "_para", qual + "_aviso", texto, "odisseia-teste", "/", "Promoções dos jogos" if qual == "pre" else "Grátis na Epic", [eu_["id"]], teste=True)
    if not n:
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"celulares": n}
