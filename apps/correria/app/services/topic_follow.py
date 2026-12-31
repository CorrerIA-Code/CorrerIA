"""Os assuntos acompanhados na tela, nos avisos do celular e do Telegram e de minuto em minuto. O que fica guardado e a busca são do followed_topics.py."""
import http.client
import threading
import time
from datetime import datetime

from ai import ai_correria as ia
from ai import web_research
from helpers import messengers
from integrations import home_assistant, telegram
from services import config, followed_topics, home_alerts, messages, notices, state, tracking
from services import topic_rules as rules
import context
import settings

GROUP, OPENS, BUTTON = "correria-assuntos", "/assuntos", "assunto"
BUTTONS = {"gostei": "Gostei", "dispenso": "Não me interessa"}
BUTTON_LASTS = 7 * 86400
FIELDS = ("assunto", "interessa", "sites", "cada", "dia", "hora", "recebe", "onde")
_again = {}  # {assunto: a hora de tentar de novo o aviso que não saiu}


# ------------------------------------------------------------ a pesquisa
def research(*asked):
    """A do web_research, com os erros que o followed_topics entende."""
    try:
        return web_research.research(*asked)
    except web_research.DayIsOver as e:
        raise followed_topics.NoMoreToday(str(e)) from None
    except ia.AiError as e:
        raise followed_topics.SearchFailed(str(e)) from None


def start(topic_id, by_hand=False):
    """Busca agora, sem segurar quem pediu: a tela mostra «Buscando…», e o aviso sai como sempre. False: acabou de buscar."""
    goes = context.TOPICS.claim(topic_id, by_hand)
    if goes:
        threading.Thread(target=_search, args=(topic_id, by_hand), daemon=True).start()
    return goes


def _search(topic_id, by_hand):
    try:
        context.TOPICS.search(topic_id, by_hand)
        notify()
    except ValueError as e:  # apagado neste instante
        settings.log(f"{rules.TITLE}:", e)


# ------------------------------------------------------------ a tela
def is_on():
    return context.TOPICS.is_on() and config.load_config()["ia_on"]


def card():
    """O que o /api/estado diz: ligado e se há quem pesquise."""
    return {"ligado": context.TOPICS.is_on(), "pesquisa": bool(web_research.who_searches())}


def _telegram():
    """{pessoa: a conta} de quem recebe pelo Telegram; None com ele desligado."""
    return {who: p["id"] for who, p in context.TELEGRAM.read()["people"].items()} if config.load_config()["telegram_on"] and context.TELEGRAM.bot() else None


def on_screen():
    """Mais › Assuntos acompanhados: cada um com a frase, o grupo e as novidades, da mais nova para a mais antiga."""
    # quem está sendo buscado, antes de ler as novidades: a busca que acabasse no meio saía como parada, com a lista de antes, e a tela não perguntava mais
    t, asking = context.TOPICS, set(context.TOPICS.asking)
    now, stamp = t.now(), lambda s: datetime.fromtimestamp(s).isoformat(timespec="minutes") if s else ""
    who, by_telegram = web_research.who_searches(), _telegram()
    news = sorted(t.news(), key=lambda n: n["em"], reverse=True)  # na mesma busca, a ordem dela: os sites de preferência primeiro
    items = [{**{k: p[k] for k in ("id", *FIELDS, "pausado", "resto", "trouxe")}, "sites": [{"nome": s["nome"], "endereco": s["endereco"], "calado": s.get("calado", 0) >= rules.QUIET_SEARCHES} for s in p["sites"]],
              "so_sites": rules.only_sites(p["interessa"], p["sites"]), "grupo": rules.group(p, now), "frase": rules.phrase(p, now, p["id"] in asking), "buscando": p["id"] in asking,
              "quando": rules.every_says(p), "buscado": stamp(p["buscado"]), "proxima": stamp(p["proxima"]),
              "novidades": [{k: n[k] for k in ("id", "nome", "porque", "link", "quando", "em", "gosto")} for n in news if n["assunto"] == p["id"]]} for p in t.items()]
    return {"itens": items, "quem": web_research.NAMES.get(who, ""), "falta": "" if who else web_research.NO_SEARCH,
            "telegram": None if by_telegram is None else sorted(by_telegram)}


def _test_notice(user_id):
    me = notices._my_phone(user_id)
    if not notices.send_notice(me["celulares"], "📰 " + rules.TITLE, "Teste: é assim que chega o que saiu de novo num assunto.", "correria-assunto-teste", group=GROUP, channel=rules.TITLE, open_=OPENS):
        raise ValueError("O Home Assistant não aceitou o aviso.")


def find_site(name, subject):
    """O site que a pessoa pôs em Sites de preferência: {nome, endereco}; endereco "" quando a IA não sabe, e aí a pessoa escreve."""
    name = " ".join(str(name or "").split())[:rules.MAX_SITE * 4]
    if not name:
        raise ValueError("Escreva o nome ou o endereço do site.")
    address = rules.domain_of(name)
    if not address:
        try:
            address = web_research.site_address(name, subject)
        except ia.AiError as e:  # sem a IA, a pessoa ainda pode escrever o endereço
            settings.log(f"{rules.TITLE}: a IA não disse o endereço do site:", e.technical)
    return {"nome": address if rules.domain_of(name) else name[:rules.MAX_SITE], "endereco": address}


def answer(path, body, person, user_id):
    """As rotas /api/assuntos/…; quem abre o CorrerIA pode. O mudar devolve o estado da tela, o site e o testar, o que fizeram, e as outras, a lista."""
    t, action, topic_id = context.TOPICS, path.rsplit("/", 1)[-1], str(body.get("id") or "")
    if action == "mudar":
        t.turn_on(body.get("ligado"))
        return state.app_state(user_id or "_")
    if action == "testar":
        _test_notice(user_id)
        return {"ok": True}
    if action == "site":
        return find_site(body.get("nome"), body.get("assunto"))
    if action == "salvar":
        fields = {k: body[k] for k in FIELDS if k in body}
        if topic_id:
            t.edit(topic_id, fields)
        else:
            topic_id = t.add({"recebe": [person["id"]] if person["id"] else [], **fields})["id"]
    elif action == "buscar":
        start(topic_id, by_hand=True)
    elif action == "acompanhar":
        t.approve(topic_id)
    elif action in ("pausar", "voltar"):
        t.pause(topic_id, action == "pausar")
    elif action == "apagar":
        t.erase(topic_id)
    elif action == "trazer-de-volta":
        t.bring_back(topic_id)
    elif action == "gosto":
        t.taste(topic_id, str(body.get("gosto") or ""))
    else:
        raise LookupError("Não achei.")
    if action in ("salvar", "acompanhar", "voltar") and any(p["id"] == topic_id for p in t.due()):  # sem esperar o minuto
        start(topic_id)
    return on_screen()


# ------------------------------------------------------------ o Gostei e o Não me interessa fora da tela
def tapped(taste, news_id):
    """O toque no Telegram: a frase que aparece por um instante."""
    try:
        context.TOPICS.taste(news_id, taste)
    except ValueError as e:
        return str(e)
    return "Anotado para a próxima busca."


def answer_button(news_and_person, taste, _person):
    """O toque no aviso do celular."""
    tapped(taste, news_and_person.split(" ")[0])


# ------------------------------------------------------------ os avisos
def _to_phones(topic, news, waiting, people, gone):
    """O aviso nos celulares de quem recebe; com uma novidade só, com os botões dela. False se algum não saiu."""
    title, text = rules.notice(topic, news, waiting["desde"])
    for p in people:
        for phone in p["celulares"]:
            if f"cel {phone}" in gone:
                continue
            buttons = ()
            if len(news) == 1 and p["usuario"]:
                buttons = home_alerts.BUTTONS.new_ones(BUTTON, f"{news[0]['id']} {p['id']}", BUTTONS, {p["usuario"]: {"id": p["id"], "nome": p["nome"]}}, time.time() + BUTTON_LASTS)
            if not notices.send_notice([phone], title, text, f"correria-assunto-{topic['id']}", group=GROUP, channel=rules.TITLE, open_=OPENS, buttons=buttons):
                return False
            gone.append(f"cel {phone}")
    return True


def _to_telegram(topic, news, waiting, accounts, gone):
    """O título e uma mensagem por novidade, com os botões dela; só o título toca. False se alguma não saiu."""
    bot, title = context.TELEGRAM.bot(), rules.title(topic, len(news), waiting["desde"])
    for person, account in accounts.items():
        to = messengers.telegram_address(account)
        steps = [(f"tg {person} titulo {len(news)}", lambda to=to: bot.send_text(to, f"*{title}*"))]
        steps += [(f"tg {person} {n['id']}", lambda to=to, n=n: bot.send_buttons(to, rules.message(n), [(f"{key}:{n['id']}", name) for key, name in BUTTONS.items()], silent=True)) for n in news]
        try:
            for key, send in steps:
                if key not in gone:
                    send()
                    gone.append(key)
        except telegram.TelegramError as e:
            settings.log(f"{rules.TITLE} (Telegram):", e.technical)
            if e.code != 403:  # a pessoa bloqueou o bot: não adianta tentar de novo
                return False
            continue
        messages.record("enviada", next((p["nome"] for p in home_assistant.ha_people() if p["id"] == person), person), title, channel="telegram")
    return True


def _deliver(topic, waiting):
    """Tudo o que falta de um aviso. False: tenta de novo daqui a pouco."""
    news = [n for n in context.TOPICS.news(topic["id"]) if n["id"] in waiting["ids"]]
    if not news or not topic["recebe"]:
        return True
    by_telegram, gone, done = _telegram(), waiting["foram"], True
    try:
        if by_telegram is not None and topic["onde"] != "celular":
            done = _to_telegram(topic, news, waiting, {p: a for p, a in by_telegram.items() if p in topic["recebe"]}, gone)
        if settings.TOKEN and (by_telegram is None or topic["onde"] != "telegram"):  # com o Telegram desligado depois, o aviso vai para o celular
            done = _to_phones(topic, news, waiting, [p for p in notices.people_with_phone(True) if p["id"] in topic["recebe"]], gone) and done
    except (OSError, http.client.HTTPException, ValueError) as e:
        settings.log(f"{rules.TITLE}: o aviso não saiu:", type(e).__name__)
        return False
    return done


def notify(moment=None):
    """Os avisos que faltam, de dia ou na hora que a pessoa escolheu."""
    t, moment = context.TOPICS, moment or datetime.fromtimestamp(context.TOPICS.now())
    with _notifying:
        for topic in t.items():
            waiting = topic["aviso"]
            if not waiting or moment.timestamp() < _again.get(topic["id"], 0) or not (tracking.is_awake(moment) or moment.hour == int(topic["hora"][:2])):
                continue
            done = _deliver(topic, waiting)
            if done or moment.timestamp() > waiting["ate"]:
                _again.pop(topic["id"], None)
                t.note_delivery(topic["id"], [], waiting["ids"])
            else:
                _again[topic["id"]] = moment.timestamp() + notices.AGAIN_EVERY
                t.note_delivery(topic["id"], waiting["foram"])


_notifying = threading.Lock()  # a busca pedida na mão e a de minuto em minuto não mandam o mesmo aviso duas vezes


def tick():
    if is_on():
        context.TOPICS.round()
        notify()


def loop():
    while True:
        try:
            tick()
        except Exception as e:  # noqa: BLE001
            settings.log(f"{rules.TITLE}:", type(e).__name__)
        time.sleep(60)
