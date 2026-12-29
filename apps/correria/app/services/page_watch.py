"""As páginas vigiadas na tela, no aviso do celular e de minuto em minuto. O que fica guardado e a leitura são do watched_pages.py."""
import time
from datetime import datetime

from ai import ai_correria as ia
from ai import central
from integrations.page_reader import Refused
from services import config, government_emails, notices, state, tracking, watch_rules
import context
import settings

GROUP, OPENS = "correria-paginas", "/paginas"
_notice = {"again": 0.0}  # o aviso que o Home Assistant não aceitou: de novo depois desta hora


# ------------------------------------------------------------ as leituras e a frase
def read_simple(link):
    return context.CENTRAL.pages.read_simple(link)


def read_in_browser(link):
    """Pelo Leitor de página, no limite do dia do CorrerIA."""
    try:
        return context.CENTRAL.read_page(central.HERE, link, config.ler_config())
    except central.Recusa as e:
        raise Refused(str(e), "limite") from None


def has_browser():
    return context.CENTRAL.pages.is_on()


def explain(page, gone, new):
    """A frase da IA da casa sobre o que mudou, sem ferramenta nenhuma; "" sem IA ou sem resposta: vale a frase pronta."""
    try:
        said = government_emails.ia_dos_emails(watch_rules.ask_ai(page["olhar"], gone, new), watch_rules.EXPLAIN, "mudanca", "mudança numa página")
    except ia.ErroIA as e:
        settings.log(f"{watch_rules.TITLE}: a IA não disse o que mudou:", e.tecnico)
        return ""
    return (said or {}).get("frase") or ""


# ------------------------------------------------------------ a tela
def card():
    """O que o /api/estado diz: ligado e quem recebe."""
    return context.WATCHED.choices()


def on_screen():
    """Mais › Páginas vigiadas: cada uma com a frase, o grupo e as últimas mudanças, da mais nova para a mais antiga."""
    t = context.WATCHED
    now, stamp = t.now(), lambda s: datetime.fromtimestamp(s).isoformat(timespec="minutes") if s else ""
    return {"itens": [{"id": p["id"], "nome": p["nome"], "link": p["link"], "olhar": p["olhar"], "cada": p["cada"], "grupo": watch_rules.group(p, now), "frase": watch_rules.phrase(p, now),
                       "conferida": stamp(p["lida"]), "parou": p["parou"], "mudancas": p["mudancas"][::-1]} for p in t.pages()], "maximo": watch_rules.MAX_PAGES}


def _test_notice(user_id):
    me = notices._meu_celular(user_id)
    if not notices.mandar_aviso(me["celulares"], "🔎 " + watch_rules.TITLE, "Teste: é assim que chega o aviso de uma página que mudou.", "correria-pagina-teste", grupo=GROUP,
                                canal=watch_rules.TITLE, abrir=OPENS):
        raise ValueError("O Home Assistant não aceitou o aviso.")


def _change(body, person):
    receivers = body.get("recebe")
    if receivers is not None and (not isinstance(receivers, list) or not all(isinstance(x, str) and settings.PESSOA_RE.match(x) for x in receivers)):
        raise ValueError("Escolha quem recebe.")
    if body.get("ligado") is True and receivers is None and person["id"] and not context.WATCHED.choices()["recebe"]:  # começa com quem ligou
        receivers = [person["id"]]
    context.WATCHED.change(body.get("ligado"), receivers)


def answer(path, body, person, user_id):
    """As rotas /api/paginas/…; quem abre o CorrerIA pode. O mudar devolve o estado da tela, e as outras, a lista."""
    t, action, page_id = context.WATCHED, path.rsplit("/", 1)[-1], str(body.get("id") or "")
    if action == "mudar":
        _change(body, person)
        return state.estado(user_id or "_")
    if action == "testar":
        _test_notice(user_id)
        return {"ok": True}
    if action == "adicionar":
        page = t.add(body.get("link"), body.get("nome"), body.get("olhar"), body.get("cada") or "dia")
        return dict(on_screen(), dito=f"Vigiando {page['nome']}. {watch_rules.now_says(page)}".strip())
    if action == "conferir":
        t.check(page_id, by_hand=True)
    elif action == "vigiar":
        t.approve(page_id)
    elif action == "apagar":
        t.erase(page_id)
    elif action == "trazer-de-volta":
        t.bring_back(page_id)
    else:
        raise LookupError("Não achei.")
    return on_screen()


# ------------------------------------------------------------ de minuto em minuto
def notify(moment=None):
    """O aviso de cada página que mudou, de dia e no máximo um por dia para cada uma: a mudança de depois espera o dia seguinte. Sem quem receba, não espera."""
    t, moment = context.WATCHED, moment or datetime.now()
    changed = [p for p in t.pages() if p["avisar"]]
    if not changed:
        return
    people = t.choices()["recebe"]
    if not (settings.TOKEN and people):
        for p in changed:
            t.mark(p["id"], avisar=False)
        return
    today = moment.date().isoformat()
    due = [p for p in changed if p["avisou"] != today]
    if not due or not tracking.is_awake(moment) or moment.timestamp() < _notice["again"]:
        return
    phones = list(dict.fromkeys(x for p in notices.pessoas_com_celular(True) if p["id"] in people for x in p["celulares"]))
    for p in due:
        title, text = watch_rules.notice(p)
        if phones and not notices.mandar_aviso(phones, title, text, f"correria-pagina-{p['id']}", grupo=GROUP, canal=watch_rules.TITLE, abrir=OPENS):
            _notice["again"] = moment.timestamp() + notices.DE_NOVO_CADA
            return
        t.mark(p["id"], avisar=False, avisou=today)


def tick():
    if context.WATCHED.is_on():
        context.WATCHED.round()
        notify()


def loop():
    while True:
        try:
            tick()
        except Exception as e:  # noqa: BLE001
            settings.log(f"{watch_rules.TITLE}:", type(e).__name__)
        time.sleep(60)
