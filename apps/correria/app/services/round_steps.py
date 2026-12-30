"""As rondas: a que está em andamento, o editor e os passos."""
import json
import os
import re
import threading
import time
from datetime import datetime

from services import year_correria as year
from services import data_panel as backups
from ai import ai_correria as ia
from reports import report_correria as report
from services import rounds
from integrations import whatsapp
from ai import answer, app_tools, mcp_server, screen_chat
import context
from data import store
from services import config, home_alerts, incoming, notices, number_options
import settings
from shared import safe_files

# A ronda em andamento de cada login fica na memória e, no fim de cada passo, no arquivo. Cada etapa entra na conversa como uma mensagem da
# pessoa (só o rótulo: "Ronda da casa · Sala · Tarefas (1 de 4)") e a resposta da IA, que leu o app e faz a pergunta; o que a pessoa
# responder segue pela Conversa de sempre, com o «sim» antes de qualquer mudança.
ACTIVE_ROUNDS = {}
# O app reinicia no meio de uma ronda (uma atualização, a luz que caiu) e ela continua de onde parou, na tela e no WhatsApp. O arquivo é só do
# momento: fora do Exportar e do backup (copias.ARQUIVOS; no do Home Assistant, o backup_exclude)
ROUND_NOW_FILE = os.path.join(settings.DATA_DIR, "ronda_agora.json")
ROUND_HOURS = 12  # ao abrir o app, a parada há mais que isso sai (a do WhatsApp e a do Telegram, o WA_ROUND_HOURS)
LOCK_NOW = threading.Lock()


def store_round(key):
    """O fim de um passo: a ronda desta chave vai para o arquivo como está; a que acabou sai dele. Gravada só com a pergunta já na
    conversa: se o app fecha com a IA pensando, ela volta na etapa que a pessoa está lendo."""
    with LOCK_NOW:
        every_one, r = store.read_json(ROUND_NOW_FILE), ACTIVE_ROUNDS.get(key)
        if r:
            r["em"] = time.time()
            every_one[key] = r
        else:
            every_one.pop(key, None)
        _write_now(every_one)


def _write_now(every_one):
    if not every_one:
        return safe_files.delete(ROUND_NOW_FILE)
    try:
        store.write_file(ROUND_NOW_FILE, json.dumps(every_one, ensure_ascii=False))
    except OSError as e:  # o disco cheio não para a ronda: ela segue na memória
        settings.log("Rondas: não consegui guardar a que está em andamento.", e)
    return None


def leave_round(key):
    """A ronda em andamento desta chave acaba."""
    if ACTIVE_ROUNDS.pop(key, None) is not None:
        store_round(key)


def finish_rounds():
    """Todas acabam: uma ronda mudou no editor ou os dados foram trocados por outros."""
    with LOCK_NOW:  # um passo que termina neste instante não põe de volta no arquivo as que acabaram
        ACTIVE_ROUNDS.clear()
        safe_files.delete(ROUND_NOW_FILE)


def back_rounds(now=None):
    """Ao abrir o app: as rondas em andamento continuam de onde pararam. Saem as paradas há mais de ROUND_HOURS e as que não
    existem mais; de uma que mudou na versão nova, ficam as etapas que existem."""
    now, stays = time.time() if now is None else now, {}
    for key, r in (store.read_json(ROUND_NOW_FILE) if config.enabled_rounds() else {}).items():
        try:
            stages = [(n, e) for n, e in enumerate(r["etapas"]) if rounds.stage_of(r["id"], e)]
            if stages and now - r["em"] <= (incoming.WA_ROUND_HOURS if key.startswith(("wa:", "tg:")) else ROUND_HOURS) * 3600:
                stays[key] = {"id": r["id"], "onde": str(r["onde"]), "i": min(sum(n < r["i"] for n, _e in stages), len(stages) - 1),
                               "etapas": [e for _n, e in stages], "opcoes": [str(x) for x in r["opcoes"]], "em": r["em"]}
        except (KeyError, TypeError):
            continue  # não é uma ronda daqui
    ACTIVE_ROUNDS.update(stays)
    with LOCK_NOW:
        _write_now(stays)
    if stays:
        settings.log(f"Rondas: {len(stays)} em andamento {'continua' if len(stays) == 1 else 'continuam'} de onde {'parou' if len(stays) == 1 else 'pararam'}.")


# As rondas que a pessoa criou ou mudou, em /data/rondas_minhas.json; o rondas.montar põe por cima das daqui. avancado: o modo avançado
# (escrever o que a IA lê e criar etapas livres), desligado de início.
MINE_FILE = os.path.join(settings.DATA_DIR, "rondas_minhas.json")
MY_LOCK = threading.Lock()


def read_mine():
    m = store.read_json(MINE_FILE)
    return {"avancado": m.get("avancado") is True, "rondas": m.get("rondas") if isinstance(m.get("rondas"), dict) else {}}


def build_rounds():
    rounds.build(read_mine())


def _readings():
    """As ferramentas de leitura ligadas agora, para as etapas livres: {id: {app, nome_app, titulo}} (sem as que pedem arquivo)."""
    return {f["id"]: {"app": f["app"]["app"], "nome_app": f["app"]["nome"], "titulo": f["titulo"]}
            for f in context.TOOL_DEF.every_one() if not f["grava"] and not f.get("anexo") and not f["app"].get("mcp")}


def _inventory(person=None):
    """O resumo do InventarIA, ou {} sem ele."""
    try:
        return rounds._resumo_inventaria(context.TOOL_DEF, context.TOOL_DEF.every_one(), person)
    except Exception:  # noqa: BLE001
        return {}


def home_rooms(person=None, inv=None):
    """Os nomes dos cômodos do InventarIA (para o Quando perguntar de uma etapa), ou [] sem ele. inv: o resumo já lido."""
    inv = _inventory(person) if inv is None else inv
    return [str(c.get("nome")) for c in inv.get("comodos") or [] if isinstance(c, dict) and c.get("nome")][:60]


def switched_on(inv=None):
    """so_com -> a opção de que a etapa depende está ligada no módulo dela? A mesma regra do rounds.available, para o editor da tela e o da IA."""
    item_list = context.APPS.item_list()
    is_enabled = rounds.with_resources(rounds.options(_inventory() if inv is None else inv) | rounds.app_options(context.TOOL_DEF), item_list)
    return lambda only_with: rounds.is_valid(only_with, is_enabled, item_list)


def round_editor():
    m, every_one = read_mine(), context.TOOL_DEF.every_one()
    ids, inv = {f["id"] for f in every_one}, _inventory()
    is_on = switched_on(inv)
    return {"avancado": m["avancado"], "rondas": rounds.to_editor(ids, is_on), "comodos": home_rooms(inv=inv),
            "catalogo": [dict(c, ligada=all(f in ids for f in (c["precisa"], *c["tambem"])) and is_on(c["so_com"])) for c in rounds.catalog()],
            "leituras": [dict(v, id=k) for k, v in sorted(_readings().items(), key=lambda kv: (kv[1]["nome_app"], kv[1]["titulo"]))] if m["avancado"] else [],
            "max": {"pergunta": rounds.MAX_QUESTION, "pedido": rounds.MAX_REQUEST, "quando": rounds.MAX_WHEN, "objetivo": rounds.MAX_GOAL}}


def edit_rounds(c):
    """{acao: salvar, ronda: {id?, nome, onde, etapas}} | {acao: apagar | restaurar, id} | {acao: avancado, liga}."""
    action = str(c.get("acao") or "")
    with MY_LOCK:
        m = read_mine()
        if action == "avancado":
            m["avancado"] = c.get("liga") is True
        elif action == "salvar":
            r = c.get("ronda") if isinstance(c.get("ronda"), dict) else {}
            rid = str(r.get("id") or "")
            if rid and rid not in rounds.ROUNDS:
                raise ValueError("Essa ronda não existe mais.")
            has_when = r.get("onde") is True and any(isinstance(x, dict) and str(x.get("quando") or "").strip() for x in r.get("etapas") or [])
            new_one = rounds.check_round(r, m["rondas"].get(rid), m["avancado"], _readings() if m["avancado"] else None,
                                         home_rooms() if has_when else None)
            if not rid:  # A resposta do Salvar se perdeu e a pessoa tocou de novo: é a mesma ronda, não outra igual
                rid = next((k for k, v in m["rondas"].items() if k not in rounds.DEFAULT and v == new_one), "")
            if not rid:
                rid = rounds.new_id(set(rounds.ROUNDS) | set(m["rondas"]))
            m["rondas"][rid] = new_one
            if rid in rounds.DEFAULT and m["rondas"][rid].get("resumo") == rounds.DEFAULT[rid]["resumo"]:
                m["rondas"][rid].pop("resumo")  # o objetivo igual ao de fábrica não fica guardado: segue o do app
        elif action in ("apagar", "restaurar"):
            rid = str(c.get("id") or "")
            if rid not in m["rondas"] or (action == "apagar") != (rid not in rounds.DEFAULT):
                raise ValueError("Essa ronda não existe mais.")
            m["rondas"].pop(rid)
        else:
            raise ValueError("Pedido inválido.")
        store.write_file(MINE_FILE, m)
        build_rounds()
    if action != "avancado":  # a ronda em andamento era a que acabou de mudar: acaba
        finish_rounds()
    return round_editor()
TIME_RE = re.compile(r"^([01]\d|2[0-3]):(00|30)$")
ROUNDS_LOCK = threading.Lock()
_KEPT_ROUNDS = {}  # {o banco como estava: o histórico}: a tela pergunta por ele várias vezes por minuto, e com anos de rondas ler tudo pesa


def _kept_history():
    """Tudo o que está guardado, também das rondas que o módulo não conhece agora."""
    stamp = store.DATABASE.stamp()
    if stamp is None or stamp not in _KEPT_ROUNDS:
        h = store.read_json(settings.ROUNDS_FILE).get("historico")
        kept = [x for x in h if isinstance(x, dict) and x.get("em")] if isinstance(h, list) else []
        _KEPT_ROUNDS.clear()
        if stamp is None or store.did_not_open(settings.ROUNDS_FILE):
            return kept
        _KEPT_ROUNDS[stamp] = kept
    return _KEPT_ROUNDS[stamp]


def rounds_history():
    return [x for x in _kept_history() if x.get("ronda") in rounds.ROUNDS]


def available_rounds(person=None):
    """O rondas.disponiveis, com os cômodos das rondas de antes (os mais recentes primeiro) para quando o InventarIA não responde."""
    return rounds.available(context.TOOL_DEF, person, from_before=[x.get("onde") for x in reversed(rounds_history())])


def apps_without_answer():
    """Os apps ligados no CorrerIA que não responderam na última leitura das ferramentas (os nomes)."""
    return [a["nome"] for a in context.TOOL_DEF.apps.item_list() if a.get("ferramentas") and a["app"] in context.TOOL_DEF.errors]


def note_round(rid, where, person, questions):
    """Uma ronda concluída vai para o histórico."""
    with ROUNDS_LOCK:
        h = [*_kept_history(), {"ronda": rid, "onde": where, "em": settings.now_iso(), "pessoa": str((person or {}).get("nome") or ""), "perguntas": questions}]
        notified = store.read_json(settings.ROUNDS_FILE).get("avisado")
        store.write_file(settings.ROUNDS_FILE, {"historico": h, **({"avisado": notified} if notified else {})})


def _days_since(iso, now=None):
    try:
        return max(0, ((now or datetime.now()).date() - datetime.fromisoformat(str(iso)).date()).days)
    except ValueError:
        return None


def latest_rounds(rid="casa", now=None):
    """{cômodo: há quantos dias foi a última ronda concluída ali}."""
    out = {}
    for x in rounds_history():
        d = _days_since(x["em"], now) if x.get("ronda") == rid and x.get("onde") else None
        if d is not None:
            out[x["onde"]] = d if x["onde"] not in out else min(out[x["onde"]], d)
    return out


def last_round(rid, now=None):
    """Há quantos dias foi a última vez desta ronda (em qualquer cômodo), ou None."""
    days = [d for d in (_days_since(x["em"], now) for x in rounds_history() if x.get("ronda") == rid) if d is not None]
    return min(days) if days else None


def latest_of_all(now=None):
    """{id da ronda: {cômodo, ou "" numa ronda sem cômodo: há quantos dias}}."""
    out = {}
    for x in rounds_history():
        d = _days_since(x["em"], now)
        if d is not None:
            r, k = out.setdefault(x["ronda"], {}), str(x.get("onde") or "")
            r[k] = d if k not in r else min(r[k], d)
    return out


def round_jumps(now=None):
    """{ronda: {cômodo, ou "" numa ronda sem cômodo: há quantos dias foi pulada}}."""
    out = {}
    for rid, v in (store.read_json(settings.JUMPS_FILE) or {}).items():
        days = {str(k): d for k, d in ((k, _days_since(x, now)) for k, x in (v if isinstance(v, dict) else {}).items()) if d is not None}
        if days:
            out[rid] = days
    return out


def _with_jump(d, p):
    """Os dias que contam para o prazo: os da última vez feita ou, mais recente, os do pulo."""
    return p if d is None or (p is not None and p < d) else d


def skip_round(body, now=None):
    """A ronda (ou os cômodos dela) que
    vence hoje passa a contar o prazo de hoje, sem ser feita; o histórico e o «feita há…» ficam como estão."""
    rid = str(body.get("ronda") or "")
    due_date = config.load_config()["ronda_prazos"].get(rid, 0)
    if rid not in rounds.ROUNDS or not due_date:
        raise ValueError("Esta ronda não tem prazo: não há o que pular.")
    where = body.get("onde") if isinstance(body.get("onde"), list) else [""]
    last, pul = latest_of_all(now).get(rid, {}), round_jumps(now).get(rid, {})
    are_due = [o for o in where[:50] if isinstance(o, str) and _with_jump(last.get(o), pul.get(o)) == due_date]
    if not are_due:
        raise ValueError("Esta ronda não vence hoje.")
    when = (now or datetime.now()).isoformat(timespec="seconds")
    everything = store.read_json(settings.JUMPS_FILE) or {}
    everything.setdefault(rid, {}).update({o: when for o in are_due})
    everything = {r: {k: x for k, x in v.items() if (_days_since(x, now) or 0) <= 400} for r, v in everything.items() if isinstance(v, dict)}
    store.write_file(settings.JUMPS_FILE, {r: v for r, v in everything.items() if v})
    return {"ok": True, "pulados": are_due, "volta": due_date, "pulos": round_jumps(now)}


def rounds_with_due_date(devs_list, now=None):
    """Cada ronda no seu prazo: [{ronda, nome, onde, dias, prazo, atrasada}], também as em dia (o «3 de 6» do Relatório). Numa ronda por
    cômodo, cada cômodo; um que nunca teve só conta depois da primeira vez dessa ronda. Numa sem cômodo, a própria ronda (onde ""),
    também quando nunca foi feita: o aviso só existe porque a pessoa ligou. A pulada conta do pulo."""
    due_dates, out, jumps = config.load_config()["ronda_prazos"], [], round_jumps(now)
    for x in devs_list or []:
        limit = due_dates.get(x["id"], 0)
        if not limit:
            continue
        pul = jumps.get(x["id"], {})
        if x.get("sem_onde"):
            days = {"": _with_jump(last_round(x["id"], now), pul.get(""))}
        else:
            last = latest_rounds(x["id"], now)
            days = {c: _with_jump(last.get(c), pul.get(c)) for c in (x.get("onde") or [])} if last else {}
        out += [{"ronda": x["id"], "nome": x["nome"], "onde": c, "dias": d, "prazo": limit, "atrasada": d is None or d > limit}
                for c, d in days.items()]
    return out


def all_late(devs_list, now=None):
    """[{ronda, nome, onde, dias, prazo}]: das rondas com prazo, as que passaram dele."""
    return [{k: v for k, v in x.items() if k != "atrasada"} for x in rounds_with_due_date(devs_list, now) if x["atrasada"]]


def round_names():
    return {rid: r.get("nome") or rid for rid, r in rounds.ROUNDS.items()}


def home_year(which="", money=False):
    """O ano da casa: o que cada app conta do ano e, com as Rondas ligadas, as feitas aqui. dinheiro: com os valores
    em reais (a chave da tela). ValueError: o ano não existe."""
    n = year.check(which)
    c = config.load_config()
    from_here = year.own(rounds_history(), round_names(), n) if c["rondas_on"] and c["ia_on"] else None
    return context.YEAR.all_items(n, money, from_here)


def report_rounds_data(person, date_range="30d", round_id="", src="", until="", how_many=0):
    """Dados do relatório das rondas (histórico, atrasadas, por ronda, por cômodo e por pessoa). de e ate (AAAA-MM-DD):
    as datas do período «outro»; how_many: quantas do histórico vêm, quando a pessoa pediu mais."""
    history_log = rounds_history()
    if store.did_not_open(settings.ROUNDS_FILE):  # Com o arquivo das rondas sem abrir, o relatório sairia de uma casa sem nenhuma feita
        raise backups.DataError(store.DID_NOT_OPEN_TXT)
    devs_list = available_rounds(person) if context.TOOL_DEF.has() else []
    c = config.load_config()
    names = round_names()
    return report.report_data(
        history_log, devs_list, rounds_with_due_date(devs_list), due_dates=c.get("ronda_prazos"), rounds_names=names,
        date_range=date_range or "30d", round_id=round_id or "", src=src, until=until, how_many=how_many,
    )


def rounds_state(key, person=None, list_items=False):
    """{ativa: a ronda em andamento ou None, rondas: as que dá para fazer (só com listar: chama o InventarIA)}."""
    r = ACTIVE_ROUNDS.get(key)
    active = None
    if r:
        e = rounds.stage_of(r["id"], r["etapas"][r["i"]])
        active = {"id": r["id"], "nome": rounds.ROUNDS[r["id"]]["nome"], "onde": r["onde"], "n": r["i"] + 1, "total": len(r["etapas"]),
                 "etapa": e["titulo"], "grupo": e["grupo"], "app": e["nome_app"]}
    last = latest_rounds()
    c = config.load_config()
    out = {"ativa": active, "feitos": [c_ for c_, d in last.items() if d == 0], "ultimas": last, "avisar_dias": c["ronda_dias"],
           "ultimas_de": latest_of_all(), "prazos": c["ronda_prazos"], "pulos": round_jumps()}
    if list_items:
        out["rondas"] = available_rounds(person) if context.TOOL_DEF.has() else []
        out["sem_resposta"] = apps_without_answer()
        out.update(notices._overdue_for_screen(all_late(out["rondas"])))
    return out


def round_step(body, person, key):
    """Começar, ir para a próxima etapa, voltar ou sair de uma ronda. Devolve a conversa e o estado da ronda."""
    action = str(body.get("acao") or "")
    r = ACTIVE_ROUNDS.get(key)
    if action == "sair":
        leave_round(key)
        return {**screen_chat.conversation_page(key), "ronda": rounds_state(key)}
    if action == "iniciar":
        if not config.enabled_rounds():
            raise ValueError("As rondas estão desligadas: ligue em Mais › Configurações › Opções.")
        rid = str(body.get("ronda") or "")
        where = " ".join(str(body.get("onde") or "").split())[:60]
        disp = next((x for x in available_rounds(person) if x["id"] == rid), None) if context.TOOL_DEF.has() else None
        if not disp:
            raise ValueError(f"Esta ronda não está disponível. {app_tools.ENABLE_APPS}")
        if disp["sem_onde"]:
            where = ""
        elif not where or (disp["onde"] and where not in disp["onde"]):
            raise ValueError("Escolha o cômodo.")
        # O Quando perguntar de cada etapa: as que não valem neste cômodo ficam de fora
        stages = [e["id"] for e in disp["etapas"] if rounds.valid_at(rounds.stage_of(rid, e["id"]), where)]
        if not stages:
            raise ValueError("Nenhuma pergunta desta ronda vale neste cômodo.")
        r = ACTIVE_ROUNDS[key] = {"id": rid, "onde": where, "i": 0, "etapas": stages, "opcoes": disp["opcoes"]}
    elif not r:
        raise ValueError("Nenhuma ronda em andamento.")
    elif action == "proxima":
        if r["i"] + 1 >= len(r["etapas"]):  # a última etapa: o cômodo fica feito e a ronda espera o próximo
            leave_round(key)
            name = rounds.ROUNDS[r["id"]]["nome"]
            page = screen_chat._append_screen(key, screen_chat._OPEN_ONE, [
                {"papel": "eu", "texto": f"{r['onde'] or name} · concluída", "em": settings.now_iso(), "ronda": True},
                {"papel": "ia", "texto": "Ronda concluída. Quando quiser, escolha o próximo cômodo." if r["onde"] else f"{name} concluída.",
                 "em": settings.now_iso(), "app": "CorrerIA", "app_id": "_ia"}])
            note_round(r["id"], r["onde"], person, len(r["etapas"]))
            threading.Thread(target=lambda: mcp_server._try(home_alerts.round_ended, r["id"], r["onde"], person), daemon=True).start()
            est = rounds_state(key, person, list_items=True)
            if r["onde"]:
                est["proximo"] = r["id"]  # a tela abre a escolha do próximo cômodo
            return {**page, "ronda": est}
        r["i"] += 1
    elif action == "voltar":
        r["i"] = max(0, r["i"] - 1)
    else:
        raise ValueError("acao vale iniciar, proxima, voltar ou sair.")
    answer.store_pending("tela:" + key, None)  # mudou de etapa: o que esperava o «sim» da anterior não vale mais
    cid = screen_chat.opened_conversation(key)  # a etapa vai para esta conversa, mesmo que a pessoa abra outra no meio
    item_list = screen_chat.conversation_screen(key)
    hist = [{"papel": m.get("papel"), "texto": screen_chat._ai_text(m)} for m in item_list][-number_options.chosen("conversa_mensagens"):]  # O texto de um e-mail não vai
    label_text, text, names, confirm, link = _round_stage(r, "tela:" + key, hist, person, "correria", "CorrerIA")
    me = {"papel": "eu", "em": settings.now_iso(), "ronda": True, "texto": label_text}
    ia_msg = {"papel": "ia", "texto": whatsapp.to_whatsapp(text), "em": settings.now_iso(), "app": ", ".join(names) or "CorrerIA", "app_id": "_ia"}
    if confirm:
        ia_msg.update(confirmar=True, **screen_chat._change_entry())
    if link:
        ia_msg["abrir"] = link
    page = screen_chat._append_screen(key, cid, [me, ia_msg])
    store_round(key)
    return {**page, "ronda": rounds_state(key)}


def _round_stage(r, ai_key, hist, person, channel, client):
    """A etapa de agora de uma ronda (r muda: as etapas que saem com o TOTAL 0): (o rótulo, o texto, os apps, espera o sim, o link do Abrir). A mesma
    para a tela, o WhatsApp e o Telegram."""
    eid, total = r["etapas"][r["i"]], len(r["etapas"])
    ped = rounds.request(r["id"], eid, r["onde"], context.TOOL_DEF.every_one(), r["i"] + 1, total, r.get("opcoes") or ())
    stage = rounds.stage_of(r["id"], eid)
    if ped is None:  # a etapa só pergunta: sem a IA, na hora
        text, names, confirm = rounds.tidy("", r["id"], eid, r["onde"]), [stage["nome_app"]], False
    else:
        resp = answer.answer_ai(ai_key, ped, hist, person, channel, client, focus={stage["app"]})
        text, names, confirm = resp if resp is not None else ("", [stage["nome_app"]], False)
        if str(text or "").strip() in ia.FAILED_MSG:
            # A IA não conseguiu ler o app; a etapa é um guia e segue com a pergunta (e o Abrir no app). E com a linha do app que diz que a leitura
            # não deu (rondas.vazio)
            settings.log(f"Ronda: a IA não leu o {stage['nome_app']} na etapa {eid}: {text}")
            text, names, confirm = "", [stage["nome_app"]], False
        did_find, text = rounds.total(text)  # Sem nada ali, as perguntas que não fazem sentido saem
        # O que o app diz se a resposta não deixar texto (da etapa que leu); sem IA nenhuma (resp None), a etapa é só o guia
        no_text = rounds.empty(r["id"], eid, did_find) if resp is not None else None
        r["etapas"] = rounds.nothing_to_ask(r["id"], r["etapas"], r["i"], did_find)
        merge = rounds.merge_with(r["id"], r["etapas"], r["i"], did_find)
        if merge is not None:  # Nada ali: a pergunta seguinte do grupo vem na mesma mensagem (a etapa que leu sai)
            r["etapas"] = r["etapas"][:r["i"]] + r["etapas"][merge:]
            eid = r["etapas"][r["i"]]
            stage = rounds.stage_of(r["id"], eid)
        text = rounds.tidy(text, r["id"], eid, r["onde"], ask=merge is not None or not (did_find == 0 and stage.get("se_tem")), empty=no_text)
        text = rounds.and_more(text, did_find)
    # O botão embaixo da mensagem abre o app da etapa, já no lugar. Só na etapa que leu o app e mostrou o que há lá; numa pergunta só, não
    link = rounds.open_(r["id"], eid, r["onde"], {a["app"]: a.get("painel") for a in context.APPS.item_list()}) if ped is not None else None
    return rounds.label(r["id"], eid, r["onde"], r["i"] + 1, len(r["etapas"])), text, names, confirm, link
