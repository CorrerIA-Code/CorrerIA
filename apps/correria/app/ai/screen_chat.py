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
from data import backup, conversation_store, message_log, store
from integrations import home_assistant
from services import config, messages, round_steps, scam_check
import settings
from shared.text import fold_keep_spaces

# A Conversa da tela: a mesma ponte do WhatsApp, com a conversa de quem está logado (data/conversation_store.py). Nada sai sozinho antes do prazo
# escolhido em Opções; a tela recebe a lista e a conversa aos poucos
PAGE = 40        # as mensagens que vêm de cada vez, do fim para o começo
LIST_PAGE = 60   # e as conversas da lista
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
        n = 0
        for key, ids in conversation_store.stale(lim).items():
            conversation_store.remove(key, ids)
            n += len(ids)
        c, left = store.read_json(settings.CONVERSATIONS_FILE), 0
        for folder in ("conversas", "telegram"):
            c[folder] = zap = c.get(folder) if isinstance(c.get(folder), dict) else {}
            for k in list(zap):
                msgs = zap[k] if isinstance(zap[k], list) else []
                stays = [m for m in msgs if isinstance(m, dict) and str(m.get("em") or "") >= lim]
                left += len(msgs) - len(stays)
                if stays:
                    zap[k] = stays
                else:
                    del zap[k]
        if left:
            messages._write_conversations(c)
        n += left + message_log.remove_old(lim)
    if n:
        settings.log(f"Conversas velhas apagadas: {n}.")
    return n


def count_stale():
    """Quantas conversas da tela o prazo de agora apaga."""
    lim = _stale_limit()
    return sum(map(len, conversation_store.stale(lim).values())) if lim else 0


def _heads(key):
    """Os cabeçalhos das conversas do login, a mais recente primeiro. As paradas há mais dias que o escolhido já não aparecem."""
    return conversation_store.heads(key, _stale_limit())


def opened_conversation(key):
    cid = conversation_store.opened(key)
    h = conversation_store.head(key, cid)
    return cid if h and str(h.get("atualizada") or "") >= _stale_limit() else None


def conversation_screen(key, last=PAGE):
    """As últimas mensagens da conversa aberta agora; nova, nenhuma."""
    return conversation_store.messages(key, opened_conversation(key), last)


def conversation_page(key, seen="", start=0):
    """A conversa aberta para a tela: {conversa, mensagens: as últimas, anteriores: quantas há antes delas}. seen e start: a conversa que a tela já mostra e
    a posição da primeira mensagem dela, para quem está lendo as antigas continuar nelas."""
    cid = opened_conversation(key)
    if not cid:
        return {"mensagens": [], "conversa": None, "anteriores": 0}
    count = conversation_store.head(key, cid)["quantas"]
    message_list = conversation_store.messages(key, cid, max(PAGE, count - start if cid == seen else 0))
    return {"mensagens": message_list, "conversa": cid, "anteriores": count - len(message_list)}


def earlier_messages(key, cid, until):
    """As mensagens de antes das que a tela já tem: until é quantas faltavam."""
    if not conversation_store.head(key, cid):
        raise ValueError(GONE)
    message_list = conversation_store.messages(key, cid, PAGE, max(0, until))
    return {"mensagens": message_list, "anteriores": max(0, until - len(message_list))}


# A mensagem da IA entra na conversa com a marca `nova` (o _append_screen), que sai quando a tela da pessoa diz que a mostrou (o read_conversation).
# As de antes desta versão não têm a marca: contam como lidas
def unread(key):
    """{o id da conversa: quantas mensagens a pessoa não leu}, só as conversas que têm alguma."""
    return {h["id"]: len(h["novas"]) for h in _heads(key) if h.get("novas")}


def read_conversation(key, cid, which_ones):
    """A tela mostrou estas mensagens da conversa (`quais`: a marca de cada uma); a que chegou depois continua não lida."""
    which_ones = {q for q in which_ones if isinstance(q, str)} if isinstance(which_ones, list) else set()
    if which_ones:
        with settings.LOCK:
            conversation_store.mark_read(key, cid, which_ones)
    return {"nao_lidas": unread(key)}


# Cada letra sem acento acha as que têm: a peneira do banco, antes de dobrar o texto todo
_ACCENTED = {}
for _letter in map(chr, (*range(0xC0, 0x250), *range(0x1E00, 0x1F00))):
    if len(_plain := fold_keep_spaces(_letter)) == 1:
        _ACCENTED[_plain] = _ACCENTED.get(_plain, "") + _letter


def _word_sieve(word):
    """A expressão que acha a palavra (já sem acento nem maiúscula) no texto como foi escrito, também com o negrito do WhatsApp no meio."""
    return re.compile(r"[*_`\u0300-\u036f]*".join(f"[{re.escape(ch)}{_ACCENTED.get(ch, '')}]" for ch in word), re.I)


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


def conversations_screen(key, search="", how_many=LIST_PAGE):
    """A lista para a tela: {conversas: [{id, titulo, atualizada, mensagens: quantas, aberta}], total}, a mais recente primeiro. Com a busca, só as conversas com
    o texto no nome ou numa mensagem, sem acento nem maiúscula e com as palavras em qualquer ordem, e o `trecho` da mensagem achada (a mais recente); no lugar
    do total, mais: há outras depois destas."""
    item_list, current, how_many = _heads(key), opened_conversation(key), max(LIST_PAGE, how_many)
    q = fold_keep_spaces(" ".join(str(search or "").split()))[:80]
    if not q:
        return {"conversas": [_list_item(h, current) for h in item_list[:how_many]], "total": len(item_list)}
    out, sieves = [], [_word_sieve(p) for p in q.split()]
    for h, (_, found) in zip(item_list, conversation_store.texts(key, [h["id"] for h in item_list])):
        item, name = _list_item(h, current), fold_keep_spaces(h.get("titulo") or "Conversa")
        texts = (t for t in reversed(found) if isinstance(t, str) and all(s.search(t) for s in sieves))
        excerpt = next((tr for t in texts for tr in [_excerpt(t, q)] if tr), "")
        if not excerpt and not all(p in name for p in q.split()):
            continue
        if len(out) == how_many:
            return {"conversas": out, "mais": True}
        out.append({**item, **({"trecho": excerpt} if excerpt else {})})
    return {"conversas": out, "mais": False}


def _list_item(h, current):
    return {"id": h["id"], "titulo": h.get("titulo") or "Conversa", "atualizada": h.get("atualizada"), "mensagens": h.get("quantas") or 0, "aberta": h["id"] == current}


def _write_screen(key, item_list):
    """Troca as mensagens da conversa aberta por estas (sem nenhuma, a conversa sai)."""
    with settings.LOCK:
        cid = opened_conversation(key)
        h = conversation_store.head(key, cid)
        if cid:
            conversation_store.remove(key, [cid])
        if item_list:
            conversation_store.add(key, {**(h or conversation_store.new_head(conversation_store.title_of(item_list))), "quantas": 0, "novas": []}, item_list, opens=True)


_OPEN_ONE = object()  # _append_screen: a conversa aberta na hora de gravar


def _append_screen(key, cid, new_list):
    """As mensagens novas vão para o fim da conversa `cid` (a que estava aberta quando a pessoa mandou; `_OPEN_ONE`: a aberta agora), lida de
    novo sob a TRAVA: a pessoa pode trocar de conversa enquanto a IA pensa, por até 150 s. Sem `cid`, cria uma, que vira a aberta só se a
    pessoa não abriu outra; a apagada no meio fica apagada. Devolve {conversa, mensagens: as últimas, anteriores: quantas há antes}; a apagada, sem o id e só
    com as novas. A da IA entra como não lida."""
    new_list = [{**m, "nova": secrets.token_hex(4)} if m.get("papel") == "ia" else m for m in new_list]
    with settings.LOCK:
        current = opened_conversation(key)
        target = current if cid is _OPEN_ONE else cid
        h = conversation_store.head(key, target)
        if target and not h:
            return {"conversa": None, "mensagens": new_list, "anteriores": 0}
        h = conversation_store.add(key, h or conversation_store.new_head(conversation_store.title_of(new_list)), new_list, opens=not target and not current)
        message_list = conversation_store.messages(key, h["id"], PAGE)
        return {"conversa": h["id"], "mensagens": message_list, "anteriores": h["quantas"] - len(message_list)}


GONE = "Essa conversa não existe mais."


def _screen_now(key, how_many=LIST_PAGE):
    """A conversa aberta e a lista, para a tela trocar as duas."""
    return {**conversation_page(key), **conversations_screen(key, how_many=how_many)}


def new_conversation(key, how_many=LIST_PAGE):
    """Nova conversa: a aberta fica na lista; a próxima mensagem começa outra. A mudança esperando o "sim" sai."""
    with settings.LOCK:
        conversation_store.open_one(key, None)
    answer.store_pending("tela:" + key, None)
    return _screen_now(key, how_many)


def open_conversation(key, cid, step=0, how_many=LIST_PAGE):
    """Abre a conversa cid. step: em vez dela, a vizinha na lista (1, a mais velha seguinte; -1, a mais nova); sem vizinha, {"fim": True}. A nova, sem id, vem
    antes de todas."""
    with settings.LOCK:
        ids = [h["id"] for h in _heads(key)]
        if step:
            where = (ids.index(cid) if cid in ids else -1) + step
            if not 0 <= where < len(ids):
                return {"fim": True}
            cid = ids[where]
        if cid not in ids:
            raise ValueError(GONE)
        conversation_store.open_one(key, cid)
    answer.store_pending("tela:" + key, None)
    return _screen_now(key, how_many)


_DELETED_ONES_F = {}  # {login: (quando, a conversa, se era a aberta)}: a última apagada, para o Desfazer do aviso
UNDO_DELETE = 120  # os segundos que ela espera


def delete_conversation(key, cid, how_many=LIST_PAGE):
    with settings.LOCK:
        h, opened = conversation_store.head(key, cid), opened_conversation(key) == cid
        if h:
            _DELETED_ONES_F[key] = (time.time(), {**h, "mensagens": conversation_store.messages(key, cid)}, opened)
            conversation_store.remove(key, [cid])
    if h and opened:
        answer.store_pending("tela:" + key, None)
        round_steps.leave_round(key)  # a ronda é da conversa em que começou: apagar outra não acaba com ela
    return _screen_now(key, how_many)


def undo_delete(key, cid, how_many=LIST_PAGE):
    """O Desfazer do aviso: a conversa apagada há pouco volta para a lista e, se era a aberta e nenhuma outra abriu
    depois, para a tela."""
    when, conv, opened = _DELETED_ONES_F.get(key) or (0, {}, False)
    if conv.get("id") != cid or time.time() - when > UNDO_DELETE:
        raise ValueError(GONE)
    with settings.LOCK:
        if not conversation_store.head(key, cid):
            conversation_store.put(key, [conv], cid if opened and not opened_conversation(key) else None)
    _DELETED_ONES_F.pop(key, None)
    return _screen_now(key, how_many)


def delete_all(key):
    """Todas as conversas da tela desta pessoa saem, com uma versão guardada antes; a próxima mensagem começa outra."""
    backup.version_before("conversas")
    with settings.LOCK:
        conversation_store.remove_all(key)
    answer.store_pending("tela:" + key, None)
    return _screen_now(key)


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
                              lambda: conversation_page(key))


def round_one_time(body, person, key):
    return SCREEN_ONCE.make(("ronda", key), body.get("pedido"), lambda: round_steps.round_step(body, person, key),
                              lambda: {**conversation_page(key), "ronda": round_steps.rounds_state(key)})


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
    if store.did_not_open(settings.CONVERSATIONS_FILE) or store.did_not_open(settings.SCREEN_CHATS_FILE):  # Sem onde guardar a resposta, nem pergunta à IA
        raise backups.DataError(store.DID_NOT_OPEN_TXT)
    change_info = str(body.get("mudanca") or "")[:20]  # O código da mudança que está na tela da pessoa
    if change_info and (app_tools.YES_RE.match(text) or app_tools.NO_RE.match(text)):
        now = answer.pending_id("tela:" + key)
        last = next((m for m in reversed(item_list) if not m.get("gov")), {})  # Um e-mail que chegou depois não conta
        if now != change_info and (now or last.get("mudanca") != change_info):
            return {**conversation_page(key), "aviso": answer.SWAPPED if now else answer.NO_WAIT}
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
    return _append_screen(key, cid, [me, resp])
