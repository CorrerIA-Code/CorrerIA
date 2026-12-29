"""As lojas de jogos: conectar, ler a biblioteca, os grátis e o Kindle."""
import json
import os
import threading
import time
from datetime import datetime, timedelta

from services import game_library as BIB
from integrations import kindle_accounts
from integrations import game_stores as LJ
from services import game_news as NV
from integrations import game_prices as PR
from services import title_rules as R
from data import store
from integrations import catalogs
from integrations import home_assistant
from services import free_games
from services import news
from services import prices
from services import search
from services import titles
import settings
from shared import safe_files

# As bibliotecas das lojas, o menor preço e o Grátis na Epic. Cada loja tem a sua chave em Integrações, desligada de início: desligada, nada
# dela sai daqui. A senha nunca fica: só a sessão (ou a chave), em /data/lojas.json (600), e a tela só vê o fim (••••1234). Os jogos ficam
# na Biblioteca (no banco): nada entra sozinho na lista da casa.
LOJAS_ARQ = os.path.join(settings.DATA_DIR, "lojas.json")
PRECOS_ARQ = os.path.join(settings.DATA_DIR, "precos.json")
LOJAS_TRAVA = threading.RLock()
LOJAS_JOB = {}  # loja → True enquanto atualiza; "de novo" quando a pessoa a conectou outra vez nesse meio tempo
PRECOS_JOB = {"ativo": False}
LOJAS_TICK = max(1, int(os.environ.get("ODISSEIA_LOJAS_TICK") or 600))  # de quanto em quanto tempo o laço olha (s)
LOJA_CADA = timedelta(hours=20)    # a biblioteca de cada loja, uma vez por dia
GRATIS_CADA = timedelta(hours=6)   # o Grátis na Epic, de 6 em 6 horas
PRECOS_MAX = 200                   # jogos por conferência de preços


def _ler_json(arq):
    try:
        with open(arq, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    return d if isinstance(d, dict) else {}


def _gravar_json(arq, d):
    safe_files.gravar(arq, json.dumps(d, ensure_ascii=False, separators=(",", ":")), 0o600)


def lojas_sessoes():
    """{loja: sessão} e {"itad": {"chave"}}: só aqui, nunca na tela nem no Registro."""
    return _ler_json(LOJAS_ARQ)


def bib_ler():
    try:
        b = store.BANCO.ler("biblioteca")
    except (OSError, ValueError):
        b = {}
    if not isinstance(b.get("lojas"), dict):
        b["lojas"] = {}
    return b


def precos_ler():
    p = _ler_json(PRECOS_ARQ)
    for k in ("jogos", "itad", "cs", "avisados", "gratis", "ultima"):
        if not isinstance(p.get(k), dict):
            p[k] = {}
    return p


def _quando_iso(v):
    try:
        return datetime.fromisoformat(str(v))
    except ValueError:
        return None


def itad_chave():
    return str((lojas_sessoes().get("itad") or {}).get("chave") or "")


def estado_lojas(d=None):
    """O que a tela vê das lojas (sem chave nem sessão: o fim, a conta, quantos jogos, quando e o erro de cada uma)."""
    d = d or store.ler()
    ss, b = lojas_sessoes(), bib_ler()
    out = []
    for loja in R.LOJAS:
        s, x = ss.get(loja) or {}, b["lojas"].get(loja) or {}
        out.append({"id": loja, "nome": LJ.NOMES[loja], "ligada": R.loja_ligada(d, loja), "conectada": s.get("ok") is True,
                    "conta": str(s.get("conta") or ""), "fim": str(s.get("fim") or ""), "jogos": len(x.get("jogos") or []),
                    "desejos": len(x.get("desejos") or []), "em": str(x.get("em") or ""), "erro": str(x.get("erro") or ""),
                    "tipo": str(x.get("tipo") or ""), "atualizando": bool(LOJAS_JOB.get(loja))})
    k = itad_chave()
    return {"lojas": out, "itad": {"chave": bool(k), "fim": LJ.fim(k)}}


def loja_conferir(loja, d=None):
    if loja not in R.LOJAS:
        raise ValueError("Loja desconhecida.")
    if not R.loja_ligada(d or store.ler(), loja):
        raise ValueError(f"{LJ.NOMES[loja]}: ligue em Configurações › Integrações.")


def loja_conectar(corpo):
    """Conecta uma loja com o que a pessoa colou (a chave, o código ou o endereço final; na Ubisoft, a senha só neste
    pedido). O que foi colado nunca vai para o Registro nem volta para a tela."""
    loja = str(corpo.get("loja") or "")
    loja_conferir(loja)
    campos = corpo.get("campos") if isinstance(corpo.get("campos"), dict) else {}
    with LOJAS_TRAVA:
        pend = (lojas_sessoes().get(loja) or {}).get("pendente")
    try:
        s = LJ.LOJAS[loja]["conectar"](dict(campos, _pendente=pend if isinstance(pend, dict) else {}))
    except LJ.ErroLoja as e:
        if isinstance(getattr(e, "pendente", None), dict):  # A Ubisoft pede o código de 2 etapas (o bilhete fica até lá)
            with LOJAS_TRAVA:
                ss = lojas_sessoes()
                ss[loja] = dict(ss.get(loja) or {}, pendente=e.pendente)
                _gravar_json(LOJAS_ARQ, ss)
        raise ValueError(str(e)) from None
    with LOJAS_TRAVA:
        ss = lojas_sessoes()
        ss[loja] = dict(s, ok=True, **({"em": settings.agora_iso()} if LJ.LOJAS[loja].get("colada") else {}))  # O dia da lista é o de quando a pessoa colou
        _gravar_json(LOJAS_ARQ, ss)
        b = bib_ler()
        b["lojas"][loja] = dict(b["lojas"].get(loja) or {}, erro="", tipo="")
        store.BANCO.gravar("biblioteca", b)
        if LOJAS_JOB.get(loja):  # ela estava sendo lida com a entrada anterior: o que vier não vale, e lê de novo
            LOJAS_JOB[loja] = "de novo"
    settings.log(f"{LJ.NOMES[loja]}: conectada.")
    loja_atualizar(loja)
    return estado_lojas()


def loja_entrar(loja):
    """O endereço da página da loja onde a pessoa entra (na Amazon, com a chave nova deste aparelho, que fica guardada)."""
    loja_conferir(loja)
    try:
        url, pend = LJ.url_entrar(loja)
    except LJ.ErroLoja as e:
        raise ValueError(str(e)) from None
    if pend:
        with LOJAS_TRAVA:
            ss = lojas_sessoes()
            ss[loja] = dict(ss.get(loja) or {}, pendente=pend)
            _gravar_json(LOJAS_ARQ, ss)
    return {"url": url}


def loja_desconectar(loja):
    """Esquece a sessão e os jogos dessa loja (os títulos da lista ficam)."""
    if loja not in R.LOJAS:
        raise ValueError("Loja desconhecida.")
    with LOJAS_TRAVA:
        ss = lojas_sessoes()
        ss.pop(loja, None)
        _gravar_json(LOJAS_ARQ, ss)
        b = bib_ler()
        b["lojas"].pop(loja, None)
        store.BANCO.gravar("biblioteca", b)
    return estado_lojas()


def loja_atualizar(loja):
    """Lê a biblioteca da loja numa thread (a tela pergunta de 2 em 2 s); False se já está lendo."""
    with LOJAS_TRAVA:
        if LOJAS_JOB.get(loja):
            return False
        LOJAS_JOB[loja] = True
    threading.Thread(target=loja_sinc_seguro, args=(loja,), daemon=True).start()
    return True


def loja_sinc_seguro(loja):
    while True:
        try:
            loja_sinc(loja)
        except Exception as e:  # noqa: BLE001 (a thread nunca cai sem dizer)
            settings.log(f"{LJ.NOMES.get(loja, loja)}:", e)
        with LOJAS_TRAVA:
            if LOJAS_JOB.get(loja) != "de novo":
                LOJAS_JOB.pop(loja, None)
                return
            LOJAS_JOB[loja] = True


def loja_sinc(loja):
    """Uma volta na loja: os jogos e a lista de desejos. A sessão que acabou é esquecida (a tela pede para entrar de novo);
    a loja que mudou o acesso fica com o aviso, e as outras continuam."""
    d = store.ler()
    s = lojas_sessoes().get(loja) or {}
    if not R.loja_ligada(d, loja) or s.get("ok") is not True:
        return
    antes = bib_ler()["lojas"].get(loja) or {}
    try:
        jogos, desejos, s2, cache = LJ.LOJAS[loja]["sinc"](dict(s), dict(antes.get("cache") or {}))
    except LJ.ErroLoja as e:
        with LOJAS_TRAVA:
            if LOJAS_JOB.get(loja) == "de novo":
                return
            b = bib_ler()
            b["lojas"][loja] = dict(b["lojas"].get(loja) or {}, erro=str(e), tipo=e.tipo, tentativa=settings.agora_iso())
            store.BANCO.gravar("biblioteca", b)
            ss = lojas_sessoes()
            if e.tipo == "sessao":
                ss[loja] = {"conta": str((ss.get(loja) or {}).get("conta") or ""), "ok": False}
                _gravar_json(LOJAS_ARQ, ss)
            elif isinstance(getattr(e, "sessao_nova", None), dict) and (ss.get(loja) or {}).get("ok") is True:
                ss[loja] = dict(e.sessao_nova, ok=True)  # A sessão renovada antes do erro fica (o refresh velho não vale mais)
                _gravar_json(LOJAS_ARQ, ss)
        settings.log(f"{LJ.NOMES[loja]}: {e}")
        return
    with LOJAS_TRAVA:
        ss = lojas_sessoes()
        if (ss.get(loja) or {}).get("ok") is not True or LOJAS_JOB.get(loja) == "de novo":  # desconectou ou entrou de novo enquanto lia: nada fica
            return
        ss[loja] = dict(s2, ok=True)
        _gravar_json(LOJAS_ARQ, ss)
        b = bib_ler()
        b["lojas"][loja] = {"jogos": jogos, "desejos": desejos, "cache": cache, "em": s2.get("em") or settings.agora_iso(), "erro": "", "tipo": ""}
        store.BANCO.gravar("biblioteca", b)
    settings.log(f"{LJ.NOMES[loja]}: {len(jogos)} jogos.")


def biblioteca_estado(d=None):
    """A Biblioteca: os jogos das lojas ligadas, um por jogo, e a lista de desejos da Steam (cada um com o que já está na
    lista da casa)."""
    d = d or store.ler()
    b, lig = bib_ler(), R.lojas_ligadas(d)
    vis = R.visiveis(d)
    jogos = BIB.juntar({k: (b["lojas"].get(k) or {}).get("jogos") or [] for k in lig}, vis)
    lista = BIB.na_lista(vis)
    desejos = []
    if "steam" in lig:
        for w in (b["lojas"].get("steam") or {}).get("desejos") or []:
            t = lista.get(PR.norm(w["nome"]))
            desejos.append({"k": "d:" + PR.norm(w["nome"]), "nome": w["nome"], "appid": w.get("appid"), "preco": w.get("preco"),
                            "gratis": w.get("gratis") is True, "tid": t["id"] if t else "", "sit": BIB.situacao(t)})
    return {"jogos": jogos, "desejos": desejos, **estado_lojas(d)}


_JOGADO = {"chave": None, "min": {}}


def bib_jogado(d):
    """{id do título: minutos jogados nas lojas ligadas}, para a ficha dizer quanto falta. Refeito só quando a lista ou a biblioteca
    mudam."""
    lig = R.lojas_ligadas(d)
    if not lig:
        return {}
    em = store.BANCO.vez("biblioteca")
    if not em:
        return {}
    chave = (d["rev"], em, tuple(lig))
    if _JOGADO["chave"] != chave:
        b = bib_ler()
        js = BIB.juntar({k: (b["lojas"].get(k) or {}).get("jogos") or [] for k in lig}, R.visiveis(d))
        _JOGADO.update(chave=chave, min={j["tid"]: j["min"] for j in js if j["tid"] and j["min"]})
    return _JOGADO["min"]


def bib_mover(corpo, usuario=""):
    """Põe um jogo da Biblioteca na lista: em Quero jogar, Jogando ou Jogado. Já na lista: só muda. Fora dela: o jogo do
    IGDB com o mesmo nome (sem ele, a pessoa procura pelo Adicionar)."""
    k, para = str(corpo.get("k") or ""), corpo.get("para")
    if para not in ("quero", "jogando", "visto"):
        raise ValueError("para: quero, jogando ou visto.")
    d = store.ler()
    if para == "visto" and not R.guarda_concluidos(d):
        raise ValueError(search.SEM_HISTORICO)
    bib = biblioteca_estado(d)
    e = next((x for x in bib["jogos"] + bib["desejos"] if x["k"] == k), None)
    if not e:
        raise ValueError("Esse jogo não está mais na Biblioteca.")
    campos = {"situacao": "visto"} if para == "visto" else {"situacao": "quero", "jogando": para == "jogando"}
    if not e["tid"]:
        if not catalogs.conta_igdb()[0]:
            raise ValueError("Para pôr jogos na lista, ponha a conta do IGDB em Configurações › Integrações.")
        alvo = PR.norm(e["nome"])
        rs = [r for r in search.buscar(e["nome"], "jogo") if r.get("tipo") == "jogo"]
        r = next((r for r in rs if alvo in (PR.norm(r.get("nome")), PR.norm(r.get("original")))), None) or (rs[0] if len(rs) == 1 else None)
        if not r:
            raise ValueError(f"Não achei «{e['nome']}» no IGDB. Procure pelo Adicionar.")
        e["tid"] = titles.adicionar({"tipo": "jogo", "igdb": r["igdb"], "situacao": "visto" if para == "visto" else "quero"}, home_assistant.eu(usuario))["titulo"]["id"]
    return titles.mudar_titulo({"acao": "mudar", "id": e["tid"], "campos": campos})


def lojas_volta(agora=None):
    """O laço: cada loja ligada e conectada, uma vez por dia; o Grátis na Epic de 6 em 6 horas; os preços no Conferir a
    cada (a partir do Horário), como as Novidades. O que está desligado não sai daqui."""
    d = store.ler()
    agora = agora or news.nov_agora()
    b, ss = bib_ler(), lojas_sessoes()
    for loja in R.lojas_ligadas(d):
        x = b["lojas"].get(loja) or {}
        if x.get("em") and LJ.LOJAS[loja].get("colada"):  # A Battle.net só muda quando a pessoa cola a lista de novo
            continue
        ult = max(str(x.get("em") or ""), str(x.get("tentativa") or ""))
        if (ss.get(loja) or {}).get("ok") is True and (not ult or agora - (_quando_iso(ult) or datetime.min) >= LOJA_CADA):
            loja_atualizar(loja)
    if R.gratis_ligado(d):
        g = precos_ler()["gratis"]
        ult = max(str(g.get("em") or ""), str(g.get("tentativa") or ""))
        if not ult or agora - (_quando_iso(ult) or datetime.min) >= GRATIS_CADA:
            prices.gratis_atualizar()
    if free_games.is_due(agora, d):
        free_games.refresh()
    if R.precos_ligados(d) and not PRECOS_JOB["ativo"]:
        p = precos_ler()
        if NV.devido({"nov_cada": d["ajustes"]["pre_cada"], "nov_hora": d["ajustes"]["pre_hora"]}, {"ultima": p["ultima"], "tentativa": p.get("tentativa")}, agora):
            with LOJAS_TRAVA:
                p = precos_ler()
                p["tentativa"] = agora.isoformat(timespec="seconds")
                _gravar_json(PRECOS_ARQ, p)
                PRECOS_JOB["ativo"] = True
            prices.precos_seguro(auto=True)


# A página do livro em Lendo segue o Kindle de quem está lendo
def kindle_livros(pid):
    """Os livros em Quero ler e em Lendo que são dessa pessoa (ou de ninguém marcado)."""
    d = store.ler()
    return [{k: t.get(k) for k in ("id", "nome", "autores", "paginas", "pagina")} for t in d["titulos"]
            if t["tipo"] == "livro" and t["situacao"] == "quero" and (not t["quem"] or pid in t["quem"])] if "livro" in R.tipos_ligados(d) else []


def kindle_mover(tid, pagina, _pid):
    titles.mudar_titulo({"acao": "mudar", "id": tid, "campos": {"pagina": pagina}})


KINDLE = kindle_accounts.KindleCasa(os.path.join(settings.DATA_DIR, "kindle.json"), kindle_livros, kindle_mover, settings.log)


def laco_lojas():
    while True:
        time.sleep(LOJAS_TICK)
        for nome, volta in (("Lojas:", lojas_volta), ("Kindle:", KINDLE.volta)):
            try:
                volta()
            except Exception as e:  # noqa: BLE001 (o laço nunca para)
                settings.log(nome, e)


def precos_texto(a):
    """A ferramenta precos: o menor preço dos jogos que a casa quer (os em promoção primeiro) e o Grátis na Epic."""
    d = store.ler()
    st = prices.precos_estado(d)
    nomes = {k: v["nome"] for k, v in st["jogos"].items()}
    alvo = PR.norm(a.get("jogo"))
    linhas = []
    if st["precos"]:
        itens = sorted(((nomes[k], v) for k, v in st["jogos"].items() if k in nomes and (not alvo or alvo in PR.norm(nomes[k]))),
                       key=lambda x: (not x[1]["promo"], x[0].lower()))
        fonte = "IsThereAnyDeal, no Brasil" if st["fonte"] == "itad" else "CheapShark, em dólar"
        linhas.append(f"Menor preço ({fonte}" + (f"; conferido em {st['ultima']['at'][:10]}" if st["ultima"].get("at") else "; ainda não conferido") + "):")
        linhas += [f"- {n}: {PR.preco_txt(v)}" + (" — EM PROMOÇÃO" if v["promo"] else "") for n, v in itens[:40]] or ["- nenhum jogo" + (f" com «{a['jogo']}»" if alvo else "") + " com preço ainda."]
        if st["erro"]:
            linhas.append(f"Erro na última conferência: {st['erro']}")
    if st["gratis_ligado"]:
        g = st["gratis"]["itens"]
        linhas.append("Grátis na Epic agora: " + ("; ".join(f"{x['nome']} ({PR.ate_txt(x['ate'])})" for x in g) if g else "nenhum no momento."))
    return "\n".join(linhas + free_games.text(d))


def biblioteca_texto(a):
    d = store.ler()
    b = biblioteca_estado(d)
    return BIB.texto(b["jogos"], b["lojas"], a.get("busca") or "", a.get("loja") or "")
