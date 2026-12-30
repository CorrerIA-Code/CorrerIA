"""A volta pelas telas e janelas de um módulo, com o navegador, para o tools/options_off.py: abre a casa inventada, vira as chaves, toca no que há e anota o que está à vista."""
import collections
import contextlib
import gzip
import hashlib
import json
import re
import sys
import time
from pathlib import Path

from options_off_code import APPS, ROOT, Source, plain, says, title, vocabulary

sys.path.append(str(ROOT / "site" / "demo"))
PAGE = ROOT / "tools" / "options_off_page.js"
LIVE = ("correria", "odisseia")  # sem prévia própria: na demonstração, uma chave virada não muda o que o servidor responde
TABS = ("Integrações", "Opções")
SIZE, PHONE = {"width": 1280, "height": 900}, {"width": 390, "height": 844}
MOST_TAPS, TAPS_PER_SCREEN, MOST_WINDOWS = 150, 18, 25
NOT_A_SCREEN = re.compile(r"\d+$|recolher|abrir o menu|mais$|mês |próximo |anterior", re.I)  # no menu, o que não leva a uma tela: o calendário pequeno, o que encolhe a barra
# o que não se toca: apaga, sai da página, só guarda ou fecha
LEAVE = re.compile(r"^(apagar|excluir|remover|sair|restaurar|importar|baixar|exportar|criar backup|imprimir|compartilhar|copiar|trazer de volta|tentar de novo|abrir tudo|fechar|voltar|cancelar|ir para o começo|"
                   r"salvar|enviar|concluir|confirmar|recarregar|desconectar|conectar|pular|‹|escolher arquivo|mais, |menos, )", re.I)


class Walk:
    """Uma volta por todas as telas e janelas: o que há em cada uma e o que respondeu a cada toque."""

    def __init__(self, page, source):
        self.page, self.source = page, source
        self.screens, self.replies, self.roots, self.trail = {}, [], [], {}
        self.done, self.alike, self.limit = set(), collections.Counter(), MOST_TAPS

    def js(self, what, arg=None):
        return self.page.evaluate(f"(a) => window.__off.{what}(a)", arg)

    def shut(self):
        if not self.js("close"):
            for _ in range(3):
                self.page.keyboard.press("Escape")
                self.js("settle", 300)
                if not self.js("state")["windows"]:
                    return

    def go(self, way):
        self.shut()
        return all(self.js("tapName", [name, k == 0]) for k, name in enumerate(way))

    def keep(self, way, where=""):
        self.js("openAll")
        self.screens[" › ".join(way) + where] = self.js("read")
        self.trail[" › ".join(way) + where] = way

    def wanted(self, target, way):
        """Se vale tocar: o botão que ainda não foi tocado, ou uma das três primeiras linhas de uma lista de dados."""
        if not target["name"] or target["out"] or target["open"] or target["pick"] or target["menu"] or target["name"] in self.done or LEAVE.match(target["name"]) or NOT_A_SCREEN.match(target["name"]) or sum(self.alike.values()) >= self.limit:
            return False
        written = len(target["name"]) < 45 and re.search(r"[^\W\d_]{3}", target["name"]) and self.source.find(target["name"])
        kind = target["shape"] + (target["icon"] if written else "")
        key = target["name"] + target["icon"] if written else f"{kind} {way[0]}"
        if key in self.done or self.alike[kind] >= (5 if written else 3):
            return False
        self.done.add(key)
        self.alike[kind] += 1
        return True

    def explore(self, way, deepest):
        """Toca no que há nesta tela, e no que abrir."""
        first, targets = self.js("state"), self.js("targets")
        for i, t in enumerate(targets):
            if not self.wanted(t, way):
                continue
            moved = self.js("tap", i)
            if not moved:  # a tela foi desenhada de novo: acha pelo nome
                fresh = self.js("targets") if self.go(way) else []
                again = next((k for k, x in enumerate(fresh) if (x["name"], x["shape"]) == (t["name"], t["shape"])), None)
                moved = self.js("tap", again) if again is not None else None
                if not moved:
                    continue
            before, after = moved["before"], moved["after"]
            if after["toast"] and after["toast"] != before["toast"]:
                self.replies.append([" › ".join(way), t["name"], after["toast"]])
            if after["windows"] == first["windows"] and after["url"] == first["url"] and abs(after["size"] - first["size"]) < 60:
                continue
            here = [*way, t["name"]]
            self.keep(here)
            if len(here) < deepest:
                self.explore(here, deepest)
            self.shut()
            now = self.js("state")
            if (now["url"], now["windows"], now["size"]) != (first["url"], first["windows"], first["size"]) and not self.go(way):
                return None
            if [x["name"] for x in self.js("targets")] != [x["name"] for x in targets]:
                return self.explore(way, deepest)  # a tela mudou: começa de novo, sem o que já foi tocado
        return None

    def ways(self):
        """Os caminhos das telas: o menu, as linhas do Mais (o que ele tem e a primeira tela não) e as abas das Configurações."""
        def names(only_menu=False):
            return [t["name"] for t in self.js("targets") if not t["out"] and (t["menu"] or not only_menu) and re.search(r"[^\W\d_]{3}", t["name"]) and not NOT_A_SCREEN.match(t["name"])
                    and t["name"].lower() not in APPS and self.source.find(t["name"])]
        self.go(["Mais"])
        menu = names(only_menu=True)
        self.go(menu[:1])
        first = set(names())
        self.go(["Mais"])
        more = [n for n in dict.fromkeys(names()) if n not in first and n != "Configurações"]
        self.go(["Mais", "Configurações"])
        tabs = [t["name"] for t in self.js("targets") if t["tab"]]
        return [*([m] for m in dict.fromkeys(menu) if m in first), ["Mais"], *(["Mais", m] for m in more), *(["Mais", "Configurações", t] for t in tabs)]

    def around(self, only=None):
        """A volta inteira; com only, as telas do menu e só estas janelas, sem tocar no resto."""
        self.js("again")
        ways = self.ways()
        self.roots = [" › ".join(w) + end for w in ways for end in ("", " (no celular)")]
        self.done |= {"Configurações", *(w[-1] for w in ways)}
        for way in ways:
            if not self.go(way):
                continue
            self.keep(way)
            if self.js("search", "ca"):
                self.keep(way, " (procurando)")
                self.js("search", "")
            if only is None:
                self.limit = min(MOST_TAPS, sum(self.alike.values()) + TAPS_PER_SCREEN)
                self.explore(way, len(way) + 2)
        for way in only or []:
            if self.go(way):
                self.keep(way)
        self.shut()
        self.page.set_viewport_size(PHONE)
        for way in ways:
            if self.go(way):
                self.keep(way, " (no celular)")
        self.page.set_viewport_size(SIZE)
        return self


@contextlib.contextmanager
def house(folder, app):
    """A página do módulo, aberta na casa inventada."""
    from playwright.sync_api import sync_playwright

    import manual_shots as shots
    script = shots.JS + PAGE.read_text(encoding="utf-8")
    with sync_playwright() as p, contextlib.ExitStack() as stack:
        browser = shots.browser(p)
        stack.callback(browser.close)
        if app in LIVE:
            import record
            base = stack.enter_context(record.running(app, ROOT / "apps" / app))
            context = browser.new_context(viewport=SIZE, color_scheme="dark", locale="pt-BR", timezone_id="America/Sao_Paulo", reduced_motion="reduce", bypass_csp=True, extra_http_headers=record.HDR)
            context.set_default_timeout(4000)
            context.add_init_script(script)
            page = context.new_page()
            page.goto(base, timeout=20000)
            shots.settle(page, 1200)
        else:
            page = shots.open_app(browser, shots.serve(folder), app)
            page.set_viewport_size(SIZE)
            page.evaluate(script)
            shots.settle(page, 400)
        page.on("dialog", lambda d: d.dismiss())
        yield page


def settings(walk, tab):
    return walk.go(["Mais", "Configurações", tab]) and (walk.js("openAll") or True)


def options(walk):
    """As chaves das Configurações: [{tab, head, name, n, on, data, hint}]."""
    return [{"tab": tab, **s} for tab in TABS if settings(walk, tab) for s in walk.js("switches")]


def same(a, b):
    return (a["tab"], a["head"], a["name"], a["n"]) == (b["tab"], b["head"], b["name"], b["n"])


def turn(walk, option, on):
    """Vira uma chave. Devolve o que a tela respondeu, ou None quando ela não virou."""
    if not settings(walk, option["tab"]):
        return None
    reply = ""
    for tried in range(8):
        now = walk.js("switches")
        at = next((i for i, s in enumerate(now) if same({"tab": option["tab"], **s}, option)), None)
        if at is not None and now[at]["on"] == on:
            return reply
        if at is not None and tried in (0, 5):  # um servidor de verdade demora: espera antes de tocar de novo
            reply = walk.js("flip", at)
            walk.shut()
        walk.page.wait_for_timeout(250)
    return None


def turn_all_on(walk):
    """Liga tudo, até nenhuma chave nova aparecer. Devolve as que não ligaram: {(aba, cartão, nome, ordem): o que a tela respondeu}."""
    stuck = {}
    for tab in TABS * 2:
        tried = collections.Counter()
        settings(walk, tab)
        while True:
            now = walk.js("switches")
            at = next((i for i, s in enumerate(now) if not s["on"] and not s["locked"] and not tried[s["head"], s["name"], s["n"]]), None)
            if at is None:
                break
            tried[now[at]["head"], now[at]["name"], now[at]["n"]] += 1
            reply = walk.js("flip", at)
            if walk.js("state")["windows"]:
                settings(walk, tab)
            for s in walk.js("switches"):
                key = (tab, s["head"], s["name"], s["n"])
                if key[1:] == (now[at]["head"], now[at]["name"], now[at]["n"]):
                    stuck.pop(key, None) if s["on"] else stuck.setdefault(key, reply)
    return stuck


def refuses(words, source):
    """Se o servidor recusa algo por esta opção estar desligada: aí vale tocar em tudo, para achar o botão que só responde isso. Só com o servidor de verdade, que a prévia não recusa nada."""
    return any(says(line, words) for f, line in source.refusals if f in source.server and not re.search(r"^shared/|/(ai|assistant)/", f))


def windows_of(words, on):
    """Os caminhos das janelas que, com tudo ligado, falam da opção em algo que as telas do menu não têm: sem tocar em tudo, é nelas que pode sobrar."""
    common = {t for w in on["ways"] for p in on["screens"].get(w, []) for t in (p["t"], p["l"])}
    found = [on["trail"][w] for w, pieces in on["screens"].items() if w not in on["ways"] and not w.endswith(")") and any(says(t, words) and t not in common for p in pieces for t in (p["t"], p["l"]))]
    return sorted(found, key=len)[:MOST_WINDOWS]


def pack(place, data):
    place.parent.mkdir(parents=True, exist_ok=True)
    place.write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False).encode()))


def unpack(place):
    return json.loads(gzip.decompress(place.read_bytes())) if place.is_file() else {}


def places(folder, app):
    """Onde as voltas ficam, ao lado da demonstração: a com tudo ligado e uma por opção."""
    return Path(folder) / "options-off" / app


def listed(folder, app):
    with house(folder, app) as page:
        return options(Walk(page, Source(app)))


def walk_all(folder, app, wanted="", say=print, deep=False):
    """Anda pelo módulo com tudo ligado e, depois, uma vez com cada opção desligada. O que já andou, com a mesma demonstração e o mesmo jeito de andar, não anda de novo."""
    mark = f"{(Path(folder) / 'index.html').stat().st_mtime} {hashlib.sha256(b''.join(f.read_bytes() for f in (Path(__file__), PAGE, *sorted(PAGE.parent.glob('manual_shots_*.js'))))).hexdigest()}"
    source, kept = Source(app), places(folder, app)
    with house(folder, app) as page:
        walk = Walk(page, source)
        stuck = turn_all_on(walk)
        on = unpack(kept / "on.gz")
        if on.get("mark") != mark:
            every = options(walk)
            walk.around()
            again = Walk(page, source).around(only=[])
            on = {"mark": mark, "every": every, "screens": walk.screens, "replies": walk.replies, "ways": walk.roots, "trail": walk.trail, "again": again.screens}
            pack(kept / "on.gz", on)
        for k, o in enumerate(on["every"]):
            before = unpack(kept / f"{k}.gz")
            if wanted and plain(wanted) not in plain(title(o)) or before.get("mark") == mark and (before["deep"] or not deep):
                continue
            started, words, at = time.time(), vocabulary(o, on["every"]), (o["tab"], o["head"], o["name"], o["n"])
            row = {"mark": mark, "deep": deep or app in LIVE and refuses(words, source), "why": "", "screens": {}, "replies": [], "ways": [], "changed": [], "flip": ""}
            if at in stuck:
                row["why"] = "não ligou na casa inventada: " + (stuck[at] or "sem resposta")
            elif (flip := turn(walk, o, False)) is None:
                row["why"] = "não desligou na casa inventada" + (" (está presa)" if o["locked"] else "")
            else:
                off = Walk(page, source).around(None if row["deep"] else windows_of(words, on))
                row |= {"flip": flip, "screens": off.screens, "replies": off.replies, "ways": off.roots}
                turn(walk, o, True)
                row["changed"] = walk.js("changed")
                turn_all_on(walk)
            pack(kept / f"{k}.gz", row)
            say(f"{app} · {title(o)}: {row['why'] or f'{len(row['screens'])} telas'} ({time.time() - started:.0f} s)")
