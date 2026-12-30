"""Os assuntos acompanhados: o que fica guardado, a busca na hora certa e o que ela trouxe de novo. As regras são do topic_rules.py; quem pesquisa é o
ai/web_research.py.

Com sites de preferência são duas buscas: uma só neles e outra no resto da internet. O que uma IA conectada pediu espera uma pessoa conferir na tela: até lá, nada é
pesquisado."""
import re
import secrets
import threading
import time
from datetime import datetime, timedelta

from services import topic_rules as rules
from services.kept_list import KeptList

A_ROUND = 3  # assuntos por minuto
MANUAL_GAP = 60  # segundos entre duas buscas pedidas na mão
MORE = 3  # a resposta cortada pelo tamanho: até quantas vezes pede o que faltou
ON_THE_WAY = 900  # o app que caiu no meio de uma busca paga não começa outra na mesma hora
NOTICE_LASTS = 2 * 86400  # o aviso que não saiu tenta por este tempo; depois, a novidade fica só na tela
CUT = "A resposta veio cortada, e pode ter faltado alguma. Toque em Buscar agora."
FULL = "O Tavily trouxe o máximo de páginas de uma busca: pode ter mais."
BAD_FORMAT = "A IA respondeu de um jeito que o CorrerIA não entendeu."
FAILED = "A busca não deu certo."


class SearchFailed(Exception):
    """Uma frase para a tela."""


class NoMoreToday(SearchFailed):
    """O limite de pesquisas de hoje acabou."""


class FollowedTopics(KeptList):
    """research(pedido, o assunto, os endereços, desde) → {text, pages, cited}, ou SearchFailed: pedido(**como) monta o texto que vai para a IA (o ask_ai das regras).
    O resto é do KeptList."""

    LIST, NOT_THERE = "assuntos", "Esse assunto não está mais na lista."

    def __init__(self, read, write, keep, research, log=print, now=time.time):
        super().__init__(read, write, keep, log, now)
        self.research, self.turn = research, threading.Lock()  # turn: uma busca por vez

    # ---- o que fica guardado
    def _clean(self, topic):
        if not isinstance(topic.get("assunto"), str) or not topic["assunto"]:
            return None
        return {**rules.new_topic(""), **topic, "sites": [s for s in topic.get("sites") or [] if isinstance(s, dict) and s.get("endereco")]}

    def _data(self):
        d = super()._data()
        ids = {t["id"] for t in d["assuntos"]}
        return {**d, "novidades": [n for n in self._document().get("novidades") or [] if isinstance(n, dict) and n.get("id") and n.get("assunto") in ids]}

    def turn_on(self, on):
        self._choose(ligado=on is True)

    def news(self, topic_id=""):
        """As novidades de um assunto, ou de todos, da mais antiga para a mais nova."""
        return [n for n in self._data()["novidades"] if not topic_id or n["assunto"] == topic_id]

    # ---- criar, mudar, pausar
    def _checked(self, fields, before):
        """Os campos conferidos por cima dos de antes. ValueError: o que falta ou não vale."""
        given = {k: v for k, v in fields.items() if v is not None}
        out = {k: before[k] for k in ("assunto", "interessa", "sites", "cada", "dia", "hora", "recebe", "onde")}
        for key, size in (("assunto", rules.MAX_SUBJECT), ("interessa", rules.MAX_WANT)):
            if key in given:
                out[key] = " ".join(str(given[key]).split())[:size]
        if not out["assunto"]:
            raise ValueError("Escreva o assunto.")
        if "sites" in given:
            out["sites"] = self._sites(given["sites"], before["sites"])
        if "cada" in given:
            if not isinstance(given["cada"], int) or isinstance(given["cada"], bool) or not 1 <= given["cada"] <= rules.MAX_DAYS:
                raise ValueError(f"De 1 a {rules.MAX_DAYS} dias.")
            out["cada"] = given["cada"]
        if "dia" in fields:
            if fields["dia"] not in (None, *range(7)):
                raise ValueError("Escolha o dia da semana.")
            out["dia"] = fields["dia"]
        if "hora" in given:
            if not rules.HOUR.fullmatch(str(given["hora"])):
                raise ValueError("Escolha o horário.")
            out["hora"] = given["hora"]
        if "recebe" in given:
            if not isinstance(given["recebe"], list) or not all(isinstance(x, str) and re.fullmatch(r"person\.[a-z0-9_]{1,120}", x) for x in given["recebe"]):
                raise ValueError("Escolha quem recebe.")
            out["recebe"] = given["recebe"][:30]
        if "onde" in given:
            if given["onde"] not in rules.CHANNELS:
                raise ValueError("Escolha onde chega.")
            out["onde"] = given["onde"]
        return out

    @staticmethod
    def _sites(sites, before):
        known, out = {s["endereco"]: s for s in before}, {}
        for s in sites if isinstance(sites, list) else []:
            name = " ".join(str(s.get("nome") or "").split())[:rules.MAX_SITE] if isinstance(s, dict) else ""
            address = rules.domain_of(s.get("endereco")) if isinstance(s, dict) else ""
            if not address:
                raise ValueError(f"Falta o endereço de «{name}»." if name else "Esse endereço de site não vale. Escreva como exemplo.com.br.")
            out.setdefault(address, {"nome": name or address, "endereco": address, "calado": known.get(address, {}).get("calado", 0)})
        return list(out.values())

    def _room_for(self, subject, but=""):
        here = [t for t in self.items() if t["id"] != but]
        if any(rules.name_key(t["assunto"]) == rules.name_key(subject) for t in here):
            raise ValueError("Esse assunto já está na lista.")
        if not but and len(here) >= rules.MAX_TOPICS:
            raise ValueError(f"São até {rules.MAX_TOPICS} assuntos de cada vez. Apague um para pôr outro.")

    def add(self, fields, asked_by=""):
        """Passa a acompanhar; a primeira busca é na hora. asked_by: a IA conectada que pediu, e aí espera a tela."""
        if not self.is_on():
            raise ValueError(f"Acompanhar assuntos está desligado. Ligue em {rules.WHERE}.")
        now = self.now()
        topic = rules.new_topic("a" + secrets.token_hex(4), datetime.fromtimestamp(now).date().isoformat())
        topic.update(self._checked(fields, topic), proxima=now, espera=asked_by[:40])
        with self.lock:
            self._room_for(topic["assunto"])
            d = self._data()
            d["assuntos"].append(topic)
            self._write(d)
        return topic

    def edit(self, topic_id, fields, asked_by=""):
        """Outro assunto começa de novo, com uma busca na hora; o resto só acerta a próxima."""
        with self.lock:
            before = self.find(topic_id)
            after = self._checked(fields, before)
            self._room_for(after["assunto"], topic_id)
            if after["assunto"] != before["assunto"]:
                after.update(desde=datetime.fromtimestamp(self.now()).date().isoformat(), buscado=0, devendo="", trouxe=0, proxima=self.now(), falta="", falhou_desde=0)
            elif any(after[k] != before[k] for k in ("cada", "dia", "hora")) and before["buscado"]:
                after["proxima"] = rules.next_time({**before, **after}, before["buscado"])
            self._update(topic_id, self._write, {**after, **({"espera": asked_by[:40]} if asked_by else {})})
        return self.find(topic_id)

    def approve(self, topic_id):
        """A pessoa conferiu o que uma IA conectada pediu."""
        self.find(topic_id)
        self._update(topic_id, self._write, {"espera": ""})

    def pause(self, topic_id, on):
        self.find(topic_id)
        self._update(topic_id, self._write, {"pausado": on is True})

    def taste(self, news_id, taste):
        """O Gostei, o Não me interessa ou "" (tirar): vai no pedido da próxima busca. A novidade, ou ValueError."""
        if taste not in ("", *rules.TASTES):
            raise ValueError("Escolha Gostei ou Não me interessa.")
        with self.lock:
            d = self._data()
            item = next((n for n in d["novidades"] if n["id"] == news_id), None)
            if not item:
                raise ValueError("Essa novidade não está mais na lista.")
            item["gosto"] = taste
            self._keep(d)
        return item

    # ---- a busca
    def _gather(self, topic, since_day, told, sites, only):
        """(as novas, o que pode ter faltado, as páginas que a busca achou) de uma busca, nos sites de preferência ou aberta."""
        found, pages, today = [], [], datetime.fromtimestamp(self.now()).date()
        addresses = [s["endereco"] for s in sites]
        for _ in range(1 + MORE):
            known = told + found
            got = self.research(lambda known=known, **how: rules.ask_ai(topic, since_day, today, sites=addresses, told=known, tastes=told, **how), topic["assunto"], addresses, since_day)
            items, whole = rules.read_answer(got["text"])
            if items is None:
                raise SearchFailed(BAD_FORMAT)
            fresh = rules.accept(items, got["pages"], known, since_day, cited=got["cited"], sites=sites if only else ())
            found, pages = found + fresh, pages + got["pages"]
            if whole:
                return found, FULL if got.get("full") else "", pages
            if not fresh:
                break
        return found, CUT, pages

    def _look(self, topic):
        """Faz as buscas de um assunto: (as novas, os sites com a conta de cada um, o que faltou). SearchFailed quando nem a primeira deu."""
        since_day, told, sites = rules.since(topic, self.now()), self.news(topic["id"]), topic["sites"]
        only = rules.only_sites(topic["interessa"], sites)
        fresh, rest, pages = self._gather(topic, since_day, told, sites, only)
        if sites:
            quiet = rules.count_quiet(sites, pages)
            if not only:
                try:
                    more, missed, _ = self._gather(topic, since_day, told + fresh, [], False)
                    fresh, rest = fresh + more, rest or missed
                except SearchFailed as e:
                    rest = f"Faltou a busca no resto da internet. {e}"
            sites = quiet
        return sorted(fresh, key=lambda x: rules.rank(x["link"], sites)), sites, rest

    def claim(self, topic_id, by_hand=False):
        """Reserva a busca de um assunto: False quando acabou de ser feita. ValueError: o que a pessoa precisa saber antes."""
        topic = self.find(topic_id)
        if topic["espera"]:
            raise ValueError("Confira o assunto e toque em Acompanhar.")
        if by_hand and self.now() - topic["buscado"] < MANUAL_GAP:
            return False
        with self.lock:
            if topic_id in self.asking:
                raise ValueError("Esse assunto já está sendo pesquisado. Espere um pouco.")
            self.asking.add(topic_id)
        return True

    def search(self, topic_id, by_hand=False):
        """A busca já reservada."""
        try:
            with self.turn:
                self._search(self.find(topic_id), by_hand)
        finally:
            self.asking.discard(topic_id)

    def _search(self, topic, by_hand):
        now, since_day = self.now(), rules.since(topic, self.now())
        late = topic["proxima"] <= now
        if late:
            self.mark(topic["id"], proxima=now + ON_THE_WAY)
        try:
            fresh, sites, rest = self._look(topic)
        except NoMoreToday as e:
            hour, minute = map(int, topic["hora"].split(":"))
            tomorrow = (datetime.fromtimestamp(now) + timedelta(days=1)).replace(hour=hour, minute=minute, second=0, microsecond=0)
            self.mark(topic["id"], falta=str(e), amanha=True, na_mao=False, proxima=tomorrow.timestamp() if late else min(topic["proxima"], tomorrow.timestamp()))
            return
        except Exception as e:  # noqa: BLE001  o que ninguém previu também é uma falha: tenta de novo, e não a cada minuto
            if not isinstance(e, SearchFailed):
                self.log(f"{rules.TITLE}:", type(e).__name__)
            failing = topic["falhou_desde"] or now
            again = now + (86400 if now - failing >= rules.SAYS_AFTER else rules.RETRY)
            self.mark(topic["id"], falta=str(e) if isinstance(e, SearchFailed) else FAILED, amanha=False, na_mao=by_hand, falhou_desde=failing, **({"proxima": again} if late else {}))
            return
        self._save(topic["id"], fresh, sites, rest, since_day.isoformat(), now, late)

    def _save(self, topic_id, fresh, sites, rest, since_day, now, late):
        when = datetime.fromtimestamp(now).isoformat(timespec="seconds")
        news = [{"id": secrets.token_hex(4), "assunto": topic_id, **x, "em": when, "gosto": ""} for x in fresh]
        with self.lock:
            d = self._data()
            topic = next((t for t in d["assuntos"] if t["id"] == topic_id and not t["apagada"]), None)
            if not topic:  # apagado no meio da busca
                return
            quiet = {s["endereco"]: s["calado"] for s in sites}
            topic.update(buscado=now, contou_desde=since_day, devendo=since_day if rest not in ("", FULL) else "", trouxe=len(news), falta="", falhou_desde=0, na_mao=False, amanha=False, resto=rest,
                         sites=[{**s, "calado": quiet.get(s["endereco"], s.get("calado", 0))} for s in topic["sites"]])
            if late:
                topic["proxima"] = rules.next_time(topic, now)
            if news:
                waiting = topic["aviso"] or {"ids": [], "desde": since_day, "foram": []}
                topic["aviso"] = {**waiting, "ids": waiting["ids"] + [n["id"] for n in news], "foram": [x for x in waiting["foram"] if x.startswith("tg ")], "ate": now + NOTICE_LASTS}
            d["novidades"] += news
            self._keep(d)

    def note_delivery(self, topic_id, gone, done=()):
        """O que já saiu de um aviso (gone), ou as novidades que acabaram de ser avisadas (done); as que chegaram no meio do envio esperam o seguinte."""
        with self.lock:
            d = self._data()
            topic = next((t for t in d["assuntos"] if t["id"] == topic_id), None)
            waiting = topic and topic["aviso"]
            if waiting:
                left = [i for i in waiting["ids"] if i not in done]
                topic["aviso"] = {**waiting, "ids": left, "foram": [] if done else gone} if left else None
                self._keep(d)

    def due(self):
        """Os que estão na hora, o mais atrasado primeiro. Com a casa desligada na hora marcada, é uma busca só, quando ela volta."""
        now = self.now()
        return sorted((t for t in self.items() if not t["espera"] and not t["pausado"] and t["proxima"] <= now and t["id"] not in self.asking), key=lambda t: t["proxima"])

    def round(self):
        """De minuto em minuto."""
        due = self.due()[:A_ROUND] if self.is_on() else []
        for topic in due:
            try:
                if self.claim(topic["id"]):
                    self.search(topic["id"])
            except ValueError as e:  # apagado, ou buscado na mão, neste instante
                self.log(f"{rules.TITLE}:", e)
        return len(due)
