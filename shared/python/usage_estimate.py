"""O Uso da IA do CorrerIA e do OdisseIA: o Home Assistant não devolve tokens nem custo, então o app conta as próprias chamadas e estima os
tokens pelo tamanho do texto (uns 4 caracteres por token). Ficam os totais dos dias que a casa escolheu e as últimas 40 chamadas, em /data/uso_ia.json ou
onde o app disser (o _store). Os tipos são os de cada app: whatsapp, conversa, foto (a Conversa com uma foto) e pesquisa (a pesquisa na
internet da Conversa)."""
import json
import os
import re
import threading
from datetime import date, datetime, timedelta

from shared import ai_errors, kept_copies, safe_files

LATEST = 40
ACCOUNTS = ("chamadas", "erros", "cota", "tokens", "segundos")


def result(error):
    """ok | cota (sem cota ou limite de pedidos) | formato (a resposta não era o JSON esperado) | erro."""
    if not error:
        return "ok"
    m = str(error)
    if ai_errors.is_quota(m):
        return "cota"
    if re.search(r"json|formato|deu para ler a resposta|unexpected token|parse", m, re.I):
        return "formato"
    return "erro"


class Usage:
    def __init__(self, file):
        self.file = file
        self.lock = threading.Lock()
        self.options = dict  # as opções da casa: o app troca, e por quantos dias guardar sai delas

    def read(self):
        return safe_files.read_dict(self.file)

    def record(self, kind, input_data=0, exit_=0, seconds=0.0, error=None, now=None, ia=""):
        """Uma chamada: o tipo, os caracteres que foram e voltaram, quanto tempo levou, como terminou e qual IA."""
        now, keep = now or datetime.now(), kept_copies.usage_days(self.options())
        res = result(error)
        tokens = round((int(input_data) + int(exit_)) / 4)
        with self.lock:
            u = self.read()
            days = u["dias"] if isinstance(u.get("dias"), dict) else {}
            d = days.setdefault(now.date().isoformat(), {})
            total = {"chamadas": 1, "tokens": tokens, "segundos": round(seconds, 1), "erros": 0 if res in ("ok", "cota") else 1, "cota": 1 if res == "cota" else 0}
            for k, v in total.items():
                d[k] = round((d.get(k) or 0) + v, 1)
            d.setdefault("tipos", {})
            d["tipos"][kind] = d["tipos"].get(kind, 0) + 1
            for stale in kept_copies.surplus(sorted(days, reverse=True), keep):
                del days[stale]
            u["dias"] = days
            last = u["ultimas"] if isinstance(u.get("ultimas"), list) else []
            new_one = {"quando": now.isoformat(timespec="seconds"), "tipo": kind, "resultado": res, "segundos": round(seconds, 1), "tokens": tokens}
            if ia:
                new_one["ia"] = str(ia)[:60]
            if res != "ok" and error:
                new_one["erro"] = str(error)[:200]  # o motivo, embaixo da chamada (como nos outros apps)
            u["ultimas"] = ([new_one, *last])[:LATEST]
            self._store(u)

    def _store(self, u):
        tmp = self.file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(u, f, ensure_ascii=False)
        os.replace(tmp, self.file)

    def summary(self, today=None):
        """Hoje, os últimos 7 dias, este mês, os 7 dias um a um e as últimas chamadas."""
        today = today or date.today()
        u = self.read()
        days = u.get("dias") if isinstance(u.get("dias"), dict) else {}
        week = [(today - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]

        def total(keys):
            t = {k: 0 for k in ACCOUNTS}
            t["tipos"] = {}
            for k in keys:
                d = days.get(k) or {}
                for c in ACCOUNTS:
                    t[c] = round(t[c] + (d.get(c) or 0), 1)
                for n, v in (d.get("tipos") or {}).items():
                    t["tipos"][n] = t["tipos"].get(n, 0) + v
            return t

        month = today.isoformat()[:7]
        return {
            "hoje": total([today.isoformat()]),
            "semana": total(week),
            "mes": total([k for k in days if k[:7] == month]),
            "dias": [{"dia": k, **{c: (days.get(k) or {}).get(c, 0) for c in ("chamadas", "erros", "cota")}} for k in week],
            "ultimas": (u.get("ultimas") if isinstance(u.get("ultimas"), list) else [])[:12],
        }
