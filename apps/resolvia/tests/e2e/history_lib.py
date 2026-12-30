# An invented history for the visual tests of the trend charts (Mais › Gráficos and the Relatório): 35 days of snapshots (the late ones going down,
# the queue shrinking) and of completions (Ana, Beto, Carla; two repeated tasks), as the server writes them in DATA_DIR (historico_dias.json,
# historico_itens.json). Invented data only.
import json
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Sao_Paulo")
MS_PER_DAY = 86400000


def seed(data, home="todo.casa", another="todo.shopping_list", days=35, places7=None):
    """Writes the two files of the history in `data` (before the app starts). Today stays for the app. lugares7: {"rc": {room id: n}, "ec": {item id:
    n}} of the first list 7 days ago (Por cômodo and Por bens with the change in 7 days)."""
    half_day = datetime.now(TZ).replace(hour=12, minute=0, second=0, microsecond=0)
    today_ms = int(half_day.timestamp() * 1000)
    ymd = lambda k: (half_day - timedelta(days=k)).strftime("%Y-%m-%d")
    d = {}
    for k in range(days, 0, -1):
        late = 1 if k <= 3 else 2 if k <= 10 else 3 if k <= 20 else 4  # going down: 2 a week ago, 1 today
        d[ymd(k)] = {"l": {home: {"p": 12 if k >= 7 else 11, "a": late, "h": 1 if k % 4 == 0 else 0, "c": 2 if k % 3 == 0 else 1, "f": 2},
                           another: {"p": 3, "a": 0, "h": 0, "c": 1 if k % 2 else 0, "f": 1}}, "q": {}}
        if k == 7 and places7:
            d[ymd(k)]["l"][home].update(places7)
    who = ["Ana", "Beto", "Ana", "Carla", None, "Ana", "Beto"]
    done_list = []
    for k in range(28, 0, -1):
        at = today_ms - k * MS_PER_DAY - 2 * 3600000
        q = who[k % len(who)]
        done_list.append({"em": at, "l": home, "u": f"h{k}", **({"q": q} if q else {})})
        if k % 3 == 0:  # Regar as plantas: in time, but once
            done_list.append({"em": at + 60000, "l": home, "u": "rega", "r": "rega", "n": "Regar as plantas", "ok": k != 9})
        if k % 7 == 0:  # Tirar o lixo: late twice
            done_list.append({"em": at + 120000, "l": home, "u": "lixo", "r": "lixo", "n": "Tirar o lixo", "ok": k > 14})
    Path(f"{data}/historico_dias.json").write_text(json.dumps({"versao": 1, "inicio": ymd(days), "dias": d}), encoding="utf-8")
    Path(f"{data}/historico_itens.json").write_text(json.dumps({"versao": 1, "vistos": {}, "feitas": done_list}), encoding="utf-8")
