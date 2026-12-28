"""Na véspera, o aviso no celular de quem
vai acordar tarde para o primeiro compromisso de amanhã, ou sem despertador nenhum.

- O compromisso é o primeiro da manhã (antes do meio-dia, com hora) da pessoa ou da casa, pela agenda do CronologIA. Remédio, rotina, conta
  e manutenção não contam.
- O despertador é o sensor «Próximo alarme» do app do Home Assistant no Android, que só diz o seguinte. Um que toca hoje, antes da
  meia-noite, esconde o de amanhã, e um que já passou é notícia velha: na dúvida, nada se diz dele. O iPhone não tem o sensor: para
  ele, só a bateria.
Só biblioteca padrão; quem lê, manda e grava é o server.py."""
from datetime import datetime, time, timedelta

from integrations import casa
from integrations.casa import dobrar
from board import catalog
from board import settings

TITULO, TAG, CANAL = "⏰ Amanhã de manhã", "correria-despertador", "Despertador de amanhã"
MEIO_DIA = "12:00"
FOLGA, FOLGA_MAX = 30, 240  # minutos entre o despertador e o compromisso
JANELA = 2 * 60  # minutos depois do Horário em que o aviso ainda sai


def celulares(estados, agora):
    """{person.x: {nome, sabe, certo, alarme, bateria}}: sabe (o celular conta o despertador), certo (e a notícia vale), o próximo alarme na
    hora da casa e a bateria fraca."""
    por_id = {s.get("entity_id"): s for s in estados}
    out = {}
    for p in estados:
        pid = str(p.get("entity_id") or "")
        if not pid.startswith("person."):
            continue
        x = {"nome": settings._nome_de(p), "sabe": False, "certo": True, "alarme": None, "bateria": None}
        for t in (p.get("attributes") or {}).get("device_trackers") or []:
            slug = str(t).split(".", 1)[-1]
            s = por_id.get(f"sensor.{slug}_next_alarm")
            if s:
                x["sabe"], diz = True, str(s.get("state") or "")
                try:
                    a = datetime.fromisoformat(diz.replace("Z", "+00:00")).astimezone(agora.tzinfo)
                    if a < agora:
                        x["certo"] = False
                    elif not x["alarme"] or a < x["alarme"]:
                        x["alarme"] = a
                except ValueError:  # «unavailable» é como o app diz que não há despertador
                    x["certo"] = x["certo"] and diz == "unavailable"
            b = casa._num((por_id.get(f"sensor.{slug}_battery_level") or {}).get("state"))
            carga = str((por_id.get(f"sensor.{slug}_battery_state") or {}).get("state") or "").lower() in ("charging", "full")
            if b is not None and b <= catalog.BATERIA_FRACA and not carga:
                x["bateria"] = int(b)
        out[pid] = x
    return out


def primeiro(eventos, nome, dia):
    """O primeiro compromisso da manhã desse dia, da pessoa ou da casa: {titulo, inicio}, ou None."""
    meus = [e for e in eventos if isinstance(e, dict) and e.get("titulo") and str(e.get("data") or "") == dia and not e.get("dia_todo") and not e.get("modelo")
            and "" < str(e.get("inicio") or "") < MEIO_DIA and dobrar(e.get("de") or "casa") in ("casa", dobrar(nome))]
    return min(meus, key=lambda e: str(e["inicio"]), default=None)


def tempo(n):
    h, m = divmod(n, 60)
    return " e ".join(x for x in (h and f"{h} hora{'s' if h > 1 else ''}", m and f"{m} minuto{'s' if m > 1 else ''}") if x)


def frase(cel, ev, folga, agora):
    """O que dizer a essa pessoa, ou "" se está tudo certo."""
    if not ev:
        return ""
    amanha = datetime.combine(agora.date() + timedelta(days=1), time.fromisoformat(ev["inicio"]), agora.tzinfo)
    a, partes = cel["alarme"], []
    if cel["sabe"] and cel["certo"] and not (a and a.date() == agora.date()):
        if not a or a.date() > amanha.date():
            partes.append("não há despertador")
        elif a >= amanha:
            partes.append(f"o despertador está para as {a:%H:%M}")
        elif amanha - a < timedelta(minutes=folga):
            partes.append(f"o despertador toca só {tempo(int((amanha - a).total_seconds() // 60))} antes")
    if cel["bateria"] is not None:
        partes.append(f"o celular está com {cel['bateria']}% de bateria")
    return f"{ev['titulo']} às {ev['inicio']}, e {'. '.join(p if not i else p[0].upper() + p[1:] for i, p in enumerate(partes))}." if partes else ""


def teste(cel, ev, folga, agora):
    """O Testar no meu celular: o aviso de verdade ou, sem nada a avisar, o que o app viu."""
    if f := frase(cel, ev, folga, agora):
        return f
    if not ev:
        return "Nenhum compromisso seu amanhã de manhã."
    if not cel["sabe"]:
        return f"{ev['titulo']} às {ev['inicio']}. Este celular não conta o despertador."
    return f"{ev['titulo']} às {ev['inicio']}. " + (f"O próximo despertador toca às {cel['alarme']:%H:%M}." if cel["alarme"] else "O celular não mandou o próximo despertador.")
