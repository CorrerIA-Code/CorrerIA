"""Na véspera, o aviso no celular de quem vai acordar tarde para o primeiro compromisso de amanhã, ou sem despertador nenhum.

- O compromisso é o primeiro da manhã (antes do meio-dia, com hora) da pessoa ou da casa, pela agenda do CronologIA. Remédio, rotina,
conta e manutenção não contam.
- O despertador é o sensor «Próximo alarme» do app do Home Assistant no Android, que só diz o seguinte. Um que toca hoje, antes da
meia-noite, esconde o de amanhã, e um que já passou é notícia velha: na dúvida, nada se diz dele. O iPhone não tem o sensor: para ele, só
a bateria."""
from datetime import datetime, time, timedelta

from integrations import house_assist
from services import number_options
from board import settings
from shared.text import fold_keep_spaces

TITLE, TAG, CHANNEL = "⏰ Amanhã de manhã", "correria-despertador", "Despertador de amanhã"
NOON = "12:00"
SLACK, SLACK_MAX = 30, 240  # minutos entre o despertador e o compromisso
DIALOG = 2 * 60  # minutos depois do Horário em que o aviso ainda sai


def phones(states, now):
    """{person.x: {nome, sabe, certo, alarme, bateria}}: sabe (o celular conta o despertador), certo (e a notícia vale), o próximo alarme na
    hora da casa e a bateria fraca."""
    by_id = {s.get("entity_id"): s for s in states}
    out = {}
    for p in states:
        pid = str(p.get("entity_id") or "")
        if not pid.startswith("person."):
            continue
        x = {"nome": settings._name_of(p), "sabe": False, "certo": True, "alarme": None, "bateria": None}
        for t in (p.get("attributes") or {}).get("device_trackers") or []:
            slug = str(t).split(".", 1)[-1]
            s = by_id.get(f"sensor.{slug}_next_alarm")
            if s:
                x["sabe"], says = True, str(s.get("state") or "")
                try:
                    a = datetime.fromisoformat(says.replace("Z", "+00:00")).astimezone(now.tzinfo)
                    if a < now:
                        x["certo"] = False
                    elif not x["alarme"] or a < x["alarme"]:
                        x["alarme"] = a
                except ValueError:  # «unavailable» é como o app diz que não há despertador
                    x["certo"] = x["certo"] and says == "unavailable"
            b = house_assist._num((by_id.get(f"sensor.{slug}_battery_level") or {}).get("state"))
            workload = str((by_id.get(f"sensor.{slug}_battery_state") or {}).get("state") or "").lower() in ("charging", "full")
            if b is not None and b <= number_options.chosen("bateria_fraca") and not workload:
                x["bateria"] = int(b)
        out[pid] = x
    return out


def first(events, name, day):
    """O primeiro compromisso da manhã desse dia, da pessoa ou da casa: {titulo, inicio}, ou None."""
    mine_list = [e for e in events if isinstance(e, dict) and e.get("titulo") and str(e.get("data") or "") == day and not e.get("dia_todo") and not e.get("modelo")
            and "" < str(e.get("inicio") or "") < NOON and fold_keep_spaces(e.get("de") or "casa") in ("casa", fold_keep_spaces(name))]
    return min(mine_list, key=lambda e: str(e["inicio"]), default=None)


def duration(n):
    h, m = divmod(n, 60)
    return " e ".join(x for x in (h and f"{h} hora{'s' if h > 1 else ''}", m and f"{m} minuto{'s' if m > 1 else ''}") if x)


def sentence(cel, ev, leeway, now):
    """O que dizer a essa pessoa, ou "" se está tudo certo."""
    if not ev:
        return ""
    tomorrow = datetime.combine(now.date() + timedelta(days=1), time.fromisoformat(ev["inicio"]), now.tzinfo)
    a, parts = cel["alarme"], []
    if cel["sabe"] and cel["certo"] and not (a and a.date() == now.date()):
        if not a or a.date() > tomorrow.date():
            parts.append("não há despertador")
        elif a >= tomorrow:
            parts.append(f"o despertador está para as {a:%H:%M}")
        elif tomorrow - a < timedelta(minutes=leeway):
            parts.append(f"o despertador toca só {duration(int((tomorrow - a).total_seconds() // 60))} antes")
    if cel["bateria"] is not None:
        parts.append(f"o celular está com {cel['bateria']}% de bateria")
    return f"{ev['titulo']} às {ev['inicio']}, e {'. '.join(p if not i else p[0].upper() + p[1:] for i, p in enumerate(parts))}." if parts else ""


def teste(cel, ev, leeway, now):
    """O Testar no meu celular: o aviso de verdade ou, sem nada a avisar, o que o app viu."""
    if f := sentence(cel, ev, leeway, now):
        return f
    if not ev:
        return "Nenhum compromisso seu amanhã de manhã."
    if not cel["sabe"]:
        return f"{ev['titulo']} às {ev['inicio']}. Este celular não conta o despertador."
    return f"{ev['titulo']} às {ev['inicio']}. " + (f"O próximo despertador toca às {cel['alarme']:%H:%M}." if cel["alarme"] else "O celular não mandou o próximo despertador.")
