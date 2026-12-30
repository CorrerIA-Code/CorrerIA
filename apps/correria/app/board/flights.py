"""Os voos e as cotas no quadro."""

import datetime
import re
from data import tables
from board import house
from board import lines
from shared.text import fold_keep_spaces


def _quotas(items):
    """Limites das integrações: junta a ferramenta `cotas` de todos os apps ({app, apis: [{nome, periodo, usadas,
    limite, restam, real}]}), ordenadas por maior uso (% primeiro) com barra e alerta a partir de 80%. Em frase
    («restam 202 neste mês», «acabou hoje») e o resumo sem repetir o título."""
    if not isinstance(items, list):
        return []
    rows, apps_with, near = [], set(), 0
    for block in items:
        if not isinstance(block, dict):
            continue
        app_name = str(block.get("app") or "").strip()
        for a in block.get("apis") if isinstance(block.get("apis"), list) else []:
            if not isinstance(a, dict) or not a.get("nome"):
                continue
            name = str(a["nome"]).strip()
            label = f"{name} · {app_name}" if app_name else name
            total = a.get("periodo") == "total"  # o que não volta com o tempo: as fontes de um notebook
            when = "" if total else " hoje" if a.get("periodo") == "dia" else " neste mês"
            us, lim, rest = a.get("usadas"), a.get("limite"), a.get("restam")
            if app_name:
                apps_with.add(app_name)
            if isinstance(lim, (int, float)) and lim > 0 and isinstance(us, (int, float)):
                u, l_ = max(0, int(round(us))), int(round(lim))
                r = max(0, int(round(rest))) if isinstance(rest, (int, float)) else max(0, l_ - u)
                pct = u / l_
                alert = pct >= 0.8 or r == 0
                if alert:
                    near += 1
                remains = f"{'resta' if r == 1 else 'restam'} {lines._num_int(r)}{when}" if r else "cheio" if total else f"acabou{when}"
                rows.append((pct, {
                    "nome": label,
                    "valor": f"{lines._num_int(u)} de {lines._num_int(l_)}{' fontes' if total else ''} · {remains}",
                    "n": u, "de": l_,
                    **({"tom": "atrasado"} if alert else {}),
                    "cartao": {"ic": "sensor", "grande": f"{min(100, round(pct * 100))}%", "pequeno": remains[0].upper() + remains[1:]},
                }))
            elif isinstance(us, (int, float)):
                u = max(0, int(round(us)))
                usages = f"{'consulta' if u == 1 else 'consultas'}{when}"
                rows.append((-1.0, {
                    "nome": label,
                    "valor": f"{lines._num_int(u)} {usages}",
                    "cartao": {"ic": "sensor", "grande": lines._num_int(u), "pequeno": usages},
                }))
            else:
                rows.append((-2.0, {
                    "nome": label,
                    "valor": "Sem consulta ainda",
                    "cartao": {"ic": "sensor", "grande": "—", "pequeno": "sem consulta"},
                }))
    if not rows:
        return [lines._nothing("Nenhuma integração com chave configurada")]
    rows.sort(key=lambda x: (-x[0], fold_keep_spaces(x[1]["nome"])))
    n_apis, n_apps = len(rows), len(apps_with)
    n = near or n_apis
    summary = f"{n} {'integração' if n == 1 else 'integrações'}" + (" perto do limite" if near else f" em {n_apps} {'módulo' if n_apps == 1 else 'módulos'}" if n_apps else "")
    hero = {"nome": summary, "valor": "", "destaque": True, **({"tom": "atrasado"} if near else {})}
    return [hero] + [x[1] for x in rows[:14]]


def _flight_dt(s):
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})", str(s or "").strip())
    if not m:
        return None
    try:
        return datetime.datetime(*(int(x) for x in m.groups()))
    except ValueError:
        return None


def _minutes_left(mins):
    mins = max(0, int(round(mins)))
    if mins < 60:
        return f"Em {mins} min" if mins > 0 else "Agora"
    h, m = divmod(mins, 60)
    if h < 24:
        return f"Em {h}h {m:02d}min" if m else f"Em {h}h"
    d = h // 24
    return "Amanhã" if d == 1 else f"Faltam {d} dias"


def _flight(text, now=None):
    """Próximo voo (AirLabs, da ferramenta `voos` da CronologIA): quanto tempo falta, origem → destino, horário,
    terminal, portão e situação, com payload `voo` para o cartão de embarque."""
    d = house._json_of(text)
    if d is None or not isinstance(d.get("voos"), list):
        return []
    now = now or datetime.datetime.now().replace(tzinfo=None)
    today = now.date()
    yesterday = (today - datetime.timedelta(days=1)).isoformat()
    actives = []
    for v in d["voos"]:
        if not isinstance(v, dict) or not v.get("codigo"):
            continue
        data = str(v.get("data") or "")[:10]
        st = v.get("status") if isinstance(v.get("status"), dict) else {}
        status = str(st.get("situacao") or "")
        if data and data < yesterday and status != "active":
            continue
        if data and data < today.isoformat() and status == "landed":
            continue
        actives.append(v)
    if not actives:
        return [lines._nothing("Nenhum voo acompanhado" if d.get("tem_chave") else "Configure a AirLabs no CronologIA, em Integrações")]
    actives.sort(key=lambda v: (
        0 if (v.get("status") or {}).get("situacao") == "active" else 1,
        str(v.get("data") or ""),
        str((v.get("status") or {}).get("partida_prev") or "9999"),
        str(v.get("codigo") or ""),
    ))
    out = []
    for v in actives[:4]:
        code_id = str(v.get("codigo") or "").strip().upper()
        note = str(v.get("nota") or "").strip()
        data = str(v.get("data") or "")[:10]
        br_date = f"{data[8:10]}/{data[5:7]}" if len(data) == 10 and data[4] == "-" else ""
        st = v.get("status") if isinstance(v.get("status"), dict) else {}
        status = str(st.get("situacao") or "")
        status_txt = str(st.get("situacao_txt") or "")
        orig = str(st.get("origem") or "").upper()
        dest = str(st.get("destino") or "").upper()
        orig_name = tables.airport_city(orig)
        dest_name = tables.airport_city(dest)
        delay = int(st.get("atraso_min") or 0)
        part_s = st.get("partida_est") or st.get("partida_prev") or ""
        arr_s = st.get("chegada_est") or st.get("chegada_prev") or ""
        part_dt, arr_dt = _flight_dt(part_s), _flight_dt(arr_s)
        time = part_dt.strftime("%H:%M") if part_dt else ""
        arrival = arr_dt.strftime("%H:%M") if arr_dt else ""
        term = str(st.get("terminal_partida") or "").strip()
        gate = str(st.get("portao_partida") or "").strip()
        hue = ""
        if status == "cancelled":
            missing, hue = "Cancelado", "atrasado"
        elif status == "diverted":
            missing, hue = "Desviado", "atrasado"
        elif status == "active":
            hue = "hoje"
            missing = f"Pouso {_minutes_left((arr_dt - now).total_seconds() / 60).lower()}" if arr_dt and arr_dt > now else "Em voo"
        elif status == "landed":
            missing, hue = "Pousou", "hoje"
        elif part_dt is not None:
            mins = (part_dt - now).total_seconds() / 60
            if delay >= 10:
                hue = "atrasado"
            elif mins <= 24 * 60:
                hue = "hoje"
            if mins < 0:
                missing = f"Atrasado {delay} min" if delay >= 10 else "Embarcando"
            elif mins < 24 * 60:
                missing = _minutes_left(mins)
            else:
                days = (part_dt.date() - today).days
                missing = f"Amanhã · {time}" if days == 1 else f"Faltam {days} dias"
        elif len(data) == 10 and data[4] == "-":
            try:
                days = (datetime.date.fromisoformat(data) - today).days
            except ValueError:
                days = 0
            if days < 0:
                missing = "Passou"
            elif days == 0:
                missing, hue = "É hoje", "hoje"
            elif days == 1:
                missing, hue = "Amanhã", "hoje"
            else:
                missing = f"Faltam {days} dias"
        else:
            missing = status_txt or "Acompanhado"
        if delay >= 10 and status not in ("cancelled", "diverted", "landed"):
            status_txt = f"Atrasado {delay} min"
            hue = "atrasado"
        route = f"{orig} → {dest}" if orig and dest else dest or orig
        destination_txt = f"{route} ({dest_name})" if route and dest_name else route
        det = [missing, destination_txt, time, f"Portão {gate}" if gate else "", br_date if not time and br_date else ""]
        out.append({
            "nome": f"{code_id} · {note}" if note else code_id,
            "valor": " · ".join(x for x in det if x),
            **({"tom": hue} if hue else {}),
            "cartao": {"ic": "voo", "grande": missing, "titulo": route or code_id, "pequeno": " · ".join(x for x in (dest_name or br_date, time, f"Portão {gate}" if gate else "") if x)},
            "voo": {
                "codigo": code_id, "nota": note, "origem": orig, "origem_nome": orig_name,
                "destino": dest, "destino_nome": dest_name, "falta": missing, "data": br_date,
                "hora": time, "chegada": arrival, "terminal": term, "portao": gate,
                "situacao": status_txt or ("Em voo" if status == "active" else "Programado"), "atraso": delay,
            },
        })
    return out
