"""O dia do EconomIA é o da casa: em Manaus, em Rio Branco e em Noronha, perto da meia-noite, a compra, a oferta e a reposição contam pelo relógio de lá.

O fuso vale para o processo inteiro: cada cidade roda num Python só dela."""
import json
import os
import subprocess
import sys
import time
import unittest
from datetime import datetime

from support import read_screen

# o nome do fuso, que o Home Assistant e o site dão, e a forma curta, a única que o Windows entende
ZONES = {"Brasília": ("America/Sao_Paulo", "BRT3"), "Manaus": ("America/Manaus", "AMT4"), "Rio Branco": ("America/Rio_Branco", "ACT5"), "Noronha": ("America/Noronha", "FNT2")}

ASK = r'''
import json, sys, time
from unittest import mock
from support import server, clean, category


def ask(S, instant):
    out = {}
    with mock.patch.object(time, "time", lambda: instant):
        iso = S.datetime.fromtimestamp(instant, S.timezone.utc).isoformat(timespec="seconds")
        out["today"], out["month"], out["usage"] = S.today_br(), S._month_br(), S.after(S.dates, "today_br")()
        of = {"versao": 2, "gerado_em": iso, "categorias": [category("mercados", [("sol", "Mercado Sol", 1.0)])],
              "lista": [{"produto": "Arroz 5 kg", "precos": {"sol": 24.9}, "vistos": {"sol": {"em": iso}}}]}
        out["searched"] = S._when_search(of)
        S.write_config({"cep": "01001000", "raio_km": 2, "categorias": ["mercados"], "lista": [{"produto": "Arroz 5 kg", "qtd": 1}]})
        S.write_json(S.OFFERS, of)
        S.write_json(S.DAY_PRICES, {})
        with mock.patch.object(S.dates, "now", lambda: iso):  # o dates.now() lê o relógio do sistema, que já pode estar noutro dia
            S.note_prices()
        out["history"] = sorted(S.read_json(S.DAY_PRICES, {})["arroz 5 kg"]["dias"])
        out["list"] = S._tool_list({}, S.load_config(), of)
        out["seen"] = S.watched_before({"vistos": {"sol": {"em": S.datetime.fromtimestamp(instant - 86400, S.timezone.utc).isoformat()}}}, iso)
        out["post"] = S.flyer_posts([{"id": "1", "media_type": "IMAGE", "media_url": "https://a.com.br/1.jpg", "caption": "Ofertas da semana",
                                      "timestamp": iso.replace("+00:00", "+0000")}])[0]["de"]
        with mock.patch.object(S, "graph_get", lambda *a, **k: {"data": {"expires_at": int(instant)}}):
            out["key"] = S.insta_validity("x")
    return out


S, folder, log = server()
try:
    print("RESULT " + json.dumps([ask(S, float(t)) for t in sys.argv[1:]]))
finally:
    clean(folder)
'''
# 23:30 em Manaus e 22:30 em Rio Branco · 00:30 do ano novo em Noronha · 00:30 em Manaus e 23:30 em Rio Branco
INSTANTS = ("2026-12-31T03:30:00+00:00", "2027-01-01T02:30:00+00:00", "2026-12-31T04:30:00+00:00")


def ask(zone):
    name, short = ZONES[zone]
    env = dict(os.environ, TZ=name if hasattr(time, "tzset") else short, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-c", ASK, *(str(datetime.fromisoformat(t).timestamp()) for t in INSTANTS)], cwd=os.path.dirname(os.path.abspath(__file__)), env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=60, check=False)
    lines = [row for row in r.stdout.splitlines() if row.startswith("RESULT ")]
    assert lines, r.stdout[-500:] + r.stderr[-2000:]
    return json.loads(lines[0][7:])


class HouseDay(unittest.TestCase):
    def check(self, zone, *days):
        for instant, day, out in zip(INSTANTS, days, ask(zone), strict=True):
            with self.subTest(instant=instant):
                br = "/".join(reversed(day.split("-")))
                self.assertEqual([out["today"], out["month"], out["usage"], out["history"]], [day, day[:7], day, [day]])
                self.assertEqual(out["searched"], f"da busca de {br}")
                self.assertIn(f"Preços da última busca, de {br}.", out["list"])
                self.assertLess(out["seen"]["sol"], day)
                self.assertEqual(out["post"], day)
                self.assertEqual(out["key"], f" A chave vale até {br}.")

    def test_em_manaus_o_dia_vira_uma_hora_depois_de_brasilia(self):
        self.check("Manaus", "2026-12-30", "2026-12-31", "2026-12-31")

    def test_em_rio_branco_vira_duas_horas_depois(self):
        self.check("Rio Branco", "2026-12-30", "2026-12-31", "2026-12-30")

    def test_em_noronha_vira_antes_com_o_mes_e_o_ano(self):
        self.check("Noronha", "2026-12-31", "2027-01-01", "2026-12-31")

    def test_em_brasilia_segue_como_era(self):
        self.check("Brasília", "2026-12-31", "2026-12-31", "2026-12-31")


class DeviceDay(unittest.TestCase):
    def test_a_tela_usa_o_dia_do_aparelho(self):
        page = read_screen()
        self.assertNotIn("America/Sao_Paulo", page)
        self.assertIn("function todayISO(){ return fmtDayISO.format(new Date()); }", page)


if __name__ == "__main__":
    unittest.main()
