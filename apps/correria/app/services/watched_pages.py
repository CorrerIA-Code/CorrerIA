"""As páginas vigiadas: o que fica guardado, a leitura na hora certa e a comparação. As regras são do watch_rules.py; quem lê é o Leitor de página.

Primeiro o pedido simples, que não precisa de navegador. O navegador escondido só entra quando a página vem vazia ou não mostra o que a pessoa pediu, e conta
no limite do dia do Leitor. O link que uma IA conectada pediu espera uma pessoa conferir na tela: até lá, nada é aberto, nem perguntado ao DNS."""
import re
import secrets
import threading
import time
import urllib.parse
from datetime import datetime

from helpers import page_text
from integrations.page_reader import Refused, check_form
from services import page_reading, watch_rules

A_ROUND = 3  # páginas por minuto
MANUAL_GAP = 60  # segundos entre duas conferências pedidas na mão
READING = ("navegador", "vazia", "visto", "lida", "proxima", "falta", "motivo", "falhou_desde", "parou", "mudancas")  # o que uma leitura muda
UNDO_DAY = 86400  # a página apagada ainda volta pelo Desfazer
NEEDS_READER = f"Essa página só aparece num navegador. Ligue {page_reading.WHERE}."
LATER = ("ocupado", "limite")  # o leitor está com outra página, ou o limite do dia acabou: a página entra na lista e espera
NOT_THERE = "Essa página não está mais na lista."


class WatchedPages:
    """read, write e keep: o documento com as escolhas e as páginas (keep: o que muda sozinho, sem uma versão anterior a cada vez). simple(link) → {url, html}
    e browser(link) → {html}: as duas leituras, que levantam Refused; has_browser(): há quem leia num navegador; explain(página, saiu, entrou): a frase da IA."""

    def __init__(self, read, write, keep, simple, browser, has_browser, explain, log=print, now=time.time):
        self._read, self._write, self._keep, self.log, self.now = read, write, keep, log, now
        self.simple, self.browser, self.has_browser, self.explain = simple, browser, has_browser, explain
        self.lock, self.asking = threading.RLock(), set()

    # ---- as escolhas e a lista
    def _data(self):
        d = self._read()
        d = d if isinstance(d, dict) else {}
        blank = watch_rules.new_page("", "", "", "", 24, "")
        pages = [{**blank, **p} for p in d.get("paginas") or [] if isinstance(p, dict) and p.get("id") and str(p.get("link")).startswith(("http://", "https://"))]
        return {"ligado": d.get("ligado") is True, "recebe": [x for x in d.get("recebe") or [] if isinstance(x, str)][:30],
                "paginas": [p for p in pages if not p["apagada"] or self.now() - p["apagada"] < UNDO_DAY]}

    def choices(self):
        d = self._data()
        return {"ligado": d["ligado"], "recebe": d["recebe"]}

    def change(self, on=None, receivers=None):
        with self.lock:
            d = self._data()
            self._write({**d, **({"ligado": on} if isinstance(on, bool) else {}), **({"recebe": receivers} if receivers is not None else {})})

    def is_on(self):
        return self._data()["ligado"]

    def pages(self):
        return [p for p in self._data()["paginas"] if not p["apagada"]]

    def find(self, page_id):
        page = next((p for p in self.pages() if p["id"] == page_id), None)
        if not page:
            raise ValueError(NOT_THERE)
        return page

    def _update(self, page_id, save, fields):
        with self.lock:
            d = self._data()
            found = [p for p in d["paginas"] if p["id"] == page_id]
            for p in found:
                p.update(fields)
            if found:
                save(d)
        return bool(found)

    def mark(self, page_id, **fields):
        """O que o próprio CorrerIA anota numa página, como o aviso que já foi."""
        self._update(page_id, self._keep, fields)

    # ---- adicionar e apagar
    def add(self, link, name="", look="", every="dia", asked_by=""):
        """Passa a vigiar uma página, já com a primeira leitura. ValueError: o porquê de não dar. asked_by: a IA conectada que pediu; a página espera a tela."""
        if not self.is_on():
            raise ValueError(f"Vigiar páginas está desligado. Ligue em {watch_rules.WHERE}.")
        address = str(link or "").strip()
        address = check_form(address if re.match(r"(?i)[a-z][a-z0-9+.-]*:", address) else "https://" + address)[0]
        if every not in watch_rules.EVERY:
            raise ValueError("Escolha uma vez por dia ou de 6 em 6 horas.")
        look = " ".join(str(look or "").split())[:watch_rules.MAX_LOOK]
        self._room_for(address, look)
        name = " ".join(str(name or "").split())[:watch_rules.MAX_NAME]
        today = datetime.fromtimestamp(self.now()).date().isoformat()
        page = watch_rules.new_page("p" + secrets.token_hex(4), address, name, look, watch_rules.EVERY[every], today)
        if asked_by:
            page.update(espera=asked_by[:40], nome=name or urllib.parse.urlsplit(address).hostname)
        else:
            self._first_time(page)
        with self.lock:
            d = self._room_for(address, look)
            d["paginas"].append(page)
            self._write(d)
        return page

    def _room_for(self, address, look):
        d = self._data()
        here = [p for p in d["paginas"] if not p["apagada"]]
        if any(p["link"] == address and p["olhar"] == look for p in here):
            raise ValueError("Essa página já está na lista.")
        if len(here) >= watch_rules.MAX_PAGES:
            raise ValueError(f"São até {watch_rules.MAX_PAGES} páginas de cada vez. Apague uma para pôr outra.")
        return d

    def _first_time(self, page):
        """A primeira leitura, com a pessoa esperando: o que não dá é dito na hora, e a página não entra na lista. O leitor ocupado ou no fim do dia, sim."""
        title = self._look_at(page)[1]
        if page["falta"] and page["motivo"] not in LATER:
            raise ValueError(page["falta"])
        if page["vazia"] and not watch_rules.is_focused(page["olhar"]):
            raise ValueError("Essa página não tem texto para comparar.")
        page["nome"] = page["nome"] or watch_rules.short(title, watch_rules.MAX_NAME) or urllib.parse.urlsplit(page["link"]).hostname

    def approve(self, page_id):
        """A pessoa conferiu o link que uma IA conectada pediu."""
        page = self.find(page_id)
        if page["espera"]:
            self._first_time(page)
            self._update(page_id, self._write, {**page, "espera": ""})
        return self.find(page_id)

    def erase(self, page_id):
        self.find(page_id)
        self._update(page_id, self._write, {"apagada": self.now()})

    def bring_back(self, page_id):
        """O Desfazer do apagar, por um dia."""
        if not self._update(page_id, self._write, {"apagada": 0}):
            raise ValueError(NOT_THERE)

    # ---- a leitura
    def _read_page(self, page):
        """(as linhas que interessam, o título, precisou do navegador). Refused quando não dá."""
        got = self.simple(page["link"])
        seen = page_text.parse(got["html"])
        empty = page_reading.needs_browser(got["html"], seen)
        lines = watch_rules.pick(seen, page["olhar"])
        # o que a pessoa pediu e nem o navegador mostrou da última vez: não gasta o limite de novo à toa
        found = bool(lines) or not watch_rules.is_focused(page["olhar"]) or page["vazia"]
        if not empty and not page["navegador"] and (found or not self.has_browser()):
            return lines, seen.title, False
        if not self.has_browser():
            raise Refused(NEEDS_READER, "desligado")
        try:
            shown = page_text.parse(self.browser(page["link"])["html"])
        except Refused as e:
            if empty or page["navegador"] or e.reason in LATER:
                raise
            return lines, seen.title, False
        there = watch_rules.pick(shown, page["olhar"])
        needed = bool(there) or empty or page["navegador"]
        return there, (shown.title if needed else "") or seen.title, needed

    def _steady(self, page):
        """As marcas do que interessa. Sem «o que olhar», só o que se repete em duas leituras: o anúncio e a sugestão que trocam a cada visita ficam de fora."""
        looking = watch_rules.is_focused(page["olhar"])
        lines, title, browser = self._read_page(page)
        marks = watch_rules.marks_of(lines, looking)
        if looking or browser or (page["visto"] and [m for m, _ in marks] == page["visto"].get("marcas")):
            return marks, title, browser
        again = {m for m, _ in watch_rules.marks_of(self._read_page(page)[0], looking)}
        return [x for x in marks if x[0] in again], title, browser

    def _look_at(self, page):
        """Lê, compara e anota na própria página: (mudou, o título)."""
        now = self.now()
        try:
            marks, title, browser = self._steady(page)
        except Refused as e:
            page.update(falta=str(e), motivo=e.reason, falhou_desde=page["falhou_desde"] or now)
            page.update(parou=watch_rules.has_given_up(page, now), proxima=watch_rules.next_time(page, now))
            return False, ""
        same_way, before = browser == page["navegador"], page["visto"]
        page.update(navegador=browser, vazia=not marks, lida=now, falta="", motivo="", falhou_desde=0, parou=False, visto=watch_rules.keep(marks))
        page["proxima"] = watch_rules.next_time(page, now)
        if before is None or not (watch_rules.is_focused(page["olhar"]) or same_way):  # lida de outro jeito, o texto inteiro muda sem a página ter mudado
            return False, title
        gone, new, count = watch_rules.compare(before, marks)
        if not (count or new):
            return False, title
        sentence = watch_rules.needs_ai(page["olhar"]) and watch_rules.checked(self.explain(page, gone, new), gone, new) or watch_rules.say(page["olhar"], gone, new, count)
        page["mudancas"] = [*page["mudancas"], {"em": datetime.fromtimestamp(now).isoformat(timespec="minutes"), "frase": sentence, "antes": "\n".join(gone[:5]),
                                                "agora": "\n".join(new[:5])}][-watch_rules.MAX_CHANGES:]
        return True, title

    def check(self, page_id, by_hand=False):
        """Confere uma página da lista agora. ValueError: o que a pessoa precisa saber."""
        page = self.find(page_id)
        if page["espera"]:
            raise ValueError("Confira o link e toque em Vigiar.")
        if by_hand and self.now() - page["lida"] < MANUAL_GAP:
            return
        with self.lock:
            if page_id in self.asking:
                raise ValueError("Essa página já está sendo conferida. Espere um pouco.")
            self.asking.add(page_id)
        try:
            changed = self._look_at(page)[0]
        finally:
            self.asking.discard(page_id)
        self._update(page_id, self._keep, {**{k: page[k] for k in READING}, **({"avisar": True} if changed else {})})

    def round(self):
        """De minuto em minuto: as que estão na hora, a mais atrasada primeiro."""
        if not self.is_on():
            return 0
        due = sorted((p for p in self.pages() if not p["espera"] and not p["parou"] and p["proxima"] <= self.now()), key=lambda p: p["proxima"])[:A_ROUND]
        for page in due:
            try:
                self.check(page["id"])
            except ValueError as e:  # apagada, ou conferida na mão, neste instante
                self.log(f"{watch_rules.TITLE}:", e)
            except Exception as e:  # noqa: BLE001  a página que quebra a leitura não segura as outras
                self.log(f"{watch_rules.TITLE}:", type(e).__name__)
                self.mark(page["id"], proxima=self.now() + 86400)
        return len(due)
