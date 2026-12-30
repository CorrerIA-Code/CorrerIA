"""A Conversa da tela."""
import json
import re
import secrets
import time
from shared import only_once
from datetime import datetime, timedelta

from integrations import apps
from services import data_panel as backups
from services import scam_signs
from integrations import watch_app
from services import rounds
from integrations import whatsapp
from ai import answer, app_tools
import context
from data import store
from integrations import home_assistant
from services import config, messages, round_steps, scam_check
import settings
from shared.text import fold_keep_spaces

# A Conversa da tela: a mesma ponte do WhatsApp, com a conversa de quem está logado. Ficam guardadas as últimas 40 mensagens.
MAX_SCREEN = 40
MAX_ATTACHMENT = 15 * 1024 * 1024


def screen_person(hdr):
    """Quem está na tela, pelo login do Home Assistant (o painel manda X-Remote-User-*): a pessoa ligada a ele."""
    uid = str(hdr.get("X-Remote-User-Id") or "")
    name = str(hdr.get("X-Remote-User-Display-Name") or hdr.get("X-Remote-User-Name") or "")
    p = next((x for x in home_assistant.ha_people() if uid and x.get("usuario") == uid), None)
    return ({"id": p["id"], "nome": p["nome"]} if p else {"id": "", "nome": name or "Você"}), uid or "_"


def screen_hello(hdr):
    """O primeiro nome de quem está na tela, para o "Olá" do alto, como nos outros apps; "" sem o login (fica só o CorrerIA)."""
    p = screen_person(hdr)[0]
    name = p["nome"] if p["id"] else str(hdr.get("X-Remote-User-Display-Name") or hdr.get("X-Remote-User-Name") or "")
    return (name.split() or [""])[0]


MAX_CONVERSATIONS = 30  # as conversas guardadas de cada login (as mais velhas saem)


def _title(msgs):
    """O nome da conversa: a primeira pergunta (a primeira linha, até 60 letras), ou o arquivo mandado."""
    m = next((x for x in msgs if x.get("papel") == "eu"), None) or {}
    t = re.sub(r"\s+", " ", str(m.get("texto") or "").split("\n")[0]).strip()
    t = t or str(m.get("anexo") or "").strip() or "Conversa"
    return t if len(t) <= 60 else t[:59].rstrip() + "…"


def _stale_limit():
    """Antes disso (ISO), a conversa está parada há mais dias que o escolhido; vazio: nunca apaga."""
    days = config.load_config()["apagar_dias"]
    return (datetime.now() - timedelta(days=days)).isoformat(timespec="seconds") if days else ""


def clear_stale_conversations():
    """Apaga as conversas da tela paradas há mais dias que o escolhido (Configurações › Opções › Conversas) e, no
    WhatsApp e no Telegram, as mensagens mais velhas que isso; devolve quantas conversas e mensagens saíram."""
    lim = _stale_limit()
    if not lim:
        return 0
    with settings.LOCK:
        c = store.read_json(settings.CONVERSATIONS_FILE)
        n = 0
        screen = c.get("tela") if isinstance(c.get("tela"), dict) else {}
        for k in list(screen):
            v = screen[k]
            if isinstance(v, dict) and isinstance(v.get("lista"), list):
                stays = [x for x in v["lista"] if not isinstance(x, dict) or str(x.get("atualizada") or "") >= lim]
                n += len(v["lista"]) - len(stays)
                v["lista"] = stays
                if v.get("atual") and not any(isinstance(x, dict) and x.get("id") == v["atual"] for x in stays):
                    v["atual"] = None
                if not stays:
                    del screen[k]
            elif isinstance(v, list) and not any(isinstance(m, dict) and str(m.get("em") or "") >= lim for m in v):
                n += 1
                del screen[k]
        c["tela"] = screen
        for folder in ("conversas", "telegram"):
            c[folder] = zap = c.get(folder) if isinstance(c.get(folder), dict) else {}
            for k in list(zap):
                msgs = zap[k] if isinstance(zap[k], list) else []
                stays = [m for m in msgs if isinstance(m, dict) and str(m.get("em") or "") >= lim]
                n += len(msgs) - len(stays)
                if stays:
                    zap[k] = stays
                else:
                    del zap[k]
        if n:
            messages._write_conversations(c)
    if n:
        settings.log(f"Conversas velhas apagadas: {n}.")
    return n


def _screen_from(c, key):
    """As conversas da tela de um login: {"atual": id ou None, "lista": [{id, titulo, criada, atualizada, mensagens}]}. O formato antigo
    (uma lista de mensagens, uma conversa só) vira a primeira da lista."""
    v = (c.get("tela") or {}).get(key)
    if isinstance(v, list):
        msgs = [m for m in v if isinstance(m, dict)]
        if not msgs:
            return {"atual": None, "lista": []}
        cid = "c0"  # fixo: a migração dá o mesmo id a cada leitura, até gravar
        at = str(msgs[-1].get("em") or settings.now_iso())
        return {"atual": cid, "lista": [{"id": cid, "titulo": _title(msgs), "criada": str(msgs[0].get("em") or at), "atualizada": at, "mensagens": msgs}]}
    if not isinstance(v, dict):
        return {"atual": None, "lista": []}
    item_list = [x for x in v.get("lista") or [] if isinstance(x, dict) and x.get("id") and isinstance(x.get("mensagens"), list)]
    lim = _stale_limit()  # As paradas há mais dias que o escolhido já não aparecem (e saem ao gravar)
    if lim:
        item_list = [x for x in item_list if str(x.get("atualizada") or "") >= lim]
    current = v.get("atual") if any(x["id"] == v.get("atual") for x in item_list) else None
    return {"atual": current, "lista": item_list}


def _change_screen(key, do_change):
    """Lê as conversas do login, muda (mudar(t) recebe {"atual", "lista"}) e grava; devolve o que mudar devolveu."""
    with settings.LOCK:
        c = store.read_json(settings.CONVERSATIONS_FILE)
        screen = c.get("tela") if isinstance(c.get("tela"), dict) else {}
        t = _screen_from(c, key)
        r = do_change(t)
        t["lista"] = sorted(t["lista"], key=lambda x: str(x.get("atualizada") or ""), reverse=True)[:MAX_CONVERSATIONS]
        if t["atual"] and not any(x["id"] == t["atual"] for x in t["lista"]):
            t["atual"] = None
        if t["lista"]:
            screen[key] = t
        else:
            screen.pop(key, None)
        c["tela"] = screen
        messages._write_conversations(c)
        return r


def conversation_screen(key):
    """A conversa aberta agora (as mensagens); nova, vazia."""
    t = _screen_from(store.read_json(settings.CONVERSATIONS_FILE), key)
    return next((x["mensagens"] for x in t["lista"] if x["id"] == t["atual"]), [])


def opened_conversation(key):
    t = _screen_from(store.read_json(settings.CONVERSATIONS_FILE), key)
    return t["atual"]


# A mensagem da IA entra na conversa com a marca `nova` (o _append_screen), que sai quando a tela da pessoa diz que a mostrou (o read_conversation).
# As de antes desta versão não têm a marca: contam como lidas
def unread(key, c=None):
    """{o id da conversa: quantas mensagens a pessoa não leu}, só as conversas que têm alguma."""
    item_list = _screen_from(store.read_json(settings.CONVERSATIONS_FILE) if c is None else c, key)["lista"]
    return {x["id"]: n for x in item_list for n in [sum(1 for m in x["mensagens"] if isinstance(m, dict) and m.get("nova"))] if n}


def read_conversation(key, cid, which_ones):
    """A tela mostrou estas mensagens da conversa (`quais`: a marca de cada uma); a que chegou depois continua não lida."""
    which_ones = {q for q in which_ones if isinstance(q, str)} if isinstance(which_ones, list) else set()

    def do_change(t):
        for x in t["lista"]:
            for m in x["mensagens"] if x["id"] == cid else []:
                if isinstance(m, dict) and m.get("nova") in which_ones:
                    m.pop("nova")
    if which_ones and cid in unread(key):  # sem nada novo nela, o arquivo não é gravado à toa
        _change_screen(key, do_change)
    return {"nao_lidas": unread(key)}


def _excerpt(text, q, before=40, after=80):
    """O pedaço do texto em volta do que foi procurado (q já sem acento nem maiúscula), com «…» onde corta; "" sem ele. Cada letra é dobrada
    sozinha, para o lugar achado valer no texto com acentos. Sem o texto inteiro, vale em volta da primeira palavra, se todas estão lá
    («chave casa» acha «a chave da casa»)."""
    t = " ".join(re.sub(r"[*_`]", "", str(text or "")).split())
    folded = [fold_keep_spaces(ch) for ch in t]
    together, where = "", []
    for i, d in enumerate(folded):
        together += d
        where.extend([i] * len(d))
    k, size = together.find(q), len(q)
    if k < 0:
        parts = [(together.find(p), len(p)) for p in q.split()]
        if not parts or min(parts)[0] < 0:
            return ""
        k, size = min(parts)
    ini, end = where[k], where[min(k + size, len(where)) - 1] + 1
    a, b = max(0, ini - before), min(len(t), end + after)
    if a:
        a = t.find(" ", a) + 1 if 0 < t.find(" ", a) < ini else a
    if b < len(t):
        b = t.rfind(" ", end, b) if t.rfind(" ", end, b) > end else b
    return ("…" if a else "") + t[a:b].strip() + ("…" if b < len(t) else "")


def conversations_screen(key, search=""):
    """A lista para a tela: [{id, titulo, atualizada, mensagens: quantas, aberta}], a mais recente primeiro. Com a busca, só as conversas com o texto
    no nome ou numa mensagem, sem acento nem maiúscula e com as palavras em qualquer ordem, e o `trecho` da mensagem achada (a mais recente)."""
    t = _screen_from(store.read_json(settings.CONVERSATIONS_FILE), key)
    item_list = sorted(t["lista"], key=lambda x: str(x.get("atualizada") or ""), reverse=True)
    q = fold_keep_spaces(" ".join(str(search or "").split()))[:80]
    exit_ = []
    for x in item_list:
        item = {"id": x["id"], "titulo": x.get("titulo") or "Conversa", "atualizada": x.get("atualizada"), "mensagens": len(x["mensagens"]),
                "aberta": x["id"] == t["atual"]}
        if q:
            excerpt = next((tr for m in reversed(x["mensagens"]) if isinstance(m, dict) for tr in [_excerpt(m.get("texto"), q)] if tr), "")
            name = fold_keep_spaces(item["titulo"])
            if not excerpt and not all(p in name for p in q.split()):
                continue
            if excerpt:
                item["trecho"] = excerpt
        exit_.append(item)
    return exit_


def _write_screen(key, item_list):
    """Grava as mensagens da conversa aberta (a primeira mensagem de uma conversa nova cria a conversa na lista)."""
    def do_change(t):
        conv = next((x for x in t["lista"] if x["id"] == t["atual"]), None)
        if not item_list:
            if conv:
                t["lista"].remove(conv)
            t["atual"] = None
            return
        if not conv:
            conv = {"id": secrets.token_hex(4), "criada": settings.now_iso()}
            t["lista"].append(conv)
            t["atual"] = conv["id"]
        # atualizada com os microssegundos: duas conversas no mesmo segundo ficam na ordem certa
        conv.update(mensagens=item_list[-MAX_SCREEN:], titulo=conv.get("titulo") or _title(item_list), atualizada=datetime.now().isoformat(timespec="microseconds"))
    _change_screen(key, do_change)


_OPEN_ONE = object()  # _append_screen: a conversa aberta na hora de gravar


def _append_screen(key, cid, new_list):
    """As mensagens novas vão para o fim da conversa `cid` (a que estava aberta quando a pessoa mandou; `_OPEN_ONE`: a aberta agora), lida de
    novo sob a TRAVA: a pessoa pode trocar de conversa enquanto a IA pensa, por até 150 s. Sem `cid`, cria uma, que vira a aberta só se a
    pessoa não abriu outra; a apagada no meio fica apagada. Devolve (o id, as mensagens), ou (None, novas) se ela foi apagada. A da IA
    entra como não lida."""
    new_list = [{**m, "nova": secrets.token_hex(4)} if m.get("papel") == "ia" else m for m in new_list]

    def do_change(t):
        target = t["atual"] if cid is _OPEN_ONE else cid
        conv = next((x for x in t["lista"] if x["id"] == target), None) if target else None
        if target and not conv:
            return None, list(new_list)
        if not conv:
            conv = {"id": secrets.token_hex(4), "criada": settings.now_iso(), "mensagens": []}
            t["lista"].append(conv)
            if not t["atual"]:
                t["atual"] = conv["id"]
        item_list = [m for m in conv.get("mensagens") or [] if isinstance(m, dict)] + list(new_list)
        conv.update(mensagens=item_list[-MAX_SCREEN:], titulo=conv.get("titulo") or _title(item_list), atualizada=datetime.now().isoformat(timespec="microseconds"))
        return conv["id"], item_list
    return _change_screen(key, do_change)


def new_conversation(key):
    """Nova conversa: a aberta fica na lista; a próxima mensagem começa outra. A mudança esperando o "sim" sai."""
    _change_screen(key, lambda t: t.update(atual=None))
    answer.store_pending("tela:" + key, None)
    return {"mensagens": [], "conversa": None, "conversas": conversations_screen(key)}


def open_conversation(key, cid):
    def do_change(t):
        if not any(x["id"] == cid for x in t["lista"]):
            raise ValueError("Essa conversa não existe mais.")
        t["atual"] = cid
    _change_screen(key, do_change)
    answer.store_pending("tela:" + key, None)
    return {"mensagens": conversation_screen(key), "conversa": cid, "conversas": conversations_screen(key)}


_DELETED_ONES_F = {}  # {login: (quando, a conversa, se era a aberta)}: a última apagada, para o Desfazer do aviso
UNDO_DELETE = 120  # os segundos que ela espera


def delete_conversation(key, cid):
    def do_change(t):
        opened, conv = t["atual"] == cid, next((x for x in t["lista"] if x["id"] == cid), None)
        t["lista"] = [x for x in t["lista"] if x["id"] != cid]
        if opened:
            t["atual"] = None
        if conv:
            _DELETED_ONES_F[key] = (time.time(), conv, opened)
        return opened
    if _change_screen(key, do_change):
        answer.store_pending("tela:" + key, None)
        round_steps.leave_round(key)  # a ronda é da conversa em que começou: apagar outra não acaba com ela
    return {"mensagens": conversation_screen(key), "conversa": opened_conversation(key), "conversas": conversations_screen(key)}


def undo_delete(key, cid):
    """O Desfazer do aviso: a conversa apagada há pouco volta para a lista e, se era a aberta e nenhuma outra abriu
    depois, para a tela."""
    when, conv, opened = _DELETED_ONES_F.get(key) or (0, {}, False)
    if conv.get("id") != cid or time.time() - when > UNDO_DELETE:
        raise ValueError("Essa conversa não existe mais.")

    def do_change(t):
        if not any(x["id"] == cid for x in t["lista"]):
            t["lista"].append(conv)
        if opened and not t["atual"]:
            t["atual"] = cid
    _change_screen(key, do_change)
    _DELETED_ONES_F.pop(key, None)
    return {"mensagens": conversation_screen(key), "conversa": opened_conversation(key), "conversas": conversations_screen(key)}


def delete_all(key):
    """Todas as conversas da tela desta pessoa saem; a próxima mensagem começa outra."""
    def do_change(t):
        t["lista"] = []
        t["atual"] = None
    _change_screen(key, do_change)
    answer.store_pending("tela:" + key, None)
    return {"mensagens": [], "conversa": None, "conversas": conversations_screen(key)}


def last_apps(item_list):
    """Os ids dos apps da última resposta da conversa (a da IA com as ferramentas leva os nomes: "InventarIA, ResolvIA")."""
    m = next((m for m in reversed(item_list) if m.get("papel") == "ia" and m.get("app")), None)
    names = {n.strip() for n in str(m["app"]).split(",")} if m else set()
    return {a["app"] for a in context.APPS.item_list() if a["nome"] in names}


def _change_entry():
    """O código da mudança que esta resposta propõe, para o Sim e o Não que vão embaixo dela."""
    return {"mudanca": settings.CHANNEL.change_info} if getattr(settings.CHANNEL, "change_info", None) else {}


# Com a resposta perdida no caminho (o celular bloqueou com a IA pensando, a rede trocou, o túnel cortou a espera), a tela manda de novo com o mesmo
# número: a mensagem não entra em dobro nem vai duas vezes à IA, e a ronda não pula etapa
SCREEN_ONCE = only_once.Once()


def talk_once(body, person, key):
    return SCREEN_ONCE.make(("conversa", key), body.get("pedido"), lambda: talk(body, person, key),
                              lambda: {"mensagens": conversation_screen(key)[-MAX_SCREEN:], "conversa": opened_conversation(key)})


def round_one_time(body, person, key):
    return SCREEN_ONCE.make(("ronda", key), body.get("pedido"), lambda: round_steps.round_step(body, person, key),
                              lambda: {"mensagens": conversation_screen(key)[-MAX_SCREEN:], "conversa": opened_conversation(key),
                                       "ronda": round_steps.rounds_state(key)})


def talk(body, person, key):
    try:
        return _talk(body, person, key)
    finally:
        answer.STEPS.pop("tela:" + key, None)  # Acabou (ou deu erro): a tela para de mostrar o passo


def _ai_text(m):
    """O texto de uma mensagem da conversa, para a IA. O de um e-mail do governo veio de fora: vai só o código, e ela lê pela ferramenta, que diz que
    aquilo não é uma ordem."""
    if m.get("suspeita"):  # A mensagem que a pessoa mandou conferir e a resposta, que cita trechos dela
        return scam_signs.strip_excerpts(m.get("texto")) if m.get("papel") == "ia" else scam_signs.IN_STORY
    if m.get("gov") and not m.get("falso"):
        return f"(Chegou um e-mail {'com um compromisso' if m.get('agenda') else 'do governo'}, id {m['gov']}. O que ele diz está em correria_emails_do_governo.)"
    return m.get("texto") or (f"[{m['anexo']}]" if m.get("anexo") else "")


def _talk(body, person, key):
    """Uma mensagem da conversa da tela: texto e/ou um anexo ({nome, b64} em data URL). Ou anexos, até MAX_PHOTO_COUNT (as fotos de uma tarefa nova).
    Devolve a conversa toda."""
    if not config.load_config()["ia_on"]:
        raise ValueError(config.AI_DISABLED)
    integer = str(body.get("texto") or "").strip()[:scam_signs.MAX]
    text = integer[:2000]
    raw_items = body.get("anexos") if isinstance(body.get("anexos"), list) else [body.get("anexo")]
    raw_items = [a for a in raw_items if isinstance(a, dict) and a.get("b64")]
    if len(raw_items) > answer.MAX_PHOTO_COUNT:
        raise ValueError(f"Mande até {answer.MAX_PHOTO_COUNT} arquivos de uma vez.")
    attachment = raw_items[0] if raw_items else None
    if not text and not attachment:
        raise ValueError("Escreva uma mensagem.")
    cid = opened_conversation(key)  # a resposta vai para esta conversa, mesmo que a pessoa abra outra no meio
    item_list = conversation_screen(key)
    if store.did_not_open(settings.CONVERSATIONS_FILE):  # Sem onde guardar a resposta, nem pergunta à IA
        raise backups.DataError(store.DID_NOT_OPEN_TXT)
    change_info = str(body.get("mudanca") or "")[:20]  # O código da mudança que está na tela da pessoa
    if change_info and (app_tools.YES_RE.match(text) or app_tools.NO_RE.match(text)):
        now = answer.pending_id("tela:" + key)
        last = next((m for m in reversed(item_list) if not m.get("gov")), {})  # Um e-mail que chegou depois não conta
        if now != change_info and (now or last.get("mudanca") != change_info):
            return {"mensagens": item_list, "conversa": cid, "aviso": answer.SWAPPED if now else answer.NO_WAIT}
    hist = [{"papel": m.get("papel"), "texto": _ai_text(m),
             **({"anexo": m["anexo"]} if m.get("anexo") and m.get("texto") else {}),
             **({"app": m["app"]} if m.get("papel") == "ia" and m.get("app") else {}),
             **({"usou": m["usou"]} if m.get("papel") == "ia" and m.get("usou") else {})} for m in item_list][-settings.MAX_HISTORY:]
    settings.CHANNEL.did_use = None
    last_one = next((m.get("app_id") for m in reversed(item_list) if m.get("app_id")), None)
    me = {"papel": "eu", "texto": text, "em": settings.now_iso()}
    kind = None
    attachments, minis = [], []
    for a in raw_items:
        b64 = str(a["b64"])
        m = re.match(r"^data:([\w.+-]+/[\w.+-]+);base64,", b64)
        t = (m.group(1) if m else str(a.get("tipo") or "")).lower()
        if len(b64) * 3 // 4 > MAX_ATTACHMENT:
            raise ValueError("O arquivo passa de 15 MB: mande um menor.")
        mini = str(a.get("mini") or "")  # A miniatura que a tela fez (uns 96 px), para ver qual foto foi
        if answer.MINI_RE.match(mini) and len(mini) <= 16000:
            minis.append(mini)
        attachments.append({"tipo": t, "nome": str(a.get("nome") or "")[:120], "b64": b64})
    if attachments:
        attachment, kind = attachments[0], attachments[0]["tipo"]
        me["anexo"] = (str(attachment["nome"] or ("PDF" if kind == "application/pdf" else "Foto"))[:120] if len(attachments) == 1
                       else f"{len(attachments)} fotos" if all(a["tipo"].startswith("image/") for a in attachments) else f"{len(attachments)} arquivos")
        if minis:
            me["mini"] = minis[0]
        if len(minis) > 1:
            me["minis"] = minis
    settings.CHANNEL.file = False
    settings.CHANNEL.done_list = settings.CHANNEL.sources = settings.CHANNEL.screen_list = None
    answer.STEPS["tela:" + key] = "Pensando…"
    # O Desfazer embaixo do «Feito!»: o que o último sim fez (até 10 minutos atrás) vai para a IA, que propõe o contrário (apagar o que criou, pelo
    # id do resultado); a volta também espera o sim, para a pessoa ver o que sai
    before = answer.DONE_ONES.pop("tela:" + key, None)
    undoes = None
    if body.get("desfazer") and not attachment:
        if not before or time.time() - before["em"] > answer.UNDO_SEC:
            answer.STEPS.pop("tela:" + key, None)
            raise ValueError("Não dá mais para desfazer por aqui. Diga o que você quer mudar.")
        undoes = ("(Quero desfazer o que o módulo acabou de fazer com o meu sim:\n"
                  + "\n".join(f"- {x['ferramenta']}({json.dumps(x['argumentos'], ensure_ascii=False)}) → {x['resultado']}" for x in before["acoes"])
                  + "\nProponha as mudanças que desfazem cada uma: apagar o que foi criado (pelo id ou código que o resultado diz; se não diz, "
                    "ache com uma leitura) e voltar o que foi mudado só se a conversa mostra como era antes. O que não der para desfazer, "
                    "diga qual é e por quê, sem inventar.)")
    to_app = None
    if not attachment and body.get("para"):  # «É para o <app>»: só com o arquivo ainda à mão e um app que recebe o tipo dele
        kept = answer.photo_of("tela:" + key)
        to_app = next((a for a in context.APPS.item_list() if kept and a["app"] == body.get("para") and a["app"] in context.TOOL_DEF.they_receive(kept.get("tipo"))), None)
        if not to_app:
            raise ValueError("O arquivo não está mais à mão. Mande de novo, dizendo de que módulo é.")
    rd = round_steps.ACTIVE_ROUNDS.get(key)
    if rd:  # No meio de uma ronda, a IA sabe de que etapa é a resposta (a pessoa só vê o rótulo)
        hist = [*hist, {"papel": "eu", "texto": rounds.context(rd["id"], rd["etapas"][rd["i"]], rd["onde"])}]
    # O app que está na tela (a etapa da ronda, o «É para o <app>») vai inteiro para a IA
    focus = ({rounds.stage_of(rd["id"], rd["etapas"][rd["i"]])["app"]} if rd else set()) | ({to_app["app"]} if to_app else set())
    if undoes:
        hist = [*hist, {"papel": "eu", "texto": undoes}]
    if body.get("relogio"):  # a resposta é lida num visor pequeno e ouvida
        hist = [*hist, {"papel": "eu", "texto": watch_app.SHORT_WORDS}]
    r = None
    so_app = None
    # No meio de uma ronda, um arquivo é da etapa: vai para a ferramenta do app da etapa que recebe esse tipo; se quem lê esse tipo é o próprio app
    # da etapa, para ele; senão, a resposta diz que ali não dá. Nunca para outro app.
    et = rounds.stage_of(rd["id"], rd["etapas"][rd["i"]]) if rd and attachment else None
    in_stage = bool(et) and et["app"] in (context.TOOL_DEF.they_receive(kind) if context.TOOL_DEF.has() else set())
    # «é golpe?», com a mensagem, com o print, ou logo depois deles; antes de tudo, para o texto de fora não ir à IA que tem ferramentas
    says = None if undoes or to_app else scam_check.is_scam("tela:" + key, integer, attachments, before=next((scam_signs.IN_STORY if m.get("suspeita") else str(m.get("texto") or "") for m in reversed(item_list) if m.get("papel") == "eu"), ""))
    if et and in_stage:
        hist = [*hist, {"papel": "eu", "texto": rounds.attachment_context(et, kind)}]
    if et and not in_stage:
        so_app = next((a for a in context.APPS.item_list() if a["app"] == et["app"] and kind in (a.get("anexos") or [])), None)
    if says is not None:
        answer.store_pending("tela:" + key, None)
        settings.CHANNEL.did_use, me["suspeita"] = None, says not in (scam_signs.ASKS, scam_signs.ALREADY_SAID)
        r = (says, ["CorrerIA"], False)
        attachment = None
    elif et and not in_stage and not so_app:
        answer.store_pending("tela:" + key, None)
        r = (rounds.without_attachment(et, kind), [et["nome_app"]], False)
        attachment = None
    elif attachment and (in_stage or (not et and (answer.photo_for_tool(text, kind, last_one, last_apps(item_list), read=bool(context.AGENT.read))
                                               # Várias fotos sem legenda vão para as ferramentas (quem lê pela rota recebe uma só, e a IA pergunta o
                                               # que fazer com elas)
                                               or (len(attachments) > 1 and not text and bool(context.TOOL_DEF.they_receive(kind)))))):
        # Uma foto para guardar (numa tarefa): fica à mão e a IA com as ferramentas decide onde
        answer.store_photo("tela:" + key, attachments)
        r = answer.answer_ai("tela:" + key, text or ("Mandei uma foto." if len(attachments) == 1 else f"Mandei {len(attachments)} fotos."),
                         hist, person, "correria", "CorrerIA", focus=focus)
        attachment = None if r is not None else attachment
    elif attachment:
        answer.store_pending("tela:" + key, None)
    elif to_app:
        # A pessoa tocou em «É para o <app>» embaixo da resposta de quem leu o arquivo: o mesmo arquivo, que ficou à mão, vai para a IA com as
        # ferramentas, dizendo de que app é (o pedido dela está na mensagem de antes)
        hist = [*hist, {"papel": "eu", "texto": f"(O arquivo que a pessoa mandou há pouco não era para o módulo que respondeu: é para o {to_app['nome']}. " f"Use só as ferramentas do {to_app['nome']} que recebem o arquivo, com o pedido que ela fez na mensagem do arquivo.)"}]
        r = answer.answer_ai("tela:" + key, text, hist, person, "correria", "CorrerIA", focus=focus)
    else:
        r = answer.answer_ai("tela:" + key, text, hist, person, "correria", "CorrerIA", focus=focus, change_info=change_info)
    confirm = False
    has_read = None  # o arquivo que foi para o app que lê (a `rota`), para oferecer os outros apps
    if r is not None:  # a IA com as ferramentas dos apps
        response, app, confirm = r[0], ({"app": "_ia", "nome": ", ".join(r[1])} if r[1] else None), r[2]
    else:
        app = so_app or context.APPS.choose(text, last_one, kind=kind)
        if not app:
            response = app_tools.CANNOT_READ if (kind and context.APPS.item_list()) else app_tools.NO_APP
        else:
            answer.STEPS["tela:" + key] = f"O {app['nome']} está lendo o arquivo…" if attachment else f"Perguntando ao {app['nome']}…"
            try:
                response = context.APPS.ask(app, text, hist, person, timeout=300 if attachment else 150, attachment=attachment, channel="correria", attachments=attachments)
                has_read = attachment
                fits = app.get("anexos_max") or 1  # O app que lê vários de uma vez recebe todos
                if len(attachments) > fits:  # Quem lê pela rota recebe um arquivo só
                    response += (f"\n\n(O {app['nome']} leu só o primeiro arquivo. Mande os outros um de cada vez.)" if fits == 1 else
                                 f"\n\n(O {app['nome']} leu os {fits} primeiros arquivos. Mande os outros depois.)")
            except apps.AppError as e:
                settings.log("CorrerIA:", e)
                response = f"{e} Tente de novo daqui a pouco." if isinstance(e, apps.NoResponse) else f"Não consegui falar com o {app['nome']} agora. {e}"
    resp = {"papel": "ia", "texto": whatsapp.to_whatsapp(response), "em": settings.now_iso()}
    if r is not None and getattr(settings.CHANNEL, "did_use", None):  # As ferramentas desta resposta, para a continuação
        resp["usou"] = settings.CHANNEL.did_use
    if me.get("suspeita"):
        resp["suspeita"] = True
    if confirm:  # Espera o sim: a tela mostra os botões Sim e Não embaixo
        resp.update(confirmar=True, **_change_entry())
    if r is not None and getattr(settings.CHANNEL, "sources", None):  # As fontes da busca na web do Claude direto, em links
        resp["fontes"] = settings.CHANNEL.sources
    screen_list = app_tools.screens_to_open(getattr(settings.CHANNEL, "screen_list", None)) if r is not None else []  # O Abrir das telas que a resposta diz
    if screen_list:
        resp["telas"] = screen_list
    if app:
        resp.update(app=app["nome"], app_id=app["app"])
    answer.STEPS.pop("tela:" + key, None)
    if getattr(settings.CHANNEL, "done_list", None):  # o sim fez alguma coisa: dá para desfazer por 10 minutos
        answer.DONE_ONES["tela:" + key] = {"em": time.time(), "acoes": settings.CHANNEL.done_list}
        resp["desfazer"] = True
        for k in [k for k, v in answer.DONE_ONES.items() if time.time() - v["em"] > answer.UNDO_SEC]:
            answer.DONE_ONES.pop(k, None)
    used = next((m["anexo"] for m in reversed([*item_list, me]) if m.get("papel") == "eu" and m.get("anexo")), None)
    if used and (has_read or getattr(settings.CHANNEL, "file", False)):
        resp["arquivo"] = used  # A resposta veio da leitura deste arquivo
    if has_read and not rd and context.TOOL_DEF.has():
        # O arquivo fica à mão e a resposta leva os outros apps que recebem esse tipo, para um toque mandar para lá
        other_items = [{"app": a["app"], "nome": a["nome"]} for a in context.APPS.item_list() if a["app"] in context.TOOL_DEF.they_receive(kind) and a["app"] != app["app"]]
        if other_items:
            answer.store_photo("tela:" + key, has_read)
            resp["outros"] = other_items
    cid, item_list = _append_screen(key, cid, [me, resp])
    return {"mensagens": item_list[-MAX_SCREEN:], "conversa": cid}
