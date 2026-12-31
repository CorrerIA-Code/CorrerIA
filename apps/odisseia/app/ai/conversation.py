"""A Conversa: as mensagens, as confirmações e o ler um texto colado."""
import base64
import json
import re
from datetime import datetime

from ai import tools_odisseia as tools
from ai import ai_odisseia as IA
from shared import ai_memory
from services import title_rules as R
from shared import only_once
from ai import requests_odisseia as requests
from data import store
from integrations import home_assistant
from services import covers
from services import search
import settings
from shared import chat_turns
from shared.ai_answer import extract_json
from shared.text import fold_symbols
from shared.text_sizes import NAME, TEXT


PER_SCREEN = 60  # as mensagens que vão de uma vez para a tela: as de antes, no Mensagens anteriores dela


def read_conversation():
    try:
        c = store.DATABASE.read("conversa")
    except (OSError, ValueError):
        c = {}
    msgs = [m for m in c.get("mensagens") or [] if isinstance(m, dict) and m.get("papel") in ("eu", "ia")]
    pend = c.get("pendente") if isinstance(c.get("pendente"), list) and c.get("pendente") else None
    return {"mensagens": msgs, "pendente": pend}


def for_screen(c, upto=None):
    """A Conversa como a tela pede: as últimas PER_SCREEN mensagens ou, com upto, as de antes daquela; em `antes`, quantas ficaram para trás."""
    end = len(c["mensagens"]) if upto is None else max(0, min(upto, len(c["mensagens"])))
    start = max(0, end - PER_SCREEN)
    return {**c, "mensagens": c["mensagens"][start:end], "antes": start}


def write_conversation(c):
    store.DATABASE.write("conversa", c)
    return c


def who_converses(user_id):
    pid = home_assistant.me(user_id)
    return pid, next((p["nome"] for p in home_assistant.people_list() if p["id"] == pid), "")


def _conversation_photo(an):
    """Uma foto mandada na Conversa: ((bytes, tipo), a miniatura ou None)."""
    if not isinstance(an, dict) or an.get("tipo") not in requests.PHOTO_KINDS:
        raise ValueError("Mande uma foto (JPG, PNG ou WebP).")
    try:
        b = base64.b64decode(str(an.get("b64") or ""), validate=True)
    except ValueError as e:
        raise ValueError("Não consegui ler a foto.") from e
    if not b or len(b) > requests.MAX_PHOTO:
        raise ValueError("A foto não veio ou é grande demais.")
    m = an.get("mini")
    return (b, an["tipo"]), (m if isinstance(m, str) and m.startswith("data:image/") and len(m) <= 16000 else None)


# Com a resposta perdida no caminho (o celular bloqueou com a IA pensando, a rede trocou), a tela manda de novo com o mesmo número: a mensagem não
# entra em dobro na conversa nem vai duas vezes à IA, e o Sim não diz que não há o que fazer
CONVERSATION_ONCE = only_once.Once()


def talk_once(body, user_id):
    return CONVERSATION_ONCE.make("conversa", body.get("pedido"), lambda: talk(body, user_id), read_conversation)


def confirm_once(body, user_id):
    return CONVERSATION_ONCE.make("sim", body.get("pedido"), lambda: confirm(body.get("sim") is True, user_id), read_conversation)


def talk(body, user_id):
    """Uma mensagem da Conversa (o texto e, se houver, as fotos) e a resposta da IA; uma mudança espera o Sim.
    As fotos em anexos; o anexo de uma foto só continua valendo."""
    requests.needs_ai()
    text = str(body.get("texto") or "").strip()
    if len(text) > TEXT:
        raise ValueError(f"A mensagem vai até {TEXT} letras, e a sua tem {len(text)}. Mande em duas.")
    item_list = body.get("anexos")
    if item_list is None:
        item_list = [body["anexo"]] if isinstance(body.get("anexo"), dict) else []
    if not isinstance(item_list, list):
        raise ValueError("Mande as fotos numa lista.")
    read_items = [_conversation_photo(an) for an in item_list]
    photos, minis = [f for f, _ in read_items], [m for _, m in read_items if m]
    if not text and not photos:
        raise ValueError("Escreva o que quer perguntar.")
    pid, name = who_converses(user_id)
    my_msg = {"papel": "eu", "texto": text, "em": settings.now_iso(), **({"foto": True} if photos else {}),
              **({"fotos": len(photos)} if len(photos) > 1 else {}), **({"mini": minis[0]} if minis else {}),
              **({"minis": minis} if len(minis) > 1 else {})}
    with requests.CONVERSATION_LOCK:
        history_log = read_conversation()["mensagens"] + [my_msg]
        occasion = requests.CONVERSATION_TURN["n"]
    # a IA responde fora da trava, porque leva minutos: a Nova conversa, o Sim e o Não e o Apagar tudo não esperam por ela
    try:
        r = requests.agent(pid).answer(chat_turns.last_that_fit(history_log, lambda m: len(str(m.get("texto") or ""))), {"id": pid, "nome": name}, datetime.now(), photos or None)
        ia_msg, pend = {"papel": "ia", "texto": r["resposta"], "em": settings.now_iso(), **({"sim": True} if r["pendente"] else {}),
                        **({"caminhos": r["caminhos"]} if r.get("caminhos") else {})}, r["pendente"] or None
    except IA.AiError as e:
        ia_msg, pend = {"papel": "ia", "texto": str(e), "em": settings.now_iso(), "erro": True}, None
    with requests.CONVERSATION_LOCK:
        c = read_conversation()
        if requests.CONVERSATION_TURN["n"] != occasion:  # a Nova conversa (ou o Apagar tudo) no meio: a resposta não volta para a conversa nova
            return c
        for m in c["mensagens"]:
            m.pop("sim", None)  # outra mensagem descarta a mudança que esperava o Sim
        c["mensagens"] += [my_msg, ia_msg]
        c["pendente"] = pend
        return write_conversation(c)


PART_LINES, PART_CHARS = 30, 4_000  # o pedaço de uma mensagem comprida que a IA lê por vez: cada nome ainda vai à busca


def text_part(text):
    """(o começo do texto, que cabe num pedido, o resto): em linhas inteiras; uma linha enorme, em palavras inteiras."""
    lines, size, n = text.split("\n"), 0, 0
    while n < len(lines) and n < PART_LINES and size + len(lines[n]) <= PART_CHARS:
        size += len(lines[n]) + 1
        n += 1
    if n:
        return "\n".join(lines[:n]).strip(), "\n".join(lines[n:]).strip()
    at = lines[0].rfind(" ", 1, PART_CHARS)
    at = at if at > 0 else PART_CHARS
    return text[:at].strip(), text[at:].strip()


def read_titles(body):
    """O Colar mensagem e o
    Ler com IA do Adicionar, como nos outros apps. A IA só diz os nomes (e o tipo e o ano, se der); cada um vai à busca de
    sempre (TMDB, IGDB, livros) e volta como um resultado dela, para a pessoa pôr na lista pelas capas. Nada grava aqui.
    Uma mensagem comprida é lida em pedaços, um por pedido: a tela manda o resto.
    -> {resultados, nao_achei, resto?}"""
    requests.needs_ai()
    text, rest = text_part(str(body.get("texto") or "").strip())
    item_list = body.get("anexos") or []
    if not isinstance(item_list, list):
        raise ValueError("Mande as fotos numa lista.")
    photos = [_conversation_photo(an)[0] for an in item_list]
    if not text and not photos:
        raise ValueError("Cole a mensagem ou escolha uma foto.")
    kinds = R.enabled_kinds(store.read())
    names = {"filme": "filmes", "serie": "séries", "jogo": "jogos", "livro": "livros"}
    instr = (f"Ache os títulos de {', '.join(names[t] for t in kinds if t in names)} "
             + ("citados na mensagem abaixo" if text else "que aparecem na foto (capas, pôsteres, caixas, lombadas, telas)")
             + ". Responda só com JSON: {\"titulos\": [{\"tipo\": \"" + "|".join(kinds) + "\", \"nome\": \"o nome do título\", "
             "\"ano\": o ano ou null}]}, todos, sem repetir. Nada inventado: sem título, a lista vazia."
             + (f"\n\nMensagem:\n{text}" if text else ""))
    task = "foto_titulos" if photos else "mensagem"
    if requests.simulated(bool(photos)):  # a IA simulada: cada linha da mensagem é um nome; a foto, um jogo de exemplo
        data = {"titulos": [{"nome": x.strip(" -•*")} for x in text.splitlines() if x.strip(" -•*")] if text else [{"tipo": "jogo", "nome": "Ilha dos Ventos"}]}
        requests.USAGE.record(task, len(instr), len(json.dumps(data)), 0.0, None, ia="ai_task.simulada")
    else:
        data = extract_json(requests.ai_call(task, instr, "fotos" if photos else "conversa", photos or None))
    request_list, seen_items = [], set()
    for x in (data.get("titulos") if isinstance(data.get("titulos"), list) else []):
        name = " ".join(str((x or {}).get("nome") or "").split())[:NAME] if isinstance(x, dict) else ""
        if len(name) < 2 or fold_symbols(name) in seen_items:
            continue
        seen_items.add(fold_symbols(name))
        kind = x.get("tipo") if x.get("tipo") in kinds else ""
        year = x.get("ano") if isinstance(x.get("ano"), int) and not isinstance(x.get("ano"), bool) else None
        request_list.append((name, kind, year))
    results, no, refs = [], [], set()
    for name, kind, year in request_list:
        try:
            did_find = tools.best([r for r in search.fetch(name, kind) if r["tipo"] in R.KINDS], name, kind or None, year)
        except covers.ERRORS:
            did_find = None
        key = did_find and (did_find["tipo"], json.dumps(R.ref(did_find), sort_keys=True))
        if not did_find:
            no.append(name)
        elif key not in refs:
            refs.add(key)
            results.append(did_find)
    return {"resultados": results, "nao_achei": no, **({"resto": rest} if rest else {})}


def confirm(yes, user_id):
    """O Sim (faz as mudanças, pelas mesmas ferramentas) ou o Não da mudança que a IA propôs."""
    pid, name = who_converses(user_id)
    with requests.CONVERSATION_LOCK:
        c = read_conversation()
        pend = c["pendente"]
        if not pend:
            raise ValueError("Nada esperando o Sim.")
        c["pendente"] = None
        for m in reversed(c["mensagens"]):
            if m.pop("sim", None):
                m["decidido"] = "sim" if yes else "nao"
                break
        if not yes:
            c["mensagens"].append({"papel": "ia", "texto": "Tudo bem, não mudei nada.", "em": settings.now_iso()})
            return write_conversation(c)
        done, failures = [], []
        for p in pend:
            args = p.get("argumentos") if isinstance(p.get("argumentos"), dict) else {}
            if p.get("ferramenta") == "lembrar":
                try:
                    ai_memory.remember(args.get("fato"), "OdisseIA", name, requests.MEMORY_FILE)
                    done.append(f"Guardei na Memória da IA: {str(args.get('fato') or '').strip()}")
                except ValueError as e:
                    failures.append(f"{p.get('resumo') or 'Lembrar'}: {e}")
                continue
            t, error = requests.use_in_conversation(str(p.get("ferramenta") or ""), args, pid)
            t = re.sub(r"\bt[0-9a-f]{8}\s*\|\s*", "", t)  # os ids são para a IA, não para a pessoa
            (failures if error else done).append(f"{p.get('resumo')}: {t}" if error else t.split("\n")[0][:300])
        text = ("Feito:\n" + "\n".join(f"- {x}" for x in done) if done else "") + \
            (("\n\n" if done else "") + "Não deu:\n" + "\n".join(f"- {x}" for x in failures) if failures else "")
        c["mensagens"].append({"papel": "ia", "texto": text, "em": settings.now_iso(), **({"erro": True} if failures and not done else {})})
        return write_conversation(c)


def new_conversation():
    with requests.CONVERSATION_LOCK:
        requests.CONVERSATION_TURN["n"] += 1
        return write_conversation({"mensagens": [], "pendente": None})


def memory_change(body, user_id):
    if body.get("acao") == "apagar":
        ai_memory.forget(body.get("id"), requests.MEMORY_FILE)
    else:
        ai_memory.remember(body.get("texto"), "OdisseIA", who_converses(user_id)[1], requests.MEMORY_FILE)
    return {"lista": ai_memory.read(requests.MEMORY_FILE), "max": ai_memory.MAX_SENTENCES}
