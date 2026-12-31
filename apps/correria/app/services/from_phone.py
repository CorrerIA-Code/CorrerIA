"""O que a pessoa manda do celular para a casa."""
from shared import access_control
import contextlib
import json
import os
import re
import threading
import time
from datetime import datetime

from integrations import apps
from services import approvals
from integrations import notify_correria as notice_list
from integrations import phone_share
from shared import ws_ha
from ai import mcp_server
import context
from data import store
from integrations import home_assistant
from services import access, config, home_alerts, notices, state
from services import number_options
import settings
from board import now

# Mandar do celular para a casa (as regras são do phone_share.py). O Home Assistant avisa o que um celular compartilhou; o CorrerIA pergunta
# «Onde guardar?» no celular de quem mandou e guarda pela ferramenta do app escolhido, em nome dessa pessoa e só nos apps que ela abre.
# Nenhuma IA lê o que chegou.
PHONE_FILE = os.path.join(settings.DATA_DIR, "do_celular.json")  # fora do backup: vale por poucos dias
SENT_ITEMS = phone_share.SentItems(lambda: store.read_json(PHONE_FILE).get("itens"), lambda L: store.write_file(PHONE_FILE, json.dumps({"itens": L}, ensure_ascii=False)), days=lambda: number_options.chosen("celular_dias"))
STORE_IN = {"compras": ("economia", "Lista de compras"), "memoria": ("memoria", "MemorIA"), "quero": ("odisseia", "Quero ver")}  # na ordem dos botões
PHONE_BLOCK = "Do celular"
_listen_phone = {"linha": None}


@contextlib.contextmanager
def how_login(login):
    """Fora de um pedido da tela: só os apps que esse login abre."""
    apps.without_opening(k for k, _, _ in apps.FAMILY if not access_control.opens(settings.SHARE_DIR, k, login))
    apps.who_asks(login)
    try:
        yield
    finally:
        apps.without_opening(())
        apps.who_asks("")


def where_to_store():
    """Os lugares que valem para quem pede, na ordem: [{id, app, nome}]."""
    enabled = {a["app"] for a in context.APPS.item_list() if a.get("ferramentas")}
    return [{"id": k, "app": app, "nome": name} for k, (app, name) in STORE_IN.items() if app in enabled]


def phone_dialogs():
    """Os apps cuja janela de cadastro abre com o nome já escrito (o janela_com do integracao.json deles): [{v, app, nome}]."""
    kinds, out = {"cronologia": "evento", "resolvia": "item"}, []
    for a in home_assistant.add_with_screen():
        t = kinds.get(a["app"])
        if t and a["ligado"] and a["tela"] and "nome" in (store.read_json(os.path.join(settings.SHARE_DIR, a["app"], "integracao.json")).get("janela_com") or []):
            out += [{"v": f"{a['app']}:{t}", "app": a["app"], "nome": n["nome"]} for n in a["novos"] if n["tipo"] == t]
    return out


def phone_screen(login):
    """Mais › Do celular."""
    with contextlib.suppress(OSError):
        listen_phone()
    return {"itens": [{"id": x["id"], "nome": x["nome"], "url": x["url"], "site": phone_share.site(x["url"]), "texto": x["texto"], "em": datetime.fromtimestamp(x["em"]).isoformat(timespec="seconds")}
                      for x in SENT_ITEMS.is_waiting(login)], "onde": where_to_store(), "janelas": phone_dialogs()}


def _login_folks(login):
    """A pessoa desse login, com os celulares dela; None sem ela."""
    return next((p for p in notices.people_with_phone(True) if login and p["usuario"] == login), None)


def _phone_notice(x, title, text, buttons_=None, subject="celular"):
    """Manda, ou troca, o aviso em cada celular de quem mandou. Algum foi?"""
    me, url, was_done = _login_folks(x["login"]), state.shortcut(), False
    for cel in (me or {}).get("celulares") or []:
        body = notice_list.body(title, text, f"correria-celular-{x['id']}", url and access.ACCESS.can(x["login"]) and f"{url}/celular/{x['id']}" or None, group="correria-celular", channel=phone_share.TITLE)
        if buttons_:
            body["data"].update(importance="high", priority="high", ttl=0, actions=home_alerts.BUTTONS.new_ones(subject, x["id"], buttons_, {x["login"]: {"id": me["id"], "nome": me["nome"]}},
                                                  time.time() + ((number_options.chosen("celular_dias") or 365) * 86400 if subject == "celular" else phone_share.UNDO_UNTIL)))
        was_done = mcp_server.send_for_approval(cel, body, phone_share.TITLE) or was_done
    return was_done


def arrived_from_phone(event):
    """O evento do Home Assistant: guarda, acha o nome e pergunta onde guardar."""
    came = phone_share.read(event)
    if not came or not config.load_config()["mandar_on"]:
        return None
    if not _login_folks(came["login"]):
        settings.log(f"{phone_share.TITLE}: o login que mandou não é de uma pessoa da casa no Home Assistant.")
        return None
    x = SENT_ITEMS.by({**came, "nome": phone_share.name(came)})
    if not x:
        return None
    if x["url"]:  # o título da página diz melhor o que é; se ela não abre, fica o nome que veio do celular
        page_no = phone_share.open_(x["url"])
        x = SENT_ITEMS.do_change(x["id"], nome=phone_share.name(came, page_no), receita=page_no.get("receita", False)) or x
    with how_login(x["login"]):
        where = where_to_store()
    _phone_notice(x, "📥 Onde guardar?", x["nome"], {o["id"]: o["nome"] for o in where})
    return x


def store_from_phone(mid, login, where, name=""):
    """Guarda no app escolhido, em nome de quem mandou. Devolve o item com o feito: {onde, nome, dito, desfaz?}. ValueError com o motivo."""
    with SENT_ITEMS.only_one(mid):
        x = SENT_ITEMS.item(mid, login)
        if not x or x.get("feito"):
            raise ValueError("Isso já foi guardado ou saiu da lista.")
        app = next((a for a in context.APPS.item_list() if a.get("ferramentas") and a["app"] == STORE_IN.get(where, ("",))[0]), None)
        if not app:
            raise ValueError("Esse módulo não está ligado ao CorrerIA.")
        x = {**x, "nome": phone_share.clean_name(name) or x["nome"]}
        me = next((p for p in home_assistant.ha_people() if p.get("usuario") == login), None)

        def use(tool, args):
            return context.APPS.use(app, tool, args, {"id": me["id"], "nome": me["nome"]} if me else {}, "CorrerIA", 40)
        try:
            done = {"compras": _in_list, "memoria": _in_a_sheet, "quero": _do_not_want_to_see}[where](x, app, use)
        except apps.ToolError as e:  # «Falta a chave…» é das Configurações de lá
            raise ValueError(f"{app['nome']}: {e}") from e
        except apps.AppError as e:
            raise ValueError(f"O {app['nome']} não respondeu. Tente de novo.") from e
        done = {"onde": where, "nome": x["nome"], **done, "em": time.time()}
        if done.get("desfaz"):
            done["desfaz"] = [app["app"], *done["desfaz"]]
        home_alerts.BUTTONS.remove("celular", mid)
        return SENT_ITEMS.do_change(mid, feito=done) or {**x, "feito": done}


def _in_list(x, app, use):
    already = "já está na lista" in use("por_na_lista", {"produto": x["nome"]})
    return {"dito": "Já estava na lista de compras" if already else "Foi para a lista de compras", **({} if already else {"desfaz": ["tirar_da_lista", {"produto": x["nome"]}]})}


def _in_a_sheet(x, app, use):
    """Uma folha nova com o nome, o link e o texto; de uma receita, com a Receita da internet ligada no MemorIA, a receita inteira."""
    def creates(block):
        if x.get("receita") and (app.get("recursos") or {}).get("receita"):
            try:
                return use("receita_do_link", {"url": x["url"], "bloco": block}), "A receita foi para o MemorIA"
            except apps.ToolError as e:  # o site não deixou ler: vai a folha com o link
                if "Bloco não encontrado" in str(e):
                    raise
        return use("nova_folha", {"bloco": block, "texto": phone_share.sheet(x)}), "Foi para o MemorIA"
    for block in dict.fromkeys((config.load_config()["mandar_bloco"] or PHONE_BLOCK, PHONE_BLOCK)):  # o escolhido pode ter saído do MemorIA
        try:
            txt, spoken = creates(block)
            break
        except apps.ToolError as e:
            if "Bloco não encontrado" not in str(e):
                raise
    else:  # a primeira vez
        use("novo_bloco", {"nome": PHONE_BLOCK})
        txt, spoken = creates(PHONE_BLOCK)
    m = re.search(r"\bid: (\w+)\s*$", txt)
    return {"dito": spoken, **({"desfaz": ["apagar_folha", {"folha": m[1]}]} if m else {})}


def _do_not_want_to_see(x, app, use):
    name, year = phone_share.title_and_year(x["nome"])
    txt = use("adicionar", {"nome": name, "situacao": "quero", **({"ano": year} if year else {})})
    m = re.search(r"- (t\w+) \| (.+?)(?: · |$)", txt)
    found = {"nome": m[2][:120]} if m else {}  # o nome certo, com o ano, como está no OdisseIA
    already = txt.startswith("Já está")
    return {**found, "dito": "Já estava no OdisseIA" if already else "Foi para o Quero ver", **({} if already or not m else {"desfaz": ["apagar", {"titulo": m[1]}]})}


def back_from_phone(mid, login):
    """O Desfazer: tira do app e o item volta a esperar."""
    with SENT_ITEMS.only_one(mid):
        f = (SENT_ITEMS.item(mid, login) or {}).get("feito") or {}
        if f.get("onde") == "":  # saiu da lista pelo X
            return SENT_ITEMS.do_change(mid, feito=None)
        app_id, tool, args = f.get("desfaz") or (None, None, None)
        app = next((a for a in context.APPS.item_list() if app_id and a.get("ferramentas") and a["app"] == app_id), None)
        if not app:
            raise ValueError("Não dá mais para desfazer por aqui.")
        try:
            context.APPS.use(app, tool, args, {}, "CorrerIA", 40)
        except apps.ToolError as e:
            raise ValueError(str(e)) from e
        except apps.AppError as e:
            raise ValueError(f"O {app['nome']} não respondeu. Tente de novo.") from e
        home_alerts.BUTTONS.remove("celular-desfazer", mid)
        return SENT_ITEMS.do_change(mid, feito=None)


def answer_from_phone(mid, which, person):
    """O toque num dos botões do aviso: guarda e troca o aviso pelo que houve, com o Desfazer."""
    login = next((p["usuario"] for p in home_assistant.ha_people() if p["id"] == person["id"]), "")
    x = SENT_ITEMS.item(mid, login)
    if not x:
        return
    with how_login(login):
        try:
            f = store_from_phone(mid, login, which)["feito"]
        except ValueError as e:
            _phone_notice(x, "📥 Não guardei", f"{x['nome']}\n{e}", {o["id"]: o["nome"] for o in where_to_store()})
            return
    _phone_notice(x, f"📥 {f['dito']}", f["nome"], {"desfazer": "Desfazer"} if f.get("desfaz") else None, "celular-desfazer")


def undo_from_phone(mid, which, person):
    login = next((p["usuario"] for p in home_assistant.ha_people() if p["id"] == person["id"]), "")
    with how_login(login):
        x = SENT_ITEMS.item(mid, login)
        try:
            x = back_from_phone(mid, login) or x
        except ValueError as e:
            if x:
                _phone_notice(x, "📥 Não desfiz", f"{x['nome']}\n{e}")
            return
        _phone_notice(x, "📥 Desfeito. Onde guardar?", x["nome"], {o["id"]: o["nome"] for o in where_to_store()})


def phone_post(p, c, login):
    """As rotas da tela Do celular; cada login só mexe no dele."""
    mid = str(c.get("id") or "")
    if p == "/api/celular/guardar":
        f = store_from_phone(mid, login, c.get("onde"), c.get("nome") if isinstance(c.get("nome"), str) else "")["feito"]
        close_from_phone(mid, login)
        return {**phone_screen(login), "dito": f["dito"], "desfaz": bool(f.get("desfaz"))}
    if p == "/api/celular/voltar":
        back_from_phone(mid, login)
        return phone_screen(login)
    if p == "/api/celular/tirar":  # o X; o que foi para a janela de outro app também sai por aqui
        x = SENT_ITEMS.item(mid, login)
        if x and not x.get("feito"):
            SENT_ITEMS.do_change(mid, feito={"onde": "", "nome": x["nome"], "em": time.time()})
            close_from_phone(mid, login)
        return phone_screen(login)
    return None


def close_from_phone(mid, login):
    """Resolvido na tela: a pergunta sai dos celulares, e os botões dela não valem mais."""
    home_alerts.BUTTONS.remove("celular", mid)
    for cel in (_login_folks(login) or {}).get("celulares") or []:
        mcp_server.send_for_approval(cel, approvals.remove(f"correria-celular-{mid}"), phone_share.TITLE)


def memoria_blocks():
    """Os blocos para o «Onde vão as folhas»: [{id, nome}]."""
    a = next((x for x in context.APPS.item_list() if x["app"] == "memoria" and x.get("ferramentas")), None)
    if not a:
        return []
    d = now._read_json(context.APPS.use(a, "resumo", {}, {}, "CorrerIA", 20, maximum=None))
    return [{"id": b["id"], "nome": b["nome"]} for b in (d.get("blocos") if isinstance(d, dict) else None) or [] if isinstance(b, dict) and b.get("id") and b.get("nome")]


def listen_phone():
    """De pé enquanto a chave está ligada; liga de novo quando a conexão cai."""
    if not settings.TOKEN or not config.load_config()["mandar_on"]:
        return
    with settings.LOCK:
        if _listen_phone["linha"] and _listen_phone["linha"].is_alive():
            return
        _listen_phone["linha"] = threading.Thread(target=_phone_loop, daemon=True)
        _listen_phone["linha"].start()


def _phone_loop(snooze=time.sleep):
    silenced = False

    def follows():
        return config.load_config()["mandar_on"]

    def arrived(ev):  # abrir a página demora: quem ouve segue ouvindo
        threading.Thread(target=lambda: mcp_server._try(lambda: arrived_from_phone(ev)), daemon=True).start()
    while follows():
        try:
            ws_ha.listen(settings.HA_WS, settings.TOKEN, phone_share.EVENT, lambda: None, arrived, follows)
            silenced = False
        except Exception as e:  # noqa: BLE001 (o Home Assistant reiniciou)
            if not silenced:
                settings.log(f"{phone_share.TITLE}: a conexão com o Home Assistant caiu:", repr(e))
            silenced = True
            snooze(5)
