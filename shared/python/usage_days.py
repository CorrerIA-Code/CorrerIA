"""O Uso da IA guardado dia a dia: pedidos, tokens, custo, o que foi pedido e a qual IA. O Home Assistant não devolve tokens nem custo: o
app conta os próprios pedidos e estima os tokens pelo tamanho do texto. O CorrerIA devolve os tokens de verdade e o custo estimado."""
import os
import re
import threading
import time
from datetime import datetime, timedelta

from shared import ai_errors, central_ai, kept_copies

LATEST = 40
# os nomes dos campos guardados e na resposta à tela: cada app nasceu com os seus, e o que já está gravado não muda
ENGLISH = {"dias": "days", "ultimas": "recent", "chamadas": "calls", "erros": "errors", "cota": "quota", "imagens": "images", "segundos": "seconds", "tipos": "kinds",
          "ias": "entities", "quando": "at", "tipo": "kind", "ia": "entity", "resultado": "result", "erro": "error", "hoje": "today", "semana": "week", "mes": "month",
          "dia": "day", "desde": "since"}
PORTUGUESE = {k: k for k in ENGLISH}


def day_of(ts=None):
    t = time.time() if ts is None else ts
    if os.environ.get("TZ"):
        return time.strftime("%Y-%m-%d", time.localtime(t))
    return time.strftime("%Y-%m-%d", time.gmtime(t - 3 * 3600))  # sem fuso no ambiente: horário de Brasília


def is_quota(msg):
    """A IA recusou pelo limite, pelo crédito ou pelo gasto da conta."""
    return ai_errors.is_quota(msg)


def request_ai(entity):
    """De qual IA foi o pedido (o Agrupar por IA do custo), pelo nome da entidade: claude, gemini, chatgpt, openrouter ou vazio."""
    e = str(entity or "").lower()
    return next((ia for ia, names in (("openrouter", ("openrouter",)), ("claude", ("claude", "anthropic")), ("gemini", ("gemini", "google")), ("chatgpt", ("gpt", "openai"))) if any(n in e for n in names)), "")


class UsageByDay:
    def __init__(self, app, sensor, read, write, now, names=PORTUGUESE, today=day_of, by_ai=True):
        """ler e gravar(u): o que está guardado. agora: a hora escrita em cada pedido. by_ai: guarda de qual IA foi cada custo."""
        self.app, self.sensor, self.read, self.write, self.now, self.names, self.today, self.by_ai = app, sensor, read, write, now, names, today, by_ai
        self.lock = threading.Lock()
        self.options = dict  # as opções da casa: o app troca, e por quantos dias guardar sai delas

    def ai_of_day(self, day):
        """A IA do custo que ficou sem ela num dia (os pedidos antigos não a anotavam). Só os pedidos ao CorrerIA têm custo, e o dia guarda
        a quais IAs pediu: se foi a uma só do CorrerIA, o custo é dela; a duas, ou a nenhuma, fica sem (sem adivinhar)."""
        requested = (day.get(self.names["ias"]) if isinstance(day, dict) else None) or {}
        ais = {request_ai(e) for e, n in requested.items() if n and (central_ai.is_central(e) or e in central_ai.AIS.values())} - {""}
        return ais.pop() if len(ais) == 1 else ""

    def record(self, kind, entity, input_data, exit_, image_list, seconds, result, error="", expense=None):
        """entrada e saida: os caracteres que foram e voltaram. gasto (o que vem do CorrerIA): {entrada, saida, custo_usd, precos_de?}."""
        n, keep = self.names, kept_copies.usage_days(self.options())
        tokens, cost = round((input_data + exit_) / 4), 0  # estimativa: uns 4 caracteres por token, só o texto
        if expense:
            tokens, cost = int(expense.get("entrada") or 0) + int(expense.get("saida") or 0), float(expense.get("custo_usd") or 0)
        with self.lock:
            u = self.read() or {}
            days = u.setdefault(n["dias"], {})
            d = days.setdefault(self.today(), {})
            for k, v in ((n["chamadas"], 1), ("tokens", tokens), (n["imagens"], image_list), (n["segundos"], round(seconds, 1)),
                         (n["erros"], 0 if result in ("ok", "cota") else 1), (n["cota"], 1 if result == "cota" else 0)):
                d[k] = round(d.get(k, 0) + v, 1)
            if cost:
                d["custo_usd"] = round(d.get("custo_usd", 0) + cost, 6)
                c = d.setdefault("custo_tipos", {}).setdefault(kind, {"usd": 0, "tokens": 0})
                c["usd"], c["tokens"] = round(c["usd"] + cost, 6), c["tokens"] + tokens
                if self.by_ai:
                    c["chamadas"] = int(c.get("chamadas") or 0) + 1
                    if ia := request_ai(entity):
                        self._sum_up(c.setdefault("ias", {}), ia, cost, tokens, 1)
            if expense and isinstance(expense.get("precos_de"), str) and expense["precos_de"]:  # o mês da tabela de preços do CorrerIA
                d["precos_de"] = expense["precos_de"]
            name = entity or "padrão do Home Assistant"
            for group, key in ((n["tipos"], kind), (n["ias"], name)):
                g = d.setdefault(group, {})
                g[key] = g.get(key, 0) + 1
            for stale in kept_copies.surplus(sorted(days, reverse=True), keep):
                del days[stale]
            new_item = {n["quando"]: self.now(), n["tipo"]: kind, n["ia"]: name, n["resultado"]: result, n["segundos"]: round(seconds, 1), "tokens": tokens, n["imagens"]: image_list}
            if cost:
                new_item["custo_usd"] = round(cost, 6)
            if result != "ok" and error:
                new_item[n["erro"]] = re.sub(r"\s+", " ", str(error)).strip()[:300]  # o motivo, para a tela mostrar
            u[n["ultimas"]] = [new_item, *(u.get(n["ultimas"]) or [])][:LATEST]
            self.write(u)

    @staticmethod
    def _sum_up(ais, ia, usd, tokens, calls):
        z = ais.setdefault(ia, {"usd": 0, "tokens": 0, "chamadas": 0})
        z["usd"], z["tokens"], z["chamadas"] = round(z["usd"] + usd, 6), z["tokens"] + tokens, z["chamadas"] + calls

    def _costs(self, days):
        """O custo e os tokens de cada tipo de pedido e, com by_ai, de cada IA dentro dele."""
        kinds = {}
        for day in days:
            for t, c in (day.get("custo_tipos") or {}).items():
                if not isinstance(c, dict):
                    continue
                y = kinds.setdefault(t, {"usd": 0, "tokens": 0, **({"chamadas": 0, "ias": {}} if self.by_ai else {})})
                usd, tokens, calls = float(c.get("usd") or 0), int(c.get("tokens") or 0), int(c.get("chamadas") or 0)
                y["usd"], y["tokens"] = round(y["usd"] + usd, 6), y["tokens"] + tokens
                if not self.by_ai:
                    continue
                y["chamadas"] += calls
                for ia, x in (c.get("ias") or {}).items():
                    if isinstance(x, dict):
                        xu, xt, xc = float(x.get("usd") or 0), int(x.get("tokens") or 0), int(x.get("chamadas") or 0)
                        self._sum_up(y["ias"], ia, xu, xt, xc)
                        usd, tokens, calls = usd - xu, tokens - xt, calls - xc
                ia = self.ai_of_day(day) if usd > 0.0000005 or tokens > 0 else ""
                if ia:
                    self._sum_up(y["ias"], ia, max(0.0, usd), max(0, tokens), max(0, calls))
        return kinds

    def summary(self):
        """Hoje, os últimos 7 dias, este mês, os 7 dias um a um e os últimos pedidos."""
        n = self.names
        with self.lock:
            u = self.read() or {}
        days = {k: v for k, v in (u.get(n["dias"]) or {}).items() if isinstance(v, dict)}
        today = self.today()
        week = [(datetime.strptime(today, "%Y-%m-%d") - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]
        accounts = [n["chamadas"], n["erros"], n["cota"], "tokens", n["imagens"], n["segundos"]]

        def total(keys):
            t = {**dict.fromkeys(accounts, 0), "custo_usd": 0, n["tipos"]: {}, n["ias"]: {}}
            for d in (days.get(k) or {} for k in keys):
                for c in accounts:
                    t[c] = round(t[c] + (d.get(c) or 0), 1)
                t["custo_usd"] = round(t["custo_usd"] + (d.get("custo_usd") or 0), 6)
                for group in (n["tipos"], n["ias"]):
                    for name, q in (d.get(group) or {}).items():
                        t[group][name] = t[group].get(name, 0) + q
            return t

        of_month = [days[k] for k in sorted(days) if k[:7] == today[:7]]
        month = {**total([k for k in days if k[:7] == today[:7]]), "custo_tipos": self._costs(of_month)}
        price_values = [d["precos_de"] for d in of_month if isinstance(d.get("precos_de"), str)]  # o do último dia que trouxe um, para a nota do custo
        if price_values:
            month["precos_de"] = price_values[-1]
        return {n["hoje"]: total([today]), n["semana"]: total(week), n["mes"]: month,
                n["dias"]: [{n["dia"]: k, **{c: (days.get(k) or {}).get(c, 0) for c in accounts[:3]}} for k in week],
                n["ultimas"]: (u.get(n["ultimas"]) or [])[:12], n["desde"]: min(days) if days else None, "sensor": self.sensor}

    def state(self):
        """O sensor do Home Assistant com os pedidos de hoje, para painel e automação."""
        n, r = self.names, self.summary()
        h, last = r[n["hoje"]], r[n["ultimas"]]
        return {"state": int(h[n["chamadas"]]), "attributes": {
            "friendly_name": f"{self.app}: chamadas de IA hoje", "icon": "mdi:robot-outline", "unit_of_measurement": "chamadas", "state_class": "total_increasing",
            "erros": int(h[n["erros"]]), "cota_excedida": int(h[n["cota"]]), "tokens_texto_estimados": int(h["tokens"]), "imagens": int(h[n["imagens"]]),
            "por_tipo": h[n["tipos"]], "ultimos_7_dias": int(r[n["semana"]][n["chamadas"]]), "este_mes": int(r[n["mes"]][n["chamadas"]]),
            "ultima_chamada": last[0][n["quando"]] if last else None}}
