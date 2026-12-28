"""O Uso da IA guardado dia a dia: pedidos, tokens, custo, o que foi pedido e a qual IA (o GerencIA, o InventarIA e o EconomIA). O Home
Assistant não devolve tokens nem custo: o app conta os próprios pedidos e estima os tokens pelo tamanho do texto. O CorrerIA devolve os
tokens de verdade e o custo estimado. Só biblioteca padrão."""
import os
import re
import threading
import time
from datetime import datetime, timedelta

from shared import central_ia

DIAS = 120
ULTIMAS = 40
# os nomes dos campos guardados e na resposta à tela: cada app nasceu com os seus, e o que já está gravado não muda
INGLES = {"dias": "days", "ultimas": "recent", "chamadas": "calls", "erros": "errors", "cota": "quota", "imagens": "images", "segundos": "seconds", "tipos": "kinds",
          "ias": "entities", "quando": "at", "tipo": "kind", "ia": "entity", "resultado": "result", "erro": "error", "hoje": "today", "semana": "week", "mes": "month",
          "dia": "day", "desde": "since"}
PORTUGUES = {k: k for k in INGLES}


def dia_de(ts=None):
    t = time.time() if ts is None else ts
    if os.environ.get("TZ"):
        return time.strftime("%Y-%m-%d", time.localtime(t))
    return time.strftime("%Y-%m-%d", time.gmtime(t - 3 * 3600))  # sem fuso no ambiente: horário de Brasília


def e_cota(msg):
    t = str(msg or "").lower()
    return any(x in t for x in ("429", "quota", "resource_exhausted", "rate limit", "chegou ao limite de uso"))


def ia_do_pedido(entidade):
    """De qual IA foi o pedido (o Agrupar por IA do custo), pelo nome da entidade: claude, gemini, chatgpt ou vazio."""
    e = str(entidade or "").lower()
    return next((ia for ia, nomes in (("claude", ("claude", "anthropic")), ("gemini", ("gemini", "google")), ("chatgpt", ("gpt", "openai"))) if any(n in e for n in nomes)), "")


class UsoPorDia:
    def __init__(self, app, sensor, ler, gravar, agora, nomes=PORTUGUES, hoje=dia_de, por_ia=True):
        """ler e gravar(u): o que está guardado. agora: a hora escrita em cada pedido. por_ia: guarda de qual IA foi cada custo."""
        self.app, self.sensor, self.ler, self.gravar, self.agora, self.nomes, self.hoje, self.por_ia = app, sensor, ler, gravar, agora, nomes, hoje, por_ia
        self.trava = threading.Lock()

    def ia_do_dia(self, dia):
        """A IA do custo que ficou sem ela num dia (os pedidos antigos não a anotavam). Só os pedidos ao CorrerIA têm custo, e o dia guarda
        a quais IAs pediu: se foi a uma só do CorrerIA, o custo é dela; a duas, ou a nenhuma, fica sem (sem adivinhar)."""
        pedidas = (dia.get(self.nomes["ias"]) if isinstance(dia, dict) else None) or {}
        ias = {ia_do_pedido(e) for e, n in pedidas.items() if n and (central_ia.eh_central(e) or e in central_ia.IAS.values())} - {""}
        return ias.pop() if len(ias) == 1 else ""

    def registrar(self, tipo, entidade, entrada, saida, imagens, segundos, resultado, erro="", gasto=None):
        """entrada e saida: os caracteres que foram e voltaram. gasto (o que vem do CorrerIA): {entrada, saida, custo_usd, precos_de?}."""
        n = self.nomes
        tokens, custo = round((entrada + saida) / 4), 0  # estimativa: uns 4 caracteres por token, só o texto
        if gasto:
            tokens, custo = int(gasto.get("entrada") or 0) + int(gasto.get("saida") or 0), float(gasto.get("custo_usd") or 0)
        with self.trava:
            u = self.ler() or {}
            dias = u.setdefault(n["dias"], {})
            d = dias.setdefault(self.hoje(), {})
            for k, v in ((n["chamadas"], 1), ("tokens", tokens), (n["imagens"], imagens), (n["segundos"], round(segundos, 1)),
                         (n["erros"], 0 if resultado in ("ok", "cota") else 1), (n["cota"], 1 if resultado == "cota" else 0)):
                d[k] = round(d.get(k, 0) + v, 1)
            if custo:
                d["custo_usd"] = round(d.get("custo_usd", 0) + custo, 6)
                c = d.setdefault("custo_tipos", {}).setdefault(tipo, {"usd": 0, "tokens": 0})
                c["usd"], c["tokens"] = round(c["usd"] + custo, 6), c["tokens"] + tokens
                if self.por_ia:
                    c["chamadas"] = int(c.get("chamadas") or 0) + 1
                    if ia := ia_do_pedido(entidade):
                        self._somar(c.setdefault("ias", {}), ia, custo, tokens, 1)
            if gasto and isinstance(gasto.get("precos_de"), str) and gasto["precos_de"]:  # o mês da tabela de preços do CorrerIA
                d["precos_de"] = gasto["precos_de"]
            nome = entidade or "padrão do Home Assistant"
            for grupo, chave in ((n["tipos"], tipo), (n["ias"], nome)):
                g = d.setdefault(grupo, {})
                g[chave] = g.get(chave, 0) + 1
            for velho in sorted(dias)[:-DIAS]:
                del dias[velho]
            novo = {n["quando"]: self.agora(), n["tipo"]: tipo, n["ia"]: nome, n["resultado"]: resultado, n["segundos"]: round(segundos, 1), "tokens": tokens, n["imagens"]: imagens}
            if custo:
                novo["custo_usd"] = round(custo, 6)
            if resultado != "ok" and erro:
                novo[n["erro"]] = re.sub(r"\s+", " ", str(erro)).strip()[:300]  # o motivo, para a tela mostrar
            u[n["ultimas"]] = [novo, *(u.get(n["ultimas"]) or [])][:ULTIMAS]
            self.gravar(u)

    @staticmethod
    def _somar(ias, ia, usd, tokens, chamadas):
        z = ias.setdefault(ia, {"usd": 0, "tokens": 0, "chamadas": 0})
        z["usd"], z["tokens"], z["chamadas"] = round(z["usd"] + usd, 6), z["tokens"] + tokens, z["chamadas"] + chamadas

    def _custos(self, dias):
        """O custo e os tokens de cada tipo de pedido e, com por_ia, de cada IA dentro dele."""
        tipos = {}
        for dia in dias:
            for t, c in (dia.get("custo_tipos") or {}).items():
                if not isinstance(c, dict):
                    continue
                y = tipos.setdefault(t, {"usd": 0, "tokens": 0, **({"chamadas": 0, "ias": {}} if self.por_ia else {})})
                usd, tokens, chamadas = float(c.get("usd") or 0), int(c.get("tokens") or 0), int(c.get("chamadas") or 0)
                y["usd"], y["tokens"] = round(y["usd"] + usd, 6), y["tokens"] + tokens
                if not self.por_ia:
                    continue
                y["chamadas"] += chamadas
                for ia, x in (c.get("ias") or {}).items():
                    if isinstance(x, dict):
                        xu, xt, xc = float(x.get("usd") or 0), int(x.get("tokens") or 0), int(x.get("chamadas") or 0)
                        self._somar(y["ias"], ia, xu, xt, xc)
                        usd, tokens, chamadas = usd - xu, tokens - xt, chamadas - xc
                ia = self.ia_do_dia(dia) if usd > 0.0000005 or tokens > 0 else ""
                if ia:
                    self._somar(y["ias"], ia, max(0.0, usd), max(0, tokens), max(0, chamadas))
        return tipos

    def resumo(self):
        """Hoje, os últimos 7 dias, este mês, os 7 dias um a um e os últimos pedidos."""
        n = self.nomes
        with self.trava:
            u = self.ler() or {}
        dias = {k: v for k, v in (u.get(n["dias"]) or {}).items() if isinstance(v, dict)}
        hoje = self.hoje()
        semana = [(datetime.strptime(hoje, "%Y-%m-%d") - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]
        contas = [n["chamadas"], n["erros"], n["cota"], "tokens", n["imagens"], n["segundos"]]

        def total(chaves):
            t = {**dict.fromkeys(contas, 0), "custo_usd": 0, n["tipos"]: {}, n["ias"]: {}}
            for d in (dias.get(k) or {} for k in chaves):
                for c in contas:
                    t[c] = round(t[c] + (d.get(c) or 0), 1)
                t["custo_usd"] = round(t["custo_usd"] + (d.get("custo_usd") or 0), 6)
                for grupo in (n["tipos"], n["ias"]):
                    for nome, q in (d.get(grupo) or {}).items():
                        t[grupo][nome] = t[grupo].get(nome, 0) + q
            return t

        do_mes = [dias[k] for k in sorted(dias) if k[:7] == hoje[:7]]
        mes = {**total([k for k in dias if k[:7] == hoje[:7]]), "custo_tipos": self._custos(do_mes)}
        precos = [d["precos_de"] for d in do_mes if isinstance(d.get("precos_de"), str)]  # o do último dia que trouxe um, para a nota do custo
        if precos:
            mes["precos_de"] = precos[-1]
        return {n["hoje"]: total([hoje]), n["semana"]: total(semana), n["mes"]: mes,
                n["dias"]: [{n["dia"]: k, **{c: (dias.get(k) or {}).get(c, 0) for c in contas[:3]}} for k in semana],
                n["ultimas"]: (u.get(n["ultimas"]) or [])[:12], n["desde"]: min(dias) if dias else None, "sensor": self.sensor}

    def estado(self):
        """O sensor do Home Assistant com os pedidos de hoje, para painel e automação."""
        n, r = self.nomes, self.resumo()
        h, ult = r[n["hoje"]], r[n["ultimas"]]
        return {"state": int(h[n["chamadas"]]), "attributes": {
            "friendly_name": f"{self.app}: chamadas de IA hoje", "icon": "mdi:robot-outline", "unit_of_measurement": "chamadas", "state_class": "total_increasing",
            "erros": int(h[n["erros"]]), "cota_excedida": int(h[n["cota"]]), "tokens_texto_estimados": int(h["tokens"]), "imagens": int(h[n["imagens"]]),
            "por_tipo": h[n["tipos"]], "ultimos_7_dias": int(r[n["semana"]][n["chamadas"]]), "este_mes": int(r[n["mes"]][n["chamadas"]]),
            "ultima_chamada": ult[0][n["quando"]] if ult else None}}
