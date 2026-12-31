"""Os indicadores de todos os apps de uma vez, para a tela Gráficos e para a Conversa.

Cada app tem a ferramenta `indicadores` (só lê): {app, em, itens[{id, titulo, valor, unidade, sinal, detalhe}], mensal[{mes, <id>: n}],
pessoas?{nome: {<id>: n}}} e, com graficos: true, graficos[{id, titulo, pergunta, sinal, serie}].

- `Indicadores.todos` pergunta a todos os apps ligados e guarda cada resposta por 10 minutos; o app que não dá os números fica em
`faltam`, com o porquê.
- `Indicadores.para_ia` junta tudo num JSON curto (até 20 KB) para a ferramenta indicadores_da_casa.
- `graficos_da_casa` monta, dos mesmos números, os gráficos da casa.

Só números e os nomes das pessoas que já estão nos apps; nenhum texto livre além dos títulos e detalhes que o app manda."""
import copy
import json
import re
import threading
import time
from datetime import date

from integrations import apps as A
from integrations import notebook

TOOL = "indicadores"
CACHE = 600            # 10 minutos
TIMEOUT = 15
MAX_IA = 20000         # o JSON da Conversa (bytes)
MAX_POINTS = 24
SIGNALS = ("ruim", "bom", "neutro")
# os números em que mais é melhor (os outros, os problemas: atrasadas, vencidas, esquecidas, parados…, mais é pior)
HIGHER_IS_BETTER = {"feito_esperado", "doses_no_horario", "poupanca_pct", "saldo_previsto_mes", "bens_valor_hoje", "bens_12_meses",
                "amados", "feitas_30_dias", "pontos_30_dias", "concluidas_semana", "edicoes", "edicoes_semana", "checks_feitos",
                "receita_total", "economia"}  # crescer é bom: não entra no O que piorou
# os que não são bons nem ruins por si (o tamanho da fila, o valor dos bens, que cai com o tempo, quem fez mais): não entram
# no O que piorou
NEUTRALS = {"fila", "em_andamento", "renda", "bens_valor_hoje", "bens_12_meses", "amados", "odiados", "garantias_90_dias",
           "feitas_30_dias", "pontos_30_dias", "criadas_semana", "folhas_novas",
           "entraram", "concluidos", "episodios", "paginas"}  # Os do OdisseIA (ver mais ou menos num mês não é pior)
# E o gasto total do mês (o mensal do GerencIA)
EXPENSES = (("mercado", "Mercado"), ("farmacia", "Farmácia"), ("combustivel", "Combustível"), ("gasto_total", "Gasto total"))
# Os do mensal em reais (sem o item do mesmo id, o O que piorou escreve R$). E o pet shop do EconomIA
CURRENCY = {"receita_total", "petshop"} | {i for i, _ in EXPENSES}
TITLES = {"feitas_30_dias": "Feitas em 30 dias", "pontos_30_dias": "Pontos em 30 dias", "fila": "Na fila", "em_andamento": "Em andamento",
           "parados": "Parados", "doses_no_horario": "Doses no horário", "doses_esquecidas": "Doses esquecidas",
           "doses_atrasadas": "Doses atrasadas", "feito_esperado": "Feito × esperado", "mercado": "Mercado", "farmacia": "Farmácia",
           "combustivel": "Combustível", "poupanca_pct": "Quanto sobrou", "renda_comprometida_pct": "Renda comprometida",
           "cartao_uso_pct": "Uso do limite do cartão", "fila_mes": "Quanto a fila do OdisseIA cresceu no mês", "consumiveis_acabaram": "Consumíveis que acabaram",
           "pendentes": "Pendentes", "atrasados": "Atrasadas", "concluidas_semana": "Concluídas na semana", "edicoes": "Edições",
           "edicoes_semana": "Edições na semana", "edicoes_4_semanas": "Edições em 4 semanas", "checks_feitos": "Itens marcados",
           "abertas": "Abertas", "atrasadas": "Atrasadas",  # o ResolvIA manda abertas e atrasadas ou, sem elas, pendentes e atrasados
           "garantias_30_dias": "Garantias que acabam em 30 dias", "consumo_mes": "Consumíveis comprados no mês",  # O InventarIA
           "contas_14_dias": "Contas nos próximos 14 dias", "assinaturas_mes": "Assinaturas no mês", "gasto_total": "Gasto total",
           "receita_total": "Receita total",  # O GerencIA
           # Os números de cada mês do OdisseIA, do MemorIA e do EconomIA (saíam «Concluidos», «Episodios», «Petshop»)
           "entraram": "Entraram na lista", "concluidos": "Concluídos", "episodios": "Episódios vistos", "paginas": "Páginas lidas",
           "folhas_novas": "Folhas novas", "petshop": "Pet shop"}
# O O que acaba lê também os de 7 dias (os compromissos da CronologIA, os lembretes do MemorIA) e os de 30 (as garantias do InventarIA);
# nunca um número em que mais é melhor (o feitas_30_dias, se um app o mandar como item)
RUNS_OUT_END = ("14_dias", "_7_dias", "_30_dias")
LATE_P = ("atrasadas", "atrasados")  # a fila atrasada de cada pessoa na Carga por pessoa, nos dois nomes do ResolvIA
MONTHS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")


def o_app(a, capitalize=False):
    """«o GerencIA», «o CronologIA» (a, um app {app, nome})."""
    return f"{'O' if capitalize else 'o'} {a['nome']}"


def no_app(a):
    return f"no {a['nome']}"


def do_merge(names):
    """«EconomIA, MemorIA e ResolvIA»."""
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} e {names[-1]}"


def whys(still_missing):
    """O porquê de cada app sem os números, com as mesmas palavras uma vez só: os que precisam de atualização numa linha
    («Atualize EconomIA, MemorIA e ResolvIA para ver os números deles.») e os que não responderam noutra; o resto, como veio."""
    stale_list, muted_list = ([f["nome"] for f in still_missing if f.get(k)] for k in ("velho", "mudo"))
    out = ([f"Atualize {do_merge(stale_list)} para ver os números deles."] if len(stale_list) > 1 else []) + \
        ([f"{do_merge(muted_list)} não responderam agora."] if len(muted_list) > 1 else [])
    return out + [f["porque"] for f in still_missing if not (f.get("velho") and len(stale_list) > 1 or f.get("mudo") and len(muted_list) > 1)]


def muted_list(t, chart=""):
    """Os nomes dos apps ligados que não responderam nesta leitura (o faltam do todos); com grafico, só os que contam nele
    (o CASA). O desligado, o que não está instalado e o que precisa de atualização não entram."""
    sources = next((c[3] for c in HOME if c[0] == chart), None)
    return [f["nome"] for f in (t or {}).get("faltam") or [] if f.get("mudo") and (sources is None or f["app"] in sources)
            and not (chart == "o_que_piorou" and f["app"] in NOT_IN_WORSENED)]


def _without_certainty(g, still_missing):
    """«Nada pede atenção agora» não vale com um app sem responder: sem nenhuma linha, a frase sai, e quem não respondeu
    é dito no lugar dela."""
    return {k: v for k, v in g.items() if k != "frase"} if g.get("linhas") == [] and any(f.get("mudo") for f in still_missing) else g


class FormatError(A.AppError):
    """O app respondeu, mas não no formato do contrato (a tela diz isso, não «não respondeu»)."""


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _txt(v, n=160):
    return str(v)[:n] if isinstance(v, (str, int, float)) and not isinstance(v, bool) else ""


def _id(v):
    t = _txt(v, 40)
    return t if t and all(c.isalnum() or c == "_" for c in t) else ""


def title_of(i, items=()):
    for x in items:
        if x["id"] == i:
            return x["titulo"]
    return TITLES.get(i) or i.replace("_", " ").capitalize()


def clear(r, app):
    """A resposta do app, só no formato do contrato (o que vier fora dele fica de fora)."""
    if not isinstance(r, dict):
        return None
    items = []
    for x in r.get("itens") or []:
        if not isinstance(x, dict) or not _id(x.get("id")):
            continue
        items.append({"id": _id(x["id"]), "titulo": _txt(x.get("titulo"), 80) or title_of(_id(x["id"])), "valor": _num(x.get("valor")),
                      "unidade": _txt(x.get("unidade"), 20), "sinal": x.get("sinal") if x.get("sinal") in SIGNALS else "neutro",
                      "detalhe": _txt(x.get("detalhe"), 200)})
    monthly = []
    for m in (r.get("mensal") or [])[-12:]:
        if isinstance(m, dict) and isinstance(m.get("mes"), str) and len(m["mes"]) == 7:
            monthly.append({"mes": m["mes"], **({"parcial": True} if m.get("parcial") is True else {}),
                           **{_id(k): v for k, v in m.items() if _id(k) and _num(v) is not None}})
    people_list = {}
    if isinstance(r.get("pessoas"), dict):
        for name, v in list(r["pessoas"].items())[:12]:
            if isinstance(v, dict) and _txt(name, 40):
                nums = {_id(k): n for k, n in v.items() if _id(k) and _num(n) is not None}
                if nums:
                    people_list[_txt(name, 40)] = nums
    charts = []
    for g in r.get("graficos") or []:
        if isinstance(g, dict) and _id(g.get("id")) and isinstance(g.get("serie"), list):
            charts.append({"id": _id(g["id"]), "titulo": _txt(g.get("titulo"), 80), "pergunta": _txt(g.get("pergunta"), 240),
                             "sinal": g.get("sinal") if g.get("sinal") in SIGNALS else "neutro", "serie": g["serie"][-MAX_POINTS:]})
    out = {"app": app["app"], "nome": app["nome"], "em": _txt(r.get("em"), 10), "itens": items, "mensal": monthly}
    if people_list:
        out["pessoas"] = people_list
    if charts:
        out["graficos"] = charts
    if isinstance(r.get("saldo_previsto"), dict):  # o GerencIA: o saldo em caixa de cada um dos próximos 14 dias
        days = [d for d in r["saldo_previsto"].get("dias") or [] if isinstance(d, dict) and _num(d.get("saldo")) is not None]
        out["saldo_previsto"] = [{"dia": _txt(d.get("dia"), 10), "saldo": d["saldo"]} for d in days[:15]]
    return out


class Indicators:
    def __init__(self, apps, log, now=time.time, cache=CACHE, timeout=TIMEOUT):
        self._apps, self.log, self.now, self.cache, self.timeout = apps, log, now, cache, timeout
        self._stored = {}  # app -> (quando, with_charts, resposta limpa)
        self.lock = threading.Lock()

    @property
    def apps(self):
        return self._apps() if callable(self._apps) else self._apps

    def sources(self, for_ai=False):
        """([os apps com a ferramenta], [{app, nome, porque} dos que não dão os números]). for_ai: sem os apps com o Usar IA
        desligado (a Conversa não vê os números deles; a tela, sim)."""
        with_, still_missing = [], []
        for a in self.apps.item_list():
            if for_ai and not A.feature_enabled([a], f"{a['app']}.ia"):
                continue
            if not a.get("ferramentas"):
                still_missing.append({"app": a["app"], "nome": a["nome"], "velho": True,
                               "porque": f"Atualize {o_app(a)} para ver os números dele."})
                continue
            try:
                item_list = self.apps.tools(a)["ferramentas"]
            except A.AppError:
                still_missing.append({"app": a["app"], "nome": a["nome"], "mudo": True, "porque": f"{o_app(a, True)} não respondeu agora."})
                continue
            f = next((x for x in item_list if x["nome"] == TOOL), None)
            if f is None:
                still_missing.append({"app": a["app"], "nome": a["nome"], "velho": True,
                               "porque": f"Atualize {o_app(a)} para ver os números dele."})
            elif A.feature_enabled([a], f"{a['app']}.{f['so_com']}" if f.get("so_com") else ""):
                with_.append(a)
        return with_, still_missing

    def src(self, a, charts=False, force=False):
        """A resposta limpa do app (guardada por 10 minutos; a com os gráficos serve para a sem)."""
        with self.lock:
            g = self._stored.get(a["app"])
        if g and not force and self.now() - g[0] < self.cache and (g[1] or not charts):
            return g[2]
        txt = self.apps.use(a, TOOL, {"graficos": True} if charts else {}, {}, "CorrerIA", timeout=self.timeout)
        try:
            r = clear(json.loads(txt), a)
        except ValueError:
            r = None
        if r is None:
            raise FormatError(f"{o_app(a, True)} mandou os números num formato que não conheço.")
        with self.lock:
            self._stored[a["app"]] = (self.now(), charts, r)
        return r

    def all_items(self, charts=False, force=False, for_ai=False):
        """{em, apps: [as respostas], faltam: [{app, nome, porque}]}, os apps de uma vez."""
        with_, still_missing = self.sources(for_ai)
        res, errors = {}, {}

        def ask_for(a):
            try:
                res[a["app"]] = self.src(a, charts, force)
            except Exception as e:  # noqa: BLE001 (o app fora do ar fica de fora, com o porquê)
                errors[a["app"]] = e
                self.log(f"Indicadores: {a['nome']} não respondeu ({e})")
        ts = [threading.Thread(target=ask_for, args=(a,), daemon=True) for a in with_]
        for t in ts:
            t.start()
        for t in ts:
            t.join(self.timeout + 5)
        for a in with_:
            if a["app"] not in res:
                e = errors.get(a["app"])
                still_missing.append({"app": a["app"], "nome": a["nome"],
                               **({"porque": str(e)} if isinstance(e, FormatError) else {"mudo": True, "porque": f"{o_app(a, True)} não respondeu agora."})})
        return {"em": date.today().isoformat(), "apps": [res[a["app"]] for a in with_ if a["app"] in res], "faltam": still_missing}

    def for_ai(self):
        """O JSON da ferramenta indicadores_da_casa: os números de cada app, os gráficos deles e os da casa, até 20 KB."""
        t = self.all_items(charts=True, for_ai=True)
        home = [_without_certainty(g, t["faltam"]) for g in home_charts(t["apps"])]
        out = {"em": t["em"], "como_ler": "sinal: ruim, bom ou neutro (quem diz é o módulo). Cite os números e diga o que está bom ou "
                                         "ruim; o que fazer, no módulo de cada um.",
               "casa": [{k: g[k] for k in ("id", "titulo", "nota", "sinal", "frase", "linhas") if k in g} for g in home],
               "apps": t["apps"], "sem_os_numeros": whys(t["faltam"])}
        return compact(copy.deepcopy(out))  # os números ficam guardados para os Gráficos e os quadros: o corte é só no que vai para a IA


def compact(out, limit=MAX_IA):
    """Corta até caber: primeiro as séries dos gráficos dos apps (as mais longas pela metade), depois os meses, depois os
    gráficos dos apps inteiros."""
    def size():
        return len(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode())
    for cutoff in (12, 6, 3):
        if size() <= limit:
            break
        for a in out["apps"]:
            for g in a.get("graficos") or []:
                g["serie"] = g["serie"][-cutoff:]
            a["mensal"] = a["mensal"][-max(cutoff, 3):]
    if size() > limit:
        for a in out["apps"]:
            a.pop("graficos", None)
    if size() > limit:
        for a in out["apps"]:
            a.pop("mensal", None)
    return out


# ---------------------------------------------------------------- os gráficos da casa (a tela Gráficos e a Conversa)

def _month_name(m):
    try:
        return MONTHS[int(m[5:7]) - 1]
    except (ValueError, IndexError):
        return m


def _fmt(v, measure_unit=""):
    if v is None:
        return "—"
    if measure_unit == "R$/L":  # O preço do litro (o combustível do EconomIA)
        return f"R$ {v:.2f}/L".replace(".", ",")
    if measure_unit == "R$":
        s = f"{abs(v):,.0f}".replace(",", ".")
        return f"{'−' if v < 0 else ''}R$ {s}"
    n = f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".").removesuffix(",0")
    return f"{n}%" if measure_unit == "%" else n


# ---------------------------------------------------------------- o Resumo do mês (o documento do Google e o Gemini Notebook)

def _written(v, measure_unit):
    """O número num documento: como na tela, com os centavos quando tem."""
    if measure_unit != "R$" or round(v, 2) == round(v):
        return _fmt(v, measure_unit)
    s = f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'−' if v < 0 else ''}R$ {s}"


def _of_one_month(x, items):
    """Os números de um mês do mensal: [«Mercado: R$ 1.020»]. O título é o do número de agora, que fala dos 30 dias, deste mês ou da
    semana: num mês que passou, sem os 30 dias, com «no mês» e com «por semana» (a média das semanas dele)."""
    unit, out = {i["id"]: i["unidade"] for i in items}, []
    for k, v in x.items():
        if _num(v) is None:
            continue
        t = re.sub(r"\s*\([^()]*\)$", "", title_of(k, items))
        t = re.sub(r"\bn?este mês\b", "no mês", re.sub(r" na semana$", " por semana", t))
        measure_unit = unit.get(k) or ("R$" if k in CURRENCY else "%" if k.endswith("_pct") or k == "feito_esperado" else "")
        out.append(f"{t}: {_written(v, measure_unit)}")
    return out


def _br_day(iso):
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}" if len(iso) == 10 else iso


def as_text(r, month, today):
    """Os números de um app em Markdown, para o Resumo do mês: os do mês do resumo, os de agora (com o dia, porque o app que não tem aquele
    mês entra só com eles) e, numa linha por mês, os dos meses de antes. O Gemini Notebook tira a linha que fala de telefone ou de número
    de série: o detalhe que fala («Telefone 30/12 R$ 120») vai numa linha só dele, e o número fica."""
    parts = []
    of_month = next((x for x in r["mensal"] if x["mes"] == month), None)
    if of_month and (spoken_list := _of_one_month(of_month, r["itens"])):
        parts += [f"### Em {_month_name(month)}", "\n".join(f"- {t}" for t in spoken_list)]
    now = []
    for i in r["itens"]:
        det = i["detalhe"]
        if i["valor"] is not None:
            now.append(f"- {i['titulo']}: {_written(i['valor'], i['unidade'])}"
                         + (f"\n  - {det}" if notebook.SENSITIVE_RE.search(det) else f" ({det})" if det else ""))
        elif det:
            now.append(f"- {i['titulo']}: {det}")
    balances = r.get("saldo_previsto") or []  # o GerencIA: só os dias em que muda
    change = [d for n, d in enumerate(balances) if not n or d["saldo"] != balances[n - 1]["saldo"]]
    if change:
        now.append("- Saldo em caixa previsto: " + "; ".join(f"{_written(d['saldo'], 'R$')} em {_br_day(d['dia'])}" for d in change))
    now += [f"- {name}: {load_text([{'titulo': title_of(k, r['itens']), 'valor': n} for k, n in nums.items()])}"
              for name, nums in (r.get("pessoas") or {}).items()]
    if now:
        parts += [f"### No dia {today:%d/%m/%Y}", "\n".join(now)]
    before = [(x["mes"], spoken_list) for x in r["mensal"] if x["mes"] < month and (spoken_list := _of_one_month(x, r["itens"]))]
    if before:
        parts += ["### Nos meses de antes", "\n".join(f"- {_month_name(m).capitalize()} de {m[:4]} · {' · '.join(spoken_list)}" for m, spoken_list in before)]
    return "\n\n".join(parts)


def health(apps_):
    """0 a 100: a parte dos números de agora que não estão ruins; por app, quantos ruins; os 3 piores (os ruins)."""
    all_items = [(a, x) for a in apps_ for x in a["itens"]]
    if not all_items:
        return None
    bad = [(a, x) for a, x in all_items if x["sinal"] == "ruim"]
    note = round(100 * (len(all_items) - len(bad)) / len(all_items))
    signal = "bom" if note >= 80 else "ruim" if note < 60 else "neutro"
    by_app = [{"app": a["app"], "nome": a["nome"], "ruins": sum(1 for x in a["itens"] if x["sinal"] == "ruim"), "total": len(a["itens"])}
               for a in apps_ if a["itens"]]
    account = {p["app"]: p["ruins"] for p in by_app}
    bad.sort(key=lambda r: -account[r[0]["app"]])  # os do app com mais primeiro (a ordem do app fica)
    worst = [{"app": a["app"], "nome": a["nome"], "titulo": x["titulo"], "valor": _fmt(x["valor"], x["unidade"]), "detalhe": x["detalhe"]}
              for a, x in bad[:3]]
    n = len(bad)
    # Sem «A casa está em 62 de 100»: a nota vai grande, logo embaixo
    if not n:
        sentence = "Nada pede atenção agora."
    else:
        lowest, k = bad[0][0], account[bad[0][0]["app"]]
        where = no_app(lowest) if n == 1 else f"todos {no_app(lowest)}" if k == n else f"{k} {no_app(lowest)}"
        sentence = f"{n} {'número pede' if n == 1 else 'números pedem'} atenção, {where}."
    return {"id": "saude_da_casa", "titulo": "Saúde da casa", "nota": note, "sinal": signal, "frase": sentence, "apps": by_app,
            "linhas": worst, **({"abrir": worst[0]["app"]} if worst else {})}


# O fim do título que diz o prazo («Feitas em 30 dias») e o singular de cada palavra da Carga por pessoa
DUE_DATES = (" em 30 dias", " em 4 semanas", " na semana")
ONE = {"feitas": "feita", "pontos": "ponto", "abertas": "aberta", "atrasadas": "atrasada", "pendentes": "pendente", "parados": "parado",
      "concluídas": "concluída", "edições": "edição", "itens marcados": "item marcado"}


def load_text(numbers):
    """Os números de uma pessoa numa linha, o prazo uma vez só e o mesmo número de dois apps somado: «4 abertas e 2 atrasadas.
    Em 30 dias: 30 feitas e 120 pontos.»."""
    groups = {"": {}}
    for x in numbers:
        t = x["titulo"].lower()
        due_date = next((p for p in DUE_DATES if t.endswith(p)), "")
        g = groups.setdefault(due_date, {})
        g[t.removesuffix(due_date)] = g.get(t.removesuffix(due_date), 0) + x["valor"]
    return " ".join(f"{due_date.strip().capitalize()}: {spoken_list}." if due_date else f"{spoken_list}." for due_date, spoken_list in
                    ((p, do_merge([f"{_fmt(v)} {ONE.get(t, t) if v == 1 else t}" for t, v in g.items()])) for p, g in groups.items() if g))


def workload(apps_):
    """Quem faz o quê, das pessoas que os apps mandam (o CronologIA, o ResolvIA, o OdisseIA…): por pessoa, os números de cada app."""
    people_list = {}
    for a in apps_:
        for name, nums in (a.get("pessoas") or {}).items():
            for i, n in nums.items():
                people_list.setdefault(name, []).append({"app": a["app"], "nome": a["nome"], "id": i, "titulo": title_of(i, a["itens"]), "valor": n})
    if not people_list:
        return None
    done_list = {name: sum(x["valor"] for x in xs if x["id"] == "feitas_30_dias") for name, xs in people_list.items()}
    late = {name: sum(x["valor"] for x in xs if x["id"] in LATE_P) for name, xs in people_list.items()}
    total = sum(done_list.values())
    sentence, signal = "Quem faz o quê nos módulos.", "neutro"
    if total > 0 and len(done_list) > 1:
        who = max(done_list, key=done_list.get)
        pct = round(100 * done_list[who] / total)
        if pct >= 70:
            sentence, signal = f"{who} fez {pct}% do que foi feito em 30 dias: dá para dividir melhor.", "ruim"
        else:
            sentence, signal = f"O que foi feito em 30 dias está dividido: quem mais fez, {who}, ficou com {pct}%.", "bom"
    # A fila atrasada de cada um: quem tem atrasadas vai na frase, e a pessoa fica em vermelho
    behind = sorted(((n, name) for name, n in late.items() if n > 0), key=lambda t: (-t[0], t[1]))
    if behind:
        sentence += " Atrasadas: " + ", ".join(f"{name} ({n:g})" for n, name in behind[:4]) + "."
        signal = "neutro" if signal == "bom" else signal
    return {"id": "carga_por_pessoa", "titulo": "Carga por pessoa", "sinal": signal, "frase": sentence,
            "pessoas": [{"nome": n, "numeros": xs, "texto": load_text(xs), **({"atrasadas": late[n]} if late[n] > 0 else {})}
                        for n, xs in sorted(people_list.items(), key=lambda p: -sum(x["valor"] for x in p[1]))]}


def _due(i):
    """O número que entra no O que acaba (o id de uma janela de dias, e não um em que mais é melhor)."""
    return i.endswith(RUNS_OUT_END) and i not in HIGHER_IS_BETTER


def _closed_months(monthly):
    ms = [m for m in monthly if not m.get("parcial")]
    return ms[-2:] if len(ms) >= 2 else None


# Os apps que não entram no O que piorou
NOT_IN_WORSENED = {"memoria"}


def got_worse(apps_):
    """O que ficou pior no último mês fechado contra o anterior (pelo menos 10% e 1 a mais ou a menos)."""
    rows, with_months = [], False
    for a in apps_:
        two = _closed_months(a["mensal"]) if a["app"] not in NOT_IN_WORSENED else None
        if not two:
            continue
        with_months = True
        before, now = two
        for i, v in now.items():
            if i in ("mes", "parcial") or i in NEUTRALS or i in dict(EXPENSES) or _num(before.get(i)) is None:
                continue
            ant, unit = before[i], next((x["unidade"] for x in a["itens"] if x["id"] == i), "R$" if i in CURRENCY else "")
            changed = v - ant
            pct = unit == "%" or i.endswith("_pct") or i == "feito_esperado"
            if abs(changed) < (5 if pct else max(1, 0.1 * abs(ant))):  # 5 pontos num %; senão, 10% e pelo menos 1
                continue
            if (changed < 0) if i in HIGHER_IS_BETTER else (changed > 0):
                unit = unit or ("%" if pct else "")
                rows.append({"app": a["app"], "nome": a["nome"], "id": i, "titulo": title_of(i, a["itens"]),
                               "antes": _fmt(ant, unit), "agora": _fmt(v, unit), "mes": _month_name(now["mes"])})
    if not with_months:
        return None
    sentence = ("Nada piorou no último mês contra o anterior." if not rows else
             f"{len(rows)} {'número piorou' if len(rows) == 1 else 'números pioraram'} em {rows[0]['mes']} contra o mês anterior.")
    return {"id": "o_que_piorou", "titulo": "O que piorou no mês", "sinal": "ruim" if rows else "bom", "frase": sentence,
            "linhas": rows[:8], **({"abrir": rows[0]["app"]} if rows else {})}


def budget(apps_):
    """Os gastos do mercado, da farmácia e do combustível (o GerencIA): o mês de agora contra a média dos 3 meses fechados de antes. Outro
    app com os mesmos números no mensal (o EconomIA) entra ao lado."""
    g = next((a for a in apps_ if a["app"] == "gerencia"), None)
    if not g or not g["mensal"]:
        return None
    current = g["mensal"][-1]
    closed = [m for m in g["mensal"][:-1] if not m.get("parcial")][-3:]
    rows = []
    for i, name in EXPENSES:
        base = [m[i] for m in closed if _num(m.get(i)) is not None]
        v = _num(current.get(i))
        if v is None or not base:
            continue
        media = sum(base) / len(base)
        other_items = [{"nome": a["nome"], "valor": _fmt(a["mensal"][-1].get(i), "R$")} for a in apps_
                  if a is not g and a["mensal"] and _num(a["mensal"][-1].get(i)) is not None]
        rows.append({"id": i, "titulo": name, "realizado": round(v), "orcamento": round(media), "texto_realizado": _fmt(v, "R$"),
                       "texto_orcamento": _fmt(media, "R$"), "acima": v > media * 1.1, **({"outros": other_items} if other_items else {})})
    if not rows:
        return None
    above = [x for x in rows if x["acima"]]
    partial = " até hoje" if current.get("parcial") else ""
    sentence = (f"{above[0]['titulo']} já passou da média dos 3 meses{partial}: {above[0]['texto_realizado']} de {above[0]['texto_orcamento']}."
             if above else f"Os gastos de {_month_name(current['mes'])}{partial} estão dentro da média dos 3 meses.")
    return {"id": "orcamento_realizado", "titulo": "Orçamento × realizado", "sinal": "ruim" if above else "bom", "frase": sentence,
            "linhas": rows, "abrir": "gerencia"}


def runs_out(apps_):
    """O que acontece nos próximos 14 dias: os números `*_14_dias` e `*_7_dias` dos apps (as contas e os compromissos da CronologIA, os lembretes do
    MemorIA, as garantias de 30 dias e os consumíveis do InventarIA, os prazos do ResolvIA…) e o dia em que o caixa do GerencIA fica negativo."""
    rows = []
    for a in apps_:
        for x in a["itens"]:
            if _due(x["id"]) and x["valor"]:
                rows.append({"app": a["app"], "nome": a["nome"], "titulo": x["titulo"], "valor": _fmt(x["valor"], x["unidade"]),
                               "detalhe": x["detalhe"], "sinal": x["sinal"]})
        neg = next((d for d in a.get("saldo_previsto") or [] if d["saldo"] < 0), None)
        if neg:
            rows.append({"app": a["app"], "nome": a["nome"], "titulo": "Caixa negativo", "valor": _fmt(neg["saldo"], "R$"),
                           "detalhe": f"no dia {neg['dia'][8:10]}/{neg['dia'][5:7]}" if len(neg["dia"]) == 10 else "", "sinal": "ruim"})
    has_source = any(_due(x["id"]) for a in apps_ for x in a["itens"]) or any(a.get("saldo_previsto") for a in apps_)
    if not has_source:
        return None
    # Com um número de 30 dias (as garantias do InventarIA), a frase diz 30 dias
    long_items = [x for a in apps_ for x in a["itens"] if x["id"].endswith("_30_dias") and _due(x["id"])]
    dialog = 30 if any(x["valor"] for x in long_items) or (long_items and not rows) else 14
    sentence = (f"{len(rows)} {'coisa acontece' if len(rows) == 1 else 'coisas acontecem'} nos próximos {dialog} dias."
             if rows else f"Nada nos próximos {dialog} dias.")
    return {"id": "acaba_14_dias", "titulo": "O que acontece em 14 dias", "sinal": "ruim" if any(x["sinal"] == "ruim" for x in rows) else
            "neutro" if rows else "bom", "frase": sentence, "linhas": rows[:10], **({"abrir": rows[0]["app"]} if rows else {})}


HOME = (("saude_da_casa", "Saúde da casa", health, None, "Os módulos não mandaram nenhum número."),
        ("carga_por_pessoa", "Carga por pessoa", workload, ("cronologia", "resolvia", "odisseia"),
         "Os módulos não dizem quem fez o quê. O gráfico aparece com mais de uma pessoa."),
        ("o_que_piorou", "O que piorou no mês", got_worse, None, "O gráfico aparece com 2 meses fechados de histórico."),
        ("orcamento_realizado", "Orçamento × realizado", budget, ("gerencia",),
         "O gráfico aparece com um mês fechado de gastos de mercado, farmácia ou combustível no GerencIA."),
        ("acaba_14_dias", "O que acontece em 14 dias", runs_out, ("inventario", "cronologia", "resolvia", "gerencia", "memoria"),
         "Os módulos não mandam o que acontece nos próximos dias."))


def home_charts(apps_):
    """Os gráficos que têm dados (para a Conversa e o quadro)."""
    return [g for g in (c[2](apps_) for c in HOME) if g]


def screen(t, links=None):
    """Os gráficos da casa para a tela Gráficos: os que têm dados e, dos outros, o porquê. Sem nenhum app do gráfico ligado, ele não
    aparece. links: {app: (o endereço do app no Home Assistant, o nome)}, para o «Abrir o <app>»."""
    links = links or {}
    answered = {a["app"] for a in t["apps"]}
    if not answered:  # nenhum app manda os números: um cartão só, com os que precisam de atualização (não cinco iguais); só fora do ar, nada
        stale_list = whys([f for f in t["faltam"] if f.get("velho")])
        return [{"id": "graficos_da_casa", "titulo": "Gráficos da casa", "sinal": "neutro", "vazio": stale_list}] if stale_list else []
    out = []
    for gid, title, make, sources, empty in HOME:
        g = make(t["apps"])
        still_missing = [f for f in t["faltam"] if sources is None or f["app"] in sources]
        why = whys(still_missing)
        if not g:
            came = answered if sources is None else answered & set(sources)
            if not why and not came:
                continue
            g = {"id": gid, "titulo": title, "sinal": "neutro", "vazio": ([empty] if came else []) + why}
        elif why:
            g = dict(_without_certainty(g, still_missing), faltam=why)
        if g.get("abrir") in links:
            g["link"] = {"href": links[g["abrir"]][0], "texto": f"Abrir {o_app({'app': g['abrir'], 'nome': links[g['abrir']][1]})}"}
        out.append(g)
    return out
