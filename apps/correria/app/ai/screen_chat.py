"""A Conversa da tela."""
import json
import re
import secrets
import time
from shared import uma_vez
from datetime import datetime, timedelta

from integrations import apps
from integrations import casa
from services import dados as copias
from services import golpe
from integrations import relogio
from services import rondas
from integrations import whatsapp
from ai import answer, app_tools
import context
from data import store
from integrations import home_assistant
from services import config, messages, round_steps, scam_check
import settings

# ---------------------------------------------------------------- a conversa na tela (Conversar com a IA)
# A mesma ponte do WhatsApp, pela tela do CorrerIA: a pergunta (ou a foto, o PDF) vai para o app do assunto, com a
# conversa de quem está usando a tela (o login do Home Assistant). Fica guardada (as últimas 40 mensagens).
MAX_TELA = 40
MAX_ANEXO = 15 * 1024 * 1024


def pessoa_da_tela(cab):
    """Quem está na tela, pelo login do Home Assistant (o painel manda X-Remote-User-*): a pessoa ligada a ele."""
    uid = str(cab.get("X-Remote-User-Id") or "")
    nome = str(cab.get("X-Remote-User-Display-Name") or cab.get("X-Remote-User-Name") or "")
    p = next((x for x in home_assistant.pessoas_ha() if uid and x.get("usuario") == uid), None)
    return ({"id": p["id"], "nome": p["nome"]} if p else {"id": "", "nome": nome or "Você"}), uid or "_"


def ola_da_tela(cab):
    """O primeiro nome de quem está na tela, para o "Olá" do alto, como nos outros apps; "" sem o login (fica só o CorrerIA)."""
    p = pessoa_da_tela(cab)[0]
    nome = p["nome"] if p["id"] else str(cab.get("X-Remote-User-Display-Name") or cab.get("X-Remote-User-Name") or "")
    return (nome.split() or [""])[0]


MAX_CONVERSAS = 30  # as conversas guardadas de cada login (as mais velhas saem)


def _titulo(msgs):
    """O nome da conversa: a primeira pergunta (a primeira linha, até 60 letras), ou o arquivo mandado."""
    m = next((x for x in msgs if x.get("papel") == "eu"), None) or {}
    t = re.sub(r"\s+", " ", str(m.get("texto") or "").split("\n")[0]).strip()
    t = t or str(m.get("anexo") or "").strip() or "Conversa"
    return t if len(t) <= 60 else t[:59].rstrip() + "…"


def _limite_velhas():
    """Antes disso (ISO), a conversa está parada há mais dias que o escolhido; vazio: nunca apaga."""
    dias = config.ler_config()["apagar_dias"]
    return (datetime.now() - timedelta(days=dias)).isoformat(timespec="seconds") if dias else ""


def limpar_conversas_velhas():
    """Apaga as conversas da tela paradas há mais dias que o escolhido (Configurações › Opções › Conversas) e, no
    WhatsApp, as mensagens mais velhas que isso; devolve quantas conversas e mensagens saíram."""
    lim = _limite_velhas()
    if not lim:
        return 0
    with settings.TRAVA:
        c = store.ler_json(settings.CONVERSAS_ARQ)
        n = 0
        tela = c.get("tela") if isinstance(c.get("tela"), dict) else {}
        for k in list(tela):
            v = tela[k]
            if isinstance(v, dict) and isinstance(v.get("lista"), list):
                fica = [x for x in v["lista"] if not isinstance(x, dict) or str(x.get("atualizada") or "") >= lim]
                n += len(v["lista"]) - len(fica)
                v["lista"] = fica
                if v.get("atual") and not any(isinstance(x, dict) and x.get("id") == v["atual"] for x in fica):
                    v["atual"] = None
                if not fica:
                    del tela[k]
            elif isinstance(v, list) and not any(isinstance(m, dict) and str(m.get("em") or "") >= lim for m in v):
                n += 1
                del tela[k]
        zap = c.get("conversas") if isinstance(c.get("conversas"), dict) else {}
        for k in list(zap):
            msgs = zap[k] if isinstance(zap[k], list) else []
            fica = [m for m in msgs if isinstance(m, dict) and str(m.get("em") or "") >= lim]
            n += len(msgs) - len(fica)
            if fica:
                zap[k] = fica
            else:
                del zap[k]
        if n:
            c["tela"], c["conversas"] = tela, zap
            messages._gravar_conversas(c)
    if n:
        settings.log(f"Conversas velhas apagadas: {n}.")
    return n


def _tela_de(c, chave):
    """As conversas da tela de um login: {"atual": id ou None, "lista": [{id, titulo, criada, atualizada, mensagens}]}.
    Até a 0.5.0 era uma conversa só (uma lista de mensagens): vira a primeira da lista."""
    v = (c.get("tela") or {}).get(chave)
    if isinstance(v, list):
        msgs = [m for m in v if isinstance(m, dict)]
        if not msgs:
            return {"atual": None, "lista": []}
        cid = "c0"  # fixo: a migração dá o mesmo id a cada leitura, até gravar
        em = str(msgs[-1].get("em") or settings.agora_iso())
        return {"atual": cid, "lista": [{"id": cid, "titulo": _titulo(msgs), "criada": str(msgs[0].get("em") or em), "atualizada": em, "mensagens": msgs}]}
    if not isinstance(v, dict):
        return {"atual": None, "lista": []}
    lista = [x for x in v.get("lista") or [] if isinstance(x, dict) and x.get("id") and isinstance(x.get("mensagens"), list)]
    lim = _limite_velhas()  # As paradas há mais dias que o escolhido já não aparecem (e saem ao gravar)
    if lim:
        lista = [x for x in lista if str(x.get("atualizada") or "") >= lim]
    atual = v.get("atual") if any(x["id"] == v.get("atual") for x in lista) else None
    return {"atual": atual, "lista": lista}


def _mudar_tela(chave, mudar):
    """Lê as conversas do login, muda (mudar(t) recebe {"atual", "lista"}) e grava; devolve o que mudar devolveu."""
    with settings.TRAVA:
        c = store.ler_json(settings.CONVERSAS_ARQ)
        tela = c.get("tela") if isinstance(c.get("tela"), dict) else {}
        t = _tela_de(c, chave)
        r = mudar(t)
        t["lista"] = sorted(t["lista"], key=lambda x: str(x.get("atualizada") or ""), reverse=True)[:MAX_CONVERSAS]
        if t["atual"] and not any(x["id"] == t["atual"] for x in t["lista"]):
            t["atual"] = None
        if t["lista"]:
            tela[chave] = t
        else:
            tela.pop(chave, None)
        c["tela"] = tela
        messages._gravar_conversas(c)
        return r


def conversa_tela(chave):
    """A conversa aberta agora (as mensagens); nova, vazia."""
    t = _tela_de(store.ler_json(settings.CONVERSAS_ARQ), chave)
    return next((x["mensagens"] for x in t["lista"] if x["id"] == t["atual"]), [])


def conversa_aberta(chave):
    t = _tela_de(store.ler_json(settings.CONVERSAS_ARQ), chave)
    return t["atual"]


# A mensagem da IA entra na conversa com a marca `nova` (o _acrescentar_tela), que sai quando a tela da pessoa diz que a mostrou (o conversa_lida).
# As de antes desta versão não têm a marca: contam como lidas
def nao_lidas(chave, c=None):
    """{o id da conversa: quantas mensagens a pessoa não leu}, só as conversas que têm alguma."""
    lista = _tela_de(store.ler_json(settings.CONVERSAS_ARQ) if c is None else c, chave)["lista"]
    return {x["id"]: n for x in lista for n in [sum(1 for m in x["mensagens"] if isinstance(m, dict) and m.get("nova"))] if n}


def conversa_lida(chave, cid, quais):
    """A tela mostrou estas mensagens da conversa (`quais`: a marca de cada uma); a que chegou depois continua não lida."""
    quais = {q for q in quais if isinstance(q, str)} if isinstance(quais, list) else set()

    def mudar(t):
        for x in t["lista"]:
            for m in x["mensagens"] if x["id"] == cid else []:
                if isinstance(m, dict) and m.get("nova") in quais:
                    m.pop("nova")
    if quais and cid in nao_lidas(chave):  # sem nada novo nela, o arquivo não é gravado à toa
        _mudar_tela(chave, mudar)
    return {"nao_lidas": nao_lidas(chave)}


def _trecho(texto, q, antes=40, depois=80):
    """O pedaço do texto em volta do que foi procurado (q já sem acento nem maiúscula), com «…» onde corta; "" sem ele. Cada letra é dobrada sozinha,
    para o lugar achado valer no texto de verdade (com os acentos). As palavras em qualquer ordem («chave casa» acha «a chave da casa»): sem o
    texto inteiro, com todas elas, vale em volta da primeira."""
    t = " ".join(re.sub(r"[*_`]", "", str(texto or "")).split())
    dobradas = [casa.dobrar(ch) for ch in t]
    junto, onde = "", []
    for i, d in enumerate(dobradas):
        junto += d
        onde.extend([i] * len(d))
    k, tam = junto.find(q), len(q)
    if k < 0:
        partes = [(junto.find(p), len(p)) for p in q.split()]
        if not partes or min(partes)[0] < 0:
            return ""
        k, tam = min(partes)
    ini, fim = onde[k], onde[min(k + tam, len(onde)) - 1] + 1
    a, b = max(0, ini - antes), min(len(t), fim + depois)
    if a:
        a = t.find(" ", a) + 1 if 0 < t.find(" ", a) < ini else a
    if b < len(t):
        b = t.rfind(" ", fim, b) if t.rfind(" ", fim, b) > fim else b
    return ("…" if a else "") + t[a:b].strip() + ("…" if b < len(t) else "")


def conversas_tela(chave, busca=""):
    """A lista para a tela: [{id, titulo, atualizada, mensagens: quantas, aberta}], a mais recente primeiro. Com a busca, só as conversas com o texto
    no nome ou numa mensagem, sem acento nem maiúscula e com as palavras em qualquer ordem, e o `trecho` da mensagem achada (a mais recente)."""
    t = _tela_de(store.ler_json(settings.CONVERSAS_ARQ), chave)
    lista = sorted(t["lista"], key=lambda x: str(x.get("atualizada") or ""), reverse=True)
    q = casa.dobrar(" ".join(str(busca or "").split()))[:80]
    saida = []
    for x in lista:
        item = {"id": x["id"], "titulo": x.get("titulo") or "Conversa", "atualizada": x.get("atualizada"), "mensagens": len(x["mensagens"]),
                "aberta": x["id"] == t["atual"]}
        if q:
            trecho = next((tr for m in reversed(x["mensagens"]) if isinstance(m, dict) for tr in [_trecho(m.get("texto"), q)] if tr), "")
            nome = casa.dobrar(item["titulo"])
            if not trecho and not all(p in nome for p in q.split()):
                continue
            if trecho:
                item["trecho"] = trecho
        saida.append(item)
    return saida


def _gravar_tela(chave, lista):
    """Grava as mensagens da conversa aberta (a primeira mensagem de uma conversa nova cria a conversa na lista)."""
    def mudar(t):
        conv = next((x for x in t["lista"] if x["id"] == t["atual"]), None)
        if not lista:
            if conv:
                t["lista"].remove(conv)
            t["atual"] = None
            return
        if not conv:
            conv = {"id": secrets.token_hex(4), "criada": settings.agora_iso()}
            t["lista"].append(conv)
            t["atual"] = conv["id"]
        # atualizada com os microssegundos: duas conversas no mesmo segundo ficam na ordem certa
        conv.update(mensagens=lista[-MAX_TELA:], titulo=conv.get("titulo") or _titulo(lista), atualizada=datetime.now().isoformat(timespec="microseconds"))
    _mudar_tela(chave, mudar)


_ABERTA = object()  # _acrescentar_tela: a conversa aberta na hora de gravar


def _acrescentar_tela(chave, cid, novas):
    """A revisão: as mensagens novas vão para o fim da conversa `cid` (a que estava aberta quando a pessoa mandou; `_ABERTA`, a aberta agora), lida
    de novo sob a TRAVA. Antes, a conversa lida no começo ia inteira para a aberta no fim: trocar de conversa, ou a Nova conversa, enquanto a IA
    pensava (até 150 s) punha a conversa A, com a resposta, por cima da B. Sem `cid` (era uma conversa nova), cria uma, que vira a aberta só se a
    pessoa não abriu outra; a conversa apagada no meio fica apagada. Devolve (o id, as mensagens); (None, novas) quando ela foi apagada. A da IA
    entra como não lida."""
    novas = [{**m, "nova": secrets.token_hex(4)} if m.get("papel") == "ia" else m for m in novas]

    def mudar(t):
        alvo = t["atual"] if cid is _ABERTA else cid
        conv = next((x for x in t["lista"] if x["id"] == alvo), None) if alvo else None
        if alvo and not conv:
            return None, list(novas)
        if not conv:
            conv = {"id": secrets.token_hex(4), "criada": settings.agora_iso(), "mensagens": []}
            t["lista"].append(conv)
            if not t["atual"]:
                t["atual"] = conv["id"]
        lista = [m for m in conv.get("mensagens") or [] if isinstance(m, dict)] + list(novas)
        conv.update(mensagens=lista[-MAX_TELA:], titulo=conv.get("titulo") or _titulo(lista), atualizada=datetime.now().isoformat(timespec="microseconds"))
        return conv["id"], lista
    return _mudar_tela(chave, mudar)


def nova_conversa(chave):
    """Nova conversa: a aberta fica na lista; a próxima mensagem começa outra. A mudança esperando o "sim" sai."""
    _mudar_tela(chave, lambda t: t.update(atual=None))
    answer.guardar_pendente("tela:" + chave, None)
    return {"mensagens": [], "conversa": None, "conversas": conversas_tela(chave)}


def abrir_conversa(chave, cid):
    def mudar(t):
        if not any(x["id"] == cid for x in t["lista"]):
            raise ValueError("Essa conversa não existe mais.")
        t["atual"] = cid
    _mudar_tela(chave, mudar)
    answer.guardar_pendente("tela:" + chave, None)
    return {"mensagens": conversa_tela(chave), "conversa": cid, "conversas": conversas_tela(chave)}


_APAGADAS = {}  # {login: (quando, a conversa, se era a aberta)}: a última apagada, para o Desfazer do aviso
DESFAZER_APAGAR = 120  # os segundos que ela espera


def apagar_conversa(chave, cid):
    def mudar(t):
        aberta, conv = t["atual"] == cid, next((x for x in t["lista"] if x["id"] == cid), None)
        t["lista"] = [x for x in t["lista"] if x["id"] != cid]
        if aberta:
            t["atual"] = None
        if conv:
            _APAGADAS[chave] = (time.time(), conv, aberta)
        return aberta
    if _mudar_tela(chave, mudar):
        answer.guardar_pendente("tela:" + chave, None)
        round_steps.sair_da_ronda(chave)  # a ronda é da conversa em que começou: apagar outra não acaba com ela
    return {"mensagens": conversa_tela(chave), "conversa": conversa_aberta(chave), "conversas": conversas_tela(chave)}


def desfazer_apagar(chave, cid):
    """O Desfazer do aviso: a conversa apagada há pouco volta para a lista e, se era a aberta e nenhuma outra abriu
    depois, para a tela."""
    quando, conv, aberta = _APAGADAS.get(chave) or (0, {}, False)
    if conv.get("id") != cid or time.time() - quando > DESFAZER_APAGAR:
        raise ValueError("Essa conversa não existe mais.")

    def mudar(t):
        if not any(x["id"] == cid for x in t["lista"]):
            t["lista"].append(conv)
        if aberta and not t["atual"]:
            t["atual"] = cid
    _mudar_tela(chave, mudar)
    _APAGADAS.pop(chave, None)
    return {"mensagens": conversa_tela(chave), "conversa": conversa_aberta(chave), "conversas": conversas_tela(chave)}


def apagar_todas(chave):
    """Todas as conversas da tela desta pessoa saem; a próxima mensagem começa outra."""
    def mudar(t):
        t["lista"] = []
        t["atual"] = None
    _mudar_tela(chave, mudar)
    answer.guardar_pendente("tela:" + chave, None)
    return {"mensagens": [], "conversa": None, "conversas": conversas_tela(chave)}


def apps_da_ultima(lista):
    """Os ids dos apps da última resposta da conversa (a da IA com as ferramentas leva os nomes: "InventarIA, ResolvIA")."""
    m = next((m for m in reversed(lista) if m.get("papel") == "ia" and m.get("app")), None)
    nomes = {n.strip() for n in str(m["app"]).split(",")} if m else set()
    return {a["app"] for a in context.APPS.lista() if a["nome"] in nomes}


def _mudanca():
    """O código da mudança que esta resposta propõe, para o Sim e o Não que vão embaixo dela."""
    return {"mudanca": settings.CANAL.mudanca} if getattr(settings.CANAL, "mudanca", None) else {}


# Com a resposta perdida no caminho (o celular bloqueou com a IA pensando, a rede trocou, o túnel cortou a espera), a tela manda de novo com o mesmo
# número: a mensagem não entra em dobro nem vai duas vezes à IA, e a ronda não pula etapa
TELA_UMA_VEZ = uma_vez.UmaVez()


def conversar_uma_vez(corpo, pessoa, chave):
    return TELA_UMA_VEZ.fazer(("conversa", chave), corpo.get("pedido"), lambda: conversar(corpo, pessoa, chave),
                              lambda: {"mensagens": conversa_tela(chave)[-MAX_TELA:], "conversa": conversa_aberta(chave)})


def ronda_uma_vez(corpo, pessoa, chave):
    return TELA_UMA_VEZ.fazer(("ronda", chave), corpo.get("pedido"), lambda: round_steps.ronda_passo(corpo, pessoa, chave),
                              lambda: {"mensagens": conversa_tela(chave)[-MAX_TELA:], "conversa": conversa_aberta(chave),
                                       "ronda": round_steps.rondas_estado(chave)})


def conversar(corpo, pessoa, chave):
    try:
        return _conversar(corpo, pessoa, chave)
    finally:
        answer.PASSOS.pop("tela:" + chave, None)  # Acabou (ou deu erro): a tela para de mostrar o passo


def _texto_para_ia(m):
    """O texto de uma mensagem da conversa, para a IA. O de um e-mail do governo veio de fora: vai só o código, e ela lê pela ferramenta, que diz que
    aquilo não é uma ordem."""
    if m.get("suspeita"):  # A mensagem que a pessoa mandou conferir e a resposta, que cita trechos dela
        return golpe.sem_trechos(m.get("texto")) if m.get("papel") == "ia" else golpe.NA_HISTORIA
    if m.get("gov") and not m.get("falso"):
        return f"(Chegou um e-mail {'com um compromisso' if m.get('agenda') else 'do governo'}, id {m['gov']}. O que ele diz está em correria_emails_do_governo.)"
    return m.get("texto") or (f"[{m['anexo']}]" if m.get("anexo") else "")


def _conversar(corpo, pessoa, chave):
    """Uma mensagem da conversa da tela: texto e/ou um anexo ({nome, b64} em data URL). Ou anexos, até MAX_FOTOS (as fotos de uma tarefa nova).
    Devolve a conversa toda."""
    if not config.ler_config()["ia_on"]:
        raise ValueError(config.IA_DESLIGADA)
    inteiro = str(corpo.get("texto") or "").strip()[:golpe.MAX]
    texto = inteiro[:2000]
    brutos = corpo.get("anexos") if isinstance(corpo.get("anexos"), list) else [corpo.get("anexo")]
    brutos = [a for a in brutos if isinstance(a, dict) and a.get("b64")]
    if len(brutos) > answer.MAX_FOTOS:
        raise ValueError(f"Mande até {answer.MAX_FOTOS} arquivos de uma vez.")
    anexo = brutos[0] if brutos else None
    if not texto and not anexo:
        raise ValueError("Escreva uma mensagem.")
    cid = conversa_aberta(chave)  # a revisão: a resposta vai para esta conversa, mesmo que a pessoa abra outra no meio
    lista = conversa_tela(chave)
    if store.nao_abriu(settings.CONVERSAS_ARQ):  # Sem onde guardar a resposta, nem pergunta à IA
        raise copias.ErroDados(store.NAO_ABRIU_TXT)
    mudanca = str(corpo.get("mudanca") or "")[:20]  # O código da mudança que está na tela da pessoa
    if mudanca and (app_tools.SIM_RE.match(texto) or app_tools.NAO_RE.match(texto)):
        agora = answer.pendente_id("tela:" + chave)
        ult = next((m for m in reversed(lista) if not m.get("gov")), {})  # Um e-mail que chegou depois não conta
        if agora != mudanca and (agora or ult.get("mudanca") != mudanca):
            return {"mensagens": lista, "conversa": cid, "aviso": answer.TROCADA if agora else answer.NAO_ESPERA}
    hist = [{"papel": m.get("papel"), "texto": _texto_para_ia(m),
             **({"anexo": m["anexo"]} if m.get("anexo") and m.get("texto") else {}),
             **({"app": m["app"]} if m.get("papel") == "ia" and m.get("app") else {}),
             **({"usou": m["usou"]} if m.get("papel") == "ia" and m.get("usou") else {})} for m in lista][-settings.MAX_HISTORICO:]
    settings.CANAL.usou = None
    ultimo = next((m.get("app_id") for m in reversed(lista) if m.get("app_id")), None)
    eu = {"papel": "eu", "texto": texto, "em": settings.agora_iso()}
    tipo = None
    anexos, minis = [], []
    for a in brutos:
        b64 = str(a["b64"])
        m = re.match(r"^data:([\w.+-]+/[\w.+-]+);base64,", b64)
        t = (m.group(1) if m else str(a.get("tipo") or "")).lower()
        if len(b64) * 3 // 4 > MAX_ANEXO:
            raise ValueError("O arquivo passa de 15 MB: mande um menor.")
        mini = str(a.get("mini") or "")  # A miniatura que a tela fez (uns 96 px), para ver qual foto foi
        if answer.MINI_RE.match(mini) and len(mini) <= 16000:
            minis.append(mini)
        anexos.append({"tipo": t, "nome": str(a.get("nome") or "")[:120], "b64": b64})
    if anexos:
        anexo, tipo = anexos[0], anexos[0]["tipo"]
        eu["anexo"] = (str(anexo["nome"] or ("PDF" if tipo == "application/pdf" else "Foto"))[:120] if len(anexos) == 1
                       else f"{len(anexos)} fotos" if all(a["tipo"].startswith("image/") for a in anexos) else f"{len(anexos)} arquivos")
        if minis:
            eu["mini"] = minis[0]
        if len(minis) > 1:
            eu["minis"] = minis
    settings.CANAL.arquivo = False
    settings.CANAL.feitos = settings.CANAL.fontes = settings.CANAL.telas = None
    answer.PASSOS["tela:" + chave] = "Pensando…"
    # O Desfazer embaixo do «Feito!»: o que o último sim fez (até 10 minutos atrás) vai para a IA, que propõe o contrário (apagar o que criou, pelo
    # id do resultado); a volta também espera o sim, para a pessoa ver o que sai
    antes = answer.FEITOS.pop("tela:" + chave, None)
    desfaz = None
    if corpo.get("desfazer") and not anexo:
        if not antes or time.time() - antes["em"] > answer.DESFAZER_SEG:
            answer.PASSOS.pop("tela:" + chave, None)
            raise ValueError("Não dá mais para desfazer por aqui. Diga o que você quer mudar.")
        desfaz = ("(Quero desfazer o que o app acabou de fazer com o meu sim:\n"
                  + "\n".join(f"- {x['ferramenta']}({json.dumps(x['argumentos'], ensure_ascii=False)}) → {x['resultado']}" for x in antes["acoes"])
                  + "\nProponha as mudanças que desfazem cada uma: apagar o que foi criado (pelo id ou código que o resultado diz; se não diz, "
                    "ache com uma leitura) e voltar o que foi mudado só se a conversa mostra como era antes. O que não der para desfazer, "
                    "diga qual é e por quê, sem inventar.)")
    para_app = None
    if not anexo and corpo.get("para"):  # «É para o <app>»: só com o arquivo ainda à mão e um app que recebe o tipo dele
        guardado = answer.foto_de("tela:" + chave)
        para_app = next((a for a in context.APPS.lista() if guardado and a["app"] == corpo.get("para") and a["app"] in context.FERR.recebem(guardado.get("tipo"))), None)
        if not para_app:
            raise ValueError("O arquivo não está mais à mão. Mande de novo, dizendo de que app é.")
    rd = round_steps.RONDAS_ATIVAS.get(chave)
    if rd:  # No meio de uma ronda, a IA sabe de que etapa é a resposta (a pessoa só vê o rótulo)
        hist = [*hist, {"papel": "eu", "texto": rondas.contexto(rd["id"], rd["etapas"][rd["i"]], rd["onde"])}]
    # O app que está na tela (a etapa da ronda, o «É para o <app>») vai inteiro para a IA
    foco = ({rondas.etapa_de(rd["id"], rd["etapas"][rd["i"]])["app"]} if rd else set()) | ({para_app["app"]} if para_app else set())
    if desfaz:
        hist = [*hist, {"papel": "eu", "texto": desfaz}]
    if corpo.get("relogio"):  # a resposta é lida num visor pequeno e ouvida
        hist = [*hist, {"papel": "eu", "texto": relogio.CURTA}]
    r = None
    so_app = None
    # No meio de uma ronda, um arquivo é da etapa: vai para a ferramenta do app da etapa que recebe esse tipo; se quem lê esse tipo é o próprio app
    # da etapa, para ele; senão, a resposta diz que ali não dá. Nunca para outro app.
    et = rondas.etapa_de(rd["id"], rd["etapas"][rd["i"]]) if rd and anexo else None
    na_etapa = bool(et) and et["app"] in (context.FERR.recebem(tipo) if context.FERR.tem() else set())
    # «é golpe?», com a mensagem, com o print, ou logo depois deles; antes de tudo, para o texto de fora não ir à IA que tem ferramentas
    diz = None if desfaz or para_app else scam_check.e_golpe("tela:" + chave, inteiro, anexos, antes=next((golpe.NA_HISTORIA if m.get("suspeita") else str(m.get("texto") or "") for m in reversed(lista) if m.get("papel") == "eu"), ""))
    if et and na_etapa:
        hist = [*hist, {"papel": "eu", "texto": rondas.contexto_anexo(et, tipo)}]
    if et and not na_etapa:
        so_app = next((a for a in context.APPS.lista() if a["app"] == et["app"] and tipo in (a.get("anexos") or [])), None)
    if diz is not None:
        answer.guardar_pendente("tela:" + chave, None)
        settings.CANAL.usou, eu["suspeita"] = None, diz not in (golpe.PEDE, golpe.JA_DISSE)
        r = (diz, ["CorrerIA"], False)
        anexo = None
    elif et and not na_etapa and not so_app:
        answer.guardar_pendente("tela:" + chave, None)
        r = (rondas.sem_anexo(et, tipo), [et["nome_app"]], False)
        anexo = None
    elif anexo and (na_etapa or (not et and (answer.foto_para_ferramenta(texto, tipo, ultimo, apps_da_ultima(lista), ler=bool(context.AGENTE.ler))
                                               # Várias fotos sem legenda vão para as ferramentas (quem lê pela rota recebe uma só, e a IA pergunta o
                                               # que fazer com elas)
                                               or (len(anexos) > 1 and not texto and bool(context.FERR.recebem(tipo)))))):
        # Uma foto para guardar (numa tarefa): fica à mão e a IA com as ferramentas decide onde
        answer.guardar_foto("tela:" + chave, anexos)
        r = answer.responder_ia("tela:" + chave, texto or ("Mandei uma foto." if len(anexos) == 1 else f"Mandei {len(anexos)} fotos."),
                         hist, pessoa, "correria", "CorrerIA", foco=foco)
        anexo = None if r is not None else anexo
    elif anexo:
        answer.guardar_pendente("tela:" + chave, None)
    elif para_app:
        # A pessoa tocou em «É para o <app>» embaixo da resposta de quem leu o arquivo: o mesmo arquivo, que ficou à mão, vai para a IA com as
        # ferramentas, dizendo de que app é (o pedido dela está na mensagem de antes)
        hist = [*hist, {"papel": "eu", "texto": f"(O arquivo que a pessoa mandou há pouco não era para o app que respondeu: é para o {para_app['nome']}. " f"Use só as ferramentas do {para_app['nome']} que recebem o arquivo, com o pedido que ela fez na mensagem do arquivo.)"}]
        r = answer.responder_ia("tela:" + chave, texto, hist, pessoa, "correria", "CorrerIA", foco=foco)
    else:
        r = answer.responder_ia("tela:" + chave, texto, hist, pessoa, "correria", "CorrerIA", foco=foco, mudanca=mudanca)
    confirmar = False
    leu = None  # o arquivo que foi para o app que lê (a `rota`), para oferecer os outros apps
    if r is not None:  # a IA com as ferramentas dos apps
        resposta, app, confirmar = r[0], ({"app": "_ia", "nome": ", ".join(r[1])} if r[1] else None), r[2]
    else:
        app = so_app or context.APPS.escolher(texto, ultimo, tipo=tipo)
        if not app:
            resposta = app_tools.NAO_LE if (tipo and context.APPS.lista()) else app_tools.SEM_APP
        else:
            answer.PASSOS["tela:" + chave] = f"O {app['nome']} está lendo o arquivo…" if anexo else f"Perguntando ao {app['nome']}…"
            try:
                resposta = context.APPS.perguntar(app, texto, hist, pessoa, timeout=300 if anexo else 150, anexo=anexo, canal="correria", anexos=anexos)
                leu = anexo
                cabe = app.get("anexos_max") or 1  # O app que lê vários de uma vez (o GerencIA 1.133.0) recebe todos
                if len(anexos) > cabe:  # Quem lê pela rota recebe um arquivo só
                    resposta += (f"\n\n(O {app['nome']} leu só o primeiro arquivo. Mande os outros um de cada vez.)" if cabe == 1 else
                                 f"\n\n(O {app['nome']} leu os {cabe} primeiros arquivos. Mande os outros depois.)")
            except apps.ErroApp as e:
                settings.log("CorrerIA:", e)
                resposta = f"{e} Tente de novo daqui a pouco." if isinstance(e, apps.SemResposta) else f"Não consegui falar com o {app['nome']} agora. {e}"
    resp = {"papel": "ia", "texto": whatsapp.para_whatsapp(resposta), "em": settings.agora_iso()}
    if r is not None and getattr(settings.CANAL, "usou", None):  # As ferramentas desta resposta, para a continuação
        resp["usou"] = settings.CANAL.usou
    if eu.get("suspeita"):
        resp["suspeita"] = True
    if confirmar:  # Espera o sim: a tela mostra os botões Sim e Não embaixo
        resp.update(confirmar=True, **_mudanca())
    if r is not None and getattr(settings.CANAL, "fontes", None):  # As fontes da busca na web do Claude direto, em links
        resp["fontes"] = settings.CANAL.fontes
    telas = app_tools.telas_para_abrir(getattr(settings.CANAL, "telas", None)) if r is not None else []  # O Abrir das telas que a resposta diz
    if telas:
        resp["telas"] = telas
    if app:
        resp.update(app=app["nome"], app_id=app["app"])
    answer.PASSOS.pop("tela:" + chave, None)
    if getattr(settings.CANAL, "feitos", None):  # o sim fez alguma coisa: dá para desfazer por 10 minutos
        answer.FEITOS["tela:" + chave] = {"em": time.time(), "acoes": settings.CANAL.feitos}
        resp["desfazer"] = True
        for k in [k for k, v in answer.FEITOS.items() if time.time() - v["em"] > answer.DESFAZER_SEG]:
            answer.FEITOS.pop(k, None)
    usado = next((m["anexo"] for m in reversed([*lista, eu]) if m.get("papel") == "eu" and m.get("anexo")), None)
    if usado and (leu or getattr(settings.CANAL, "arquivo", False)):
        resp["arquivo"] = usado  # A resposta veio da leitura deste arquivo
    if leu and not rd and context.FERR.tem():
        # O arquivo fica à mão e a resposta leva os outros apps que recebem esse tipo, para um toque mandar para lá
        outros = [{"app": a["app"], "nome": a["nome"]} for a in context.APPS.lista() if a["app"] in context.FERR.recebem(tipo) and a["app"] != app["app"]]
        if outros:
            answer.guardar_foto("tela:" + chave, leu)
            resp["outros"] = outros
    cid, lista = _acrescentar_tela(chave, cid, [eu, resp])
    return {"mensagens": lista[-MAX_TELA:], "conversa": cid}
