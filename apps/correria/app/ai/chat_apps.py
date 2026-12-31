"""As telas que aparecem dentro da conversa do Claude (MCP Apps, a extensão io.modelcontextprotocol/ui): a lista de compras, o dia e as
contas, com o círculo de marcar ali mesmo.

Os dados vêm das ferramentas de leitura dos apps, e o toque chama a ferramenta de sempre (economia_comprei, cronologia_marcar_feito…)
pelo mesmo conector, com o mesmo Só ver e a mesma recusa. A página é a chat_app.html, uma só para as três: ela desenha o que vier em
structuredContent."""
import datetime
import os
import time

from integrations import house_assist
from board import house
from board import lines
from board import apps
from shared.text import fold_keep_spaces

EXTENSION = "io.modelcontextprotocol/ui"
KIND = "text/html;profile=mcp-app"
ADDRESS = "ui://correria/casa.html"
PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat_app.html")
DISABLED_LIST = "As telas estão desligadas no CorrerIA, em Configurações › MCP. Responda por texto, com as ferramentas de leitura."
DAYS = 7       # as contas dos próximos dias, sem a pessoa dizer quantos
DAYS_LIMIT = 60
ROWS = 80    # no texto para a IA; a tela mostra todos
WEEK = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
_DO_NOT_REPEAT = " A pessoa vê e marca ali: responda em uma frase e não repita os itens."

# nome: (título, descrição, as ferramentas de leitura: basta uma; o que mais aceita)
SCREEN_LIST = {
    "correria_ver_compras": ("Lista de compras na tela", "Mostra a lista de compras numa tela dentro da conversa, com o preço mais barato de cada item. "
                             "Use quando a pessoa quiser ver a lista ou estiver comprando." + _DO_NOT_REPEAT, ("economia_lista",), {}),
    "correria_ver_dia": ("O dia na tela", "Mostra o dia de hoje numa tela dentro da conversa: os compromissos, os remédios, as rotinas e as tarefas "
                         "que vencem hoje ou estão atrasadas. Use quando a pessoa quiser ver o dia dela ou da casa." + _DO_NOT_REPEAT,
                         ("cronologia_resumo", "resolvia_resumo"), {}),
    "correria_ver_contas": ("Contas a pagar na tela", "Mostra numa tela dentro da conversa as contas atrasadas e as que vencem nos próximos dias. Use quando "
                            "a pessoa quiser ver o que tem para pagar." + _DO_NOT_REPEAT, ("gerencia_contas_a_pagar", "cronologia_resumo"),
                            {"dias": {"type": "integer", "minimum": 1, "maximum": DAYS_LIMIT, "description": f"Até quantos dias à frente. Sem ele, {DAYS}."}}),
}


def _merge(*parts):
    return " · ".join(str(p) for p in parts if p)


def _action(can, name, **args):
    """O pedido que o toque faz, ou None quando esta conexão não pode (o Só ver, ou a ferramenta que o app não tem)."""
    return {"nome": name, "args": args} if can(name) else None


def _item(name, detail="", done=False, hue="", value=None, turns_on=None, disables=None, info=False):
    """info: só para ver (um compromisso): fica fora da conta do que falta."""
    it = {"nome": str(name or "Sem nome"), "detalhe": detail, "feito": bool(done), **({"info": True} if info else {})}
    if hue:
        it["tom"] = hue
    if value is not None:
        it.update(valor=round(value, 2), valor_txt=lines._brl(value))
    if (disables if done else turns_on) is not None:  # sem o pedido de agora, a linha não tem o círculo; sem o de voltar, marca e não desmarca
        it.update(liga=turns_on, desliga=disables)
    return it


def _groups(*pairs):
    """[(título, itens, quantos à vista)] → os grupos com alguma coisa."""
    return [{"titulo": t, "itens": items, "mostra": n} for t, items, n in pairs if items]


def purchases(text, today, can):
    """O economia_lista, em texto («- 2 × Arroz: …; mais barato no Loja, R$ 5,49; já comprado»). O EconomIA de antes não diz
     o que já foi comprado nem desfaz a compra: vale a data da última, e o que foi marcado não volta."""
    new_item = can("economia_comprei", "desfazer")
    missing, already = [], []
    for row in str(text or "").splitlines():
        m = apps.LIST_RE.match(row.strip())
        if not m:
            continue
        name, rest = (m.group(2) or m.group(3)).strip(), m.group(4)
        b = apps.CHEAP_RE.search(rest)
        done = "já comprado" in [p.strip() for p in rest.split(";")] if new_item else f"a última em {today:%d/%m/%Y}" in rest
        it = _item((f"{m.group(1)} × " if m.group(1) else "") + name, _merge(b.group(2), b.group(1).strip()) if b else "", done,
                   turns_on=_action(can, "economia_comprei", produto=name), disables=_action(can, "economia_comprei", produto=name, desfazer=True) if new_item else None)
        (already if done else missing).append(it)
    return {"titulo": "Lista de compras", "vazio": "A lista está vazia.", "conta": {"falta": "Falta comprar", "tudo": "Tudo comprado"},
            "grupos": _groups(("Para comprar", missing, 15), ("Já comprado", already, 3))}


def _of_cronologia(cid, can):
    return {"turns_on": _action(can, "cronologia_marcar_feito", id=cid), "disables": _action(can, "cronologia_marcar_feito", id=cid, feito=False)}


def _routine(x, name, when, can):
    """Um remédio ou uma rotina do cronologia_resumo. O pulado só se vê: nem falta, nem foi tomado."""
    s = str(x.get("situacao") or "")
    has_skipped, done = s.startswith("pulad"), s.startswith(("tomado", "feita"))
    overdue = not done and s.startswith(("atrasad", "de ontem"))
    says = s if overdue or has_skipped or s.startswith("feita em parte") else ""
    return _item(name, _merge("" if when == "dia todo" else when, x.get("dose"), x.get("quem") or x.get("vez_de"), says), done,
                 "atrasado" if overdue else "", **({"info": True} if has_skipped else _of_cronologia(x.get("id"), can)))


def day(cron, reso, today, can):
    """O cronologia_resumo e o resolvia_resumo, em JSON; None no que não veio."""
    c, r = cron or {}, reso or {}
    today_c = (c.get("compromissos") or {}).get("hoje") or []
    comp = [_item(e.get("titulo") or "Compromisso", _merge("dia todo" if e.get("dia_todo") else e.get("inicio"), "" if e.get("de") == "casa" else e.get("de"), e.get("local")), info=True)
            for e in today_c]
    rem = [_routine(x, x.get("nome"), x.get("hora"), can) for x in c.get("remedios_hoje") or []]
    label_text = [_routine(x, x.get("nome"), x.get("quando"), can) for x in c.get("rotinas_hoje") or []]
    tar = []
    for x in (r.get("atrasadas") or []) + (r.get("vencem_hoje") or []):
        if cron and str(x.get("cronologia") or "").startswith("rotina"):  # a rotina espelhada já está nas Rotinas
            continue
        due_date = str(x.get("prazo") or "")
        tar.append(_item(x.get("texto"), _merge(f"venceu {lines._short_day(due_date, today)}" if x.get("atrasada") else due_date[11:16], x.get("lista")), False, "atrasado" if x.get("atrasada") else "",
                         turns_on=_action(can, "resolvia_concluir_tarefa", id=x.get("id")), disables=_action(can, "resolvia_concluir_tarefa", id=x.get("id"), concluida=False)))
    return {"titulo": f"Hoje, {WEEK[today.weekday()]} {today:%d/%m}", "vazio": "Nada para hoje.", "conta": {"falta": "Falta fazer", "tudo": "Tudo feito"},
            "grupos": _groups(("Compromissos", comp, 10), ("Remédios", rem, 10), ("Rotinas", label_text, 10), ("Tarefas", tar, 10))}


def accounts(ger, cron, today, days, can):
    """O gerencia_contas_a_pagar e as contas do cronologia_resumo, em JSON. As do calendário entram quando o GerencIA não tem a mesma."""
    end, every_one, sights = today + datetime.timedelta(days=days), [], {}

    def put(name, value, due, situation, account, actions, source="GerencIA"):
        try:
            v = datetime.date.fromisoformat(str(due)[:10])
        except ValueError:
            return
        if sights.setdefault((fold_keep_spaces(name), v), source) != source:  # a mesma conta nos dois módulos; no mesmo, são duas contas
            return
        pays, late = situation == "paga", situation == "atrasada"
        if late or today <= v <= end or (pays and v <= end):
            q = lines._short_day(v.isoformat(), today)
            every_one.append((v, pays, late, _item(name or "Conta", _merge(f"venceu {q}" if late else f"vence {q}" if not pays else q, account), pays,
                                                   "atrasado" if late else "hoje" if v == today and not pays else "", house_assist._num(value), **actions)))

    for x in (ger or {}).get("contas") or []:
        put(x.get("descricao"), x.get("valor"), x.get("vencimento"), x.get("situacao"), x.get("conta"),
            {"turns_on": _action(can, "gerencia_marcar_pago", id=x.get("id")), "disables": _action(can, "gerencia_marcar_pago", id=x.get("id"), pago=False)})
    for x in (cron or {}).get("contas") or []:
        if not (ger and x.get("origem") == "GerencIA"):
            put(x.get("nome"), x.get("valor"), x.get("vence"), x.get("situacao"), "", _of_cronologia(x.get("id"), can), x.get("origem") or "")
    every_one.sort(key=lambda t: t[0])
    return {"titulo": "Contas a pagar", "vazio": "Nenhuma conta para pagar.", "conta": {"falta": "Falta pagar", "tudo": "Tudo pago", "valor": True},
            "grupos": _groups(("Atrasadas", [i for _, p, a, i in every_one if a], 15), (f"Até {end:%d/%m}", [i for _, p, a, i in every_one if not p and not a], 15),
                              ("Pagas", [i for _, p, a, i in every_one if p], 3))}


def as_text(t):
    """O que vai para a IA: ela responde às perguntas seguintes, e quem usa sem a tela também lê."""
    rows = [f"{t['titulo']} (na tela da pessoa; não repita)."]
    items = [(g["titulo"], i) for g in t["grupos"] for i in g["itens"]]
    for g, i in items[:ROWS]:
        rows.append(f"- {g}: {_merge(i['nome'], i.get('valor_txt'), i['detalhe'])}" + (" (feito)" if i["feito"] else ""))
    if len(items) > ROWS:
        rows.append(f"E mais {len(items) - ROWS} na tela.")
    return "\n".join(rows + ([] if items else [t["vazio"]]) + t["avisos"])


class Screens:
    """O que o mcp.Servidor usa. ferr: as ferramentas dos apps; ligado a chave das Configurações; muda(f), o mcp.muda."""

    names, address = frozenset(SCREEN_LIST), ADDRESS

    def __init__(self, tool_def, is_enabled, change, on_read=None, today=datetime.date.today):
        self.tool_def, self.is_enabled, self.change, self.on_read, self.today = tool_def, is_enabled, change, on_read, today
        self.shows_own = set()  # as conexões que disseram que mostram telas, no initialize; o app que reabriu esquece, e o Claude continua valendo

    @staticmethod
    def shows(abilities):
        """Quem sabe fazer isto (as capabilities do MCP) mostra as telas?"""
        extensions = abilities.get("extensions") if isinstance(abilities, dict) else None
        ext = extensions.get(EXTENSION) if isinstance(extensions, dict) else None
        kinds = ext.get("mimeTypes") if isinstance(ext, dict) else None
        return isinstance(ext, dict) and (not kinds or isinstance(kinds, (list, str)) and KIND in kinds)

    def announced(self, params, who):
        if self.shows(params.get("capabilities")):
            self.shows_own.add(who.get("id"))

    def is_valid(self, who):
        """Esta conexão recebe as telas? As que não mostram (o Claude Code, por exemplo) ficam só com as ferramentas. shows: na era sem sessão, o
        que este pedido disse; na outra, o que ela disse no initialize."""
        return bool(self.is_enabled()) and (who.get("claude") is True or (who["shows"] if "shows" in who else who.get("id") in self.shows_own))

    def item_list(self):
        has = {f["id"] for f in self.tool_def.every_one()}
        return [{"name": n, "title": f"{title} (CorrerIA)", "description": f"CorrerIA: {says}",
                 "inputSchema": {"type": "object", "properties": fields, "additionalProperties": False},
                 "annotations": {"title": f"{title} (CorrerIA)", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
                 "_meta": {"ui": {"resourceUri": ADDRESS}, "ui/resourceUri": ADDRESS}}  # o segundo, para quem lê o jeito de antes
                for n, (title, says, le, fields) in SCREEN_LIST.items() if has & set(le)]

    def features(self):
        return [{"uri": ADDRESS, "name": "Telas do CorrerIA", "mimeType": KIND}]

    def feature(self):
        with open(PAGE, encoding="utf-8") as f:
            return {"uri": ADDRESS, "mimeType": KIND, "text": f.read(), "_meta": {"ui": {"prefersBorder": True}}}

    def open_(self, name, args, who):
        """A chamada de uma das telas → o resultado do tools/call."""
        if not self.is_enabled():
            return {"content": [{"type": "text", "text": DISABLED_LIST}], "isError": True}
        every_one, notices, today = self.tool_def.every_one(), [], self.today()
        view_only = who.get("so_ver") is True

        def can(fid, field=None):
            f = self.tool_def.find(fid, every_one)
            return bool(f) and not (view_only and self.change(f)) and (not field or field in (f["entrada"].get("properties") or {}))

        def read(fid, **a):
            f = self.tool_def.find(fid, every_one)
            if not f:
                is_muted = self.tool_def.is_muted(fid)
                if is_muted:
                    notices.append(is_muted)
                return None
            text, error = self.tool_def.use(f, a, who.get("pessoa"), who.get("cliente") or "MCP")
            if error:
                notices.append(str(text))
                return None
            if self.on_read:
                self.on_read(who, f)
            return text

        args = args if isinstance(args, dict) else {}
        asked = {}
        if name == "correria_ver_compras":
            text = read("economia_lista")
            t = purchases(text, today, can)
        elif name == "correria_ver_dia":
            c, r = house._json_of(read("cronologia_resumo")), house._json_of(read("resolvia_resumo"))
            t = day(c, r, today, can)
        else:
            days = args.get("dias")
            days = min(max(days, 1), DAYS_LIMIT) if isinstance(days, int) and not isinstance(days, bool) else DAYS
            asked = {"dias": days} if days != DAYS else {}
            g = house._json_of(read("gerencia_contas_a_pagar", ate=(today + datetime.timedelta(days=days)).isoformat()))
            t = accounts(g, house._json_of(read("cronologia_resumo")), today, days, can)
        t.update(avisos=list(dict.fromkeys(notices)), em=int(time.time() * 1000), refaz={"nome": name, "args": asked})
        if notices and not t["grupos"]:  # nada veio: a tela diz o porquê, não que está vazio
            t["vazio"] = ""
        return {"content": [{"type": "text", "text": as_text(t)}], "structuredContent": t, "isError": False}
