"""O aplicativo do relógio (android/watch): o dia da pessoa, a lista de compras e a pergunta falada, no tamanho de um relógio.

Os dados e o Feito são os das ferramentas dos apps, como nas telas do Claude (chat_apps.py); a pergunta é a Conversa, com o Sim da mudança
que está em cima dele. O relógio pede pelo site (site/app/lib/watch.js), que diz quem é a pessoa: aqui vale o que ela abre.

O toque diz como o item fica (feito ou não), nunca «troque»: o mesmo pedido duas vezes dá no mesmo. E só vale para o que está no dia ou
na lista daquela pessoa agora: um id de outra pessoa ou de ontem não passa. Dinheiro não aparece no pulso."""
import datetime
import re
import threading
import time

from ai import chat_apps as T
from board import house
from shared.text import fold_keep_spaces

UNDO_SEC = 10 * 60  # a tarefa feita sai do resumo do ResolvIA: por esse tempo ela continua no relógio, com o Desfazer
SHORT_WORDS = "(A pessoa perguntou pelo relógio e vai ouvir a resposta: diga em até duas frases curtas, sem lista, tabela nem link.)"
LETTERS = 320
MONEY = "A resposta tem valores em dinheiro. Veja na Conversa, no celular."
NO_YES = "Nada espera o seu Sim aqui. Diga o que você quer."
LEFT = "Isto não está mais na sua lista. Atualize e confira."
BECAME = "O dia virou. Atualize e confira de novo."
MONEY_RE = re.compile(r"[$€£]|\b(?:reais|real|centavos?|d[oó]lar(?:es)?|euros?)\b|\d,\d{2}(?![\d%])", re.I)
VALUE_RE = re.compile(r"\s*(?:\bde\s+)?(?:R\$|US\$|€)\s*\d[\d.,]*\d?|\s*(?:\bde\s+)?\b\d[\d.,]*\s*(?:reais|real)\b", re.I)
LINK_RE = re.compile(r"\(?https?://\S+", re.I)
APPS = {"cronologia": "CronologIA", "resolvia": "ResolvIA", "economia": "EconomIA"}


def _names(v):
    return [fold_keep_spaces(n) for n in re.split(r"\s*,\s*|\s+e\s+", str(v or "")) if n.strip()]


def of_other(src, me, other_items):
    """É só de outra pessoa que entra nos apps? O da casa, o de ninguém e o de quem não tem login (uma criança, o cachorro) ficam: alguém os vê."""
    n = _names(src)
    return bool(n) and fold_keep_spaces(src) != "casa" and fold_keep_spaces(me) not in n and all(x in other_items for x in n)


def its(cron, reso, me, other_items):
    """O cronologia_resumo e o resolvia_resumo só com o que é da pessoa."""
    stays = lambda src: not of_other(src, me, other_items)  # noqa: E731
    c, r = dict(cron or {}), dict(reso or {})
    c["compromissos"] = {"hoje": [x for x in (c.get("compromissos") or {}).get("hoje") or [] if stays(x.get("de"))]}
    for k in ("remedios_hoje", "rotinas_hoje"):
        c[k] = [x for x in c.get(k) or [] if stays(x.get("quem") or x.get("vez_de"))]
    owners = {x.get("nome"): x.get("de") for x in r.get("listas") or [] if isinstance(x, dict)}
    for k in ("atrasadas", "vencem_hoje"):
        r[k] = [x for x in r.get(k) or [] if stays(x.get("de_quem") or owners.get(x.get("lista")))]
    return (c if cron else None), (r if reso else None)


def without_value(t):
    return " ".join(VALUE_RE.sub("", str(t or "")).split())


def is_short(text, whole=False):
    """A resposta sem as marcas e os links, até umas três frases. (texto, se ficou alguma coisa de fora)."""
    t = LINK_RE.sub("", re.sub(r"[*_~`#>]+", "", str(text or "")))
    t = re.sub(r"[ \t]+", " ", re.sub(r"\n\s*(?:[-•]\s*)?", "\n", t)).strip()
    if whole or len(t) <= LETTERS:
        return t, False
    cutoff = max((m.end() for m in re.finditer(r"[.!?…](?=\s)|\n", t[:LETTERS])), default=0)
    return (t[:cutoff].strip() if cutoff > 40 else t[:LETTERS - 1].rsplit(" ", 1)[0] + "…"), True


class Watch:
    """ferr e apps: só o que a pessoa abre (quem limpa é o pedido da tela). gente: as pessoas da casa. conversar(corpo, pessoa, login): a
    Conversa. ia: Usar IA está ligado. sim(texto): a frase é um Sim. erro(texto): o erro de um app em palavras de gente."""

    def __init__(self, tool_def, apps, folks, talk, ia, yes, error=str, today=datetime.date.today, now=time.time):
        self.tool_def, self.apps, self.folks, self.talk, self.ia, self.yes, self.error, self.data, self.now = tool_def, apps, folks, talk, ia, yes, error, today, now
        self.done_list = {}  # login -> {o id: (quando, o grupo, o item)}: o que saiu do dia por aqui há pouco
        self.lock_list, self.lock = {}, threading.Lock()

    def serve(self, route, method, body, person, login):
        """(status, resposta) de uma rota; ValueError com a frase para a pessoa."""
        does = {("hoje", "GET"): lambda: self.today(person, login), ("compras", "GET"): lambda: self.purchases(person),
               ("feito", "POST"): lambda: self.done(body, person, login), ("comprei", "POST"): lambda: self.i_bought(body, person, login),
               ("perguntar", "POST"): lambda: self.ask(body, person, login)}.get((route, method))
        if not does:
            return 404, {"erro": "Não achei."}
        if not login:  # sem quem é a pessoa, não há dia de ninguém
            return 403, {"erro": "Não sei quem é você. Ligue o relógio de novo pelo celular."}
        return 200, does()

    # ---- a leitura
    def _read(self, fid, person, notices):
        """O texto de uma ferramenta de leitura; None quando não veio, com o porquê nos avisos ([app, frase])."""
        app = fid.split("_")[0]
        f = self.tool_def.find(fid)
        if f:
            text, error = self.tool_def.use(f, {}, person, "Relógio")
            if not error:
                return text
            notices.append((app, self.error(text)))
        else:
            closed = any(a == APPS[app] for a in self.apps().closed())
            notices.append((app, self.tool_def.is_muted(fid) or (f"O {APPS[app]} não abre para você." if closed else f"O {APPS[app]} não está ligado ao CorrerIA.")))
        return None

    def _can(self):
        every_one = self.tool_def.every_one()

        def can(fid, field=None):
            f = self.tool_def.find(fid, every_one)
            return bool(f) and (not field or field in (f["entrada"].get("properties") or {}))
        return can

    def _groups(self, t, detail=True):
        """Os grupos do telas_ia, cada item com o id que o toque manda de volta e sem valor nenhum."""
        out = []
        for g in t["grupos"]:
            items = []
            for i in g["itens"]:
                a = i.get("liga") or i.get("desliga")
                items.append({"id": f"{a['nome'].split('_')[0]}|{a['args'].get('id') or a['args'].get('produto')}" if a else "", "nome": without_value(i["nome"]) or "Sem nome",
                              "detalhe": without_value(i["detalhe"]) if detail else "", "feito": i["feito"], "tom": i.get("tom") or "", "liga": i.get("liga"), "desliga": i.get("desliga")})
            out.append({"titulo": g["titulo"], "itens": items})
        return out

    def _day(self, person, login):
        """(o título, os grupos, os avisos) do dia da pessoa, com o que ela fez há pouco por aqui."""
        notices, today, can = [], self.data(), self._can()
        c, r = house._json_of(self._read("cronologia_resumo", person, notices)), house._json_of(self._read("resolvia_resumo", person, notices))
        for name in (c or {}).get("calendarios_sem_resposta") or []:
            notices.append(("cronologia", f"A agenda {name} não respondeu."))
        me = str(person.get("nome") or "")
        other_items = {fold_keep_spaces(p["nome"]) for p in self.folks() if p.get("usuario") and p["usuario"] != login}
        t = T.day(*its(c, r, me, other_items), today, can)
        groups = self._groups(t)
        has = {i["id"] for g in groups for i in g["itens"]}
        for ident, (_, title, item) in self._recents(login).items():
            if ident not in has:
                g = next((g for g in groups if g["titulo"] == title), None)
                if not g:
                    groups.append(g := {"titulo": title, "itens": []})
                g["itens"].append(item)
        return t["titulo"], groups, notices

    def _item_list(self, person):
        notices = []
        t = T.purchases(self._read("economia_lista", person, notices), self.data(), self._can())
        return t["titulo"], self._groups(t, detail=False), notices

    def _screen(self, title, groups, notices, empty):
        """O que vai para o relógio. pode: o toque marca (ou, no que está feito, volta atrás). volta: depois de feito, dá para desfazer."""
        shows_own = [{"titulo": g["titulo"], "itens": [{**{k: i[k] for k in ("id", "nome", "detalhe", "feito", "tom")}, "pode": bool(i["desliga"] if i["feito"] else i["liga"]),
                                                     "volta": bool(i["desliga"])} for i in g["itens"]]} for g in groups]
        sentences = list(dict.fromkeys(f for _, f in notices))
        return {"titulo": title, "dia": self.data().isoformat(), "em": int(self.now() * 1000), "grupos": shows_own, "avisos": sentences,
                "vazio": "" if shows_own or sentences else empty}

    def today(self, person, login):
        return {**self._screen(*self._day(person, login), "Nada para hoje."), "nome": str(person.get("nome") or ""), "ia": bool(self.ia())}

    def purchases(self, person):
        return self._screen(*self._item_list(person), "A lista está vazia.")

    # ---- o toque
    def _recents(self, login):
        before = self.now() - UNDO_SEC
        with self.lock:
            for k in [k for k, v in self.done_list.items() if all(q < before for q, _, _ in v.values())]:
                del self.done_list[k]
            return {i: x for i, x in self.done_list.get(login, {}).items() if x[0] >= before}

    def _mark(self, body, person, login, read):
        ident, done = str(body.get("id") or ""), body.get("feito")
        if not ident or not isinstance(done, bool):
            raise ValueError("Pedido inválido.")
        if body.get("dia") != self.data().isoformat():  # o que esperou a rede até o dia seguinte é de outro dia
            raise ValueError(BECAME)
        with self.lock:
            my_own = self.lock_list.setdefault(login, threading.Lock())
        with my_own:  # o segundo toque lê o que o primeiro deixou
            _, groups, notices = read()
            group, item = next(((g["titulo"], i) for g in groups for i in g["itens"] if i["id"] == ident), ("", None))
            if not item:
                raise ValueError(next((f for a, f in notices if a == ident.split("|")[0]), LEFT))
            if item["feito"] == done:
                return {"feito": done}
            action = item["liga"] if done else item["desliga"]  # o item só tem id quando este existe
            f = self.tool_def.find(action["nome"])
            text, error = self.tool_def.use(f, action["args"], person, "Relógio") if f else (self.tool_def.is_muted(action["nome"]) or LEFT, True)
            if error:
                raise ValueError(self.error(text))
            with self.lock:
                dele = self.done_list.setdefault(login, {})
                dele.pop(ident, None)
                if done and not ident.startswith("economia|"):  # o comprado continua na lista do EconomIA
                    dele[ident] = (self.now(), group, {**item, "feito": True, "tom": ""})
        return {"feito": done}

    def done(self, body, person, login):
        return self._mark(body, person, login, lambda: self._day(person, login))

    def i_bought(self, body, person, login):
        return self._mark(body, person, login, lambda: self._item_list(person))

    # ---- a pergunta
    def ask(self, body, person, login):
        """{texto, mais: o resto está na Conversa, mudanca: o código da mudança que espera o Sim}. O Sim e o Não voltam com o código dela."""
        if not body.get("mudanca") and self.yes(str(body.get("texto") or "")):  # um «sim» falado não vale para o que só o celular mostrou
            return {"texto": NO_YES, "mais": False}
        r = self.talk({"texto": body.get("texto"), "pedido": body.get("pedido"), "mudanca": body.get("mudanca"), "relogio": True}, person, login)
        if r.get("aviso"):  # o Sim era de uma mudança que já foi trocada, ou que não espera mais
            return {"texto": r["aviso"], "mais": False}
        m = next((m for m in reversed(r.get("mensagens") or []) if m.get("papel") == "ia"), None) or {}
        waits = bool(m.get("confirmar") and m.get("mudanca"))
        if MONEY_RE.search(str(m.get("texto") or "")):  # o Sim fica onde a pessoa lê o valor
            return {"texto": MONEY, "mais": False}
        text, more = is_short(m.get("texto"), whole=waits)  # o que pede o Sim é lido inteiro
        return {"texto": text or "Não veio resposta. Pergunte de novo.", "mais": more, **({"mudanca": m["mudanca"]} if waits else {})}
