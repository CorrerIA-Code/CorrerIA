"""Os voos e as cotas no quadro."""

import datetime
import re
from integrations.house_assist import dobrar
from board import house
from board import lines


# Cidades dos códigos IATA mais comuns, para o quadro Próximo voo mostrar «GRU · São Paulo»
AEROPORTOS = {
    "JOI": "Joinville", "FLN": "Florianópolis", "NVT": "Navegantes", "CWB": "Curitiba", "POA": "Porto Alegre",
    "GRU": "São Paulo", "CGH": "São Paulo", "VCP": "Campinas", "GIG": "Rio de Janeiro", "SDU": "Rio de Janeiro",
    "BSB": "Brasília", "CNF": "Belo Horizonte", "SSA": "Salvador", "REC": "Recife", "FOR": "Fortaleza",
    "MCZ": "Maceió", "NAT": "Natal", "BPS": "Porto Seguro", "IGU": "Foz do Iguaçu", "BEL": "Belém",
    "MAO": "Manaus", "GYN": "Goiânia", "VIX": "Vitória", "CGB": "Cuiabá", "CGR": "Campo Grande",
    "JPA": "João Pessoa", "AJU": "Aracaju", "SLZ": "São Luís", "THE": "Teresina", "XAP": "Chapecó",
    "MCO": "Orlando", "MIA": "Miami", "FLL": "Fort Lauderdale", "JFK": "Nova York", "EWR": "Nova York",
    "LAX": "Los Angeles", "ORD": "Chicago", "ATL": "Atlanta", "IAH": "Houston", "DFW": "Dallas",
    "LIS": "Lisboa", "OPO": "Porto", "MAD": "Madri", "BCN": "Barcelona", "CDG": "Paris",
    "ORY": "Paris", "LHR": "Londres", "FCO": "Roma", "MXP": "Milão", "AMS": "Amsterdã", "FRA": "Frankfurt",
    "ZRH": "Zurique", "EZE": "Buenos Aires", "AEP": "Buenos Aires", "SCL": "Santiago", "MVD": "Montevidéu",
    "BOG": "Bogotá", "LIM": "Lima", "CUN": "Cancún", "MEX": "Cidade do México", "PTY": "Panamá",
    "DXB": "Dubai", "DOH": "Doha", "HND": "Tóquio", "NRT": "Tóquio",
}


def _cotas(itens):
    """Cotas das integrações: junta a ferramenta `cotas` de todos os apps ({app, apis: [{nome, periodo, usadas,
    limite, restam, real}]}), ordenadas por maior uso (% primeiro) com barra e alerta a partir de 80%. Em frase
    («restam 202 neste mês», «acabou hoje») e o resumo sem repetir o título."""
    if not isinstance(itens, list):
        return []
    linhas, apps_com, perto = [], set(), 0
    for bloco in itens:
        if not isinstance(bloco, dict):
            continue
        app_nome = str(bloco.get("app") or "").strip()
        for a in bloco.get("apis") if isinstance(bloco.get("apis"), list) else []:
            if not isinstance(a, dict) or not a.get("nome"):
                continue
            nome = str(a["nome"]).strip()
            rotulo = f"{nome} · {app_nome}" if app_nome else nome
            total = a.get("periodo") == "total"  # o que não volta com o tempo: as fontes de um notebook
            quando = "" if total else " hoje" if a.get("periodo") == "dia" else " neste mês"
            us, lim, rest = a.get("usadas"), a.get("limite"), a.get("restam")
            if app_nome:
                apps_com.add(app_nome)
            if isinstance(lim, (int, float)) and lim > 0 and isinstance(us, (int, float)):
                u, l_ = max(0, int(round(us))), int(round(lim))
                r = max(0, int(round(rest))) if isinstance(rest, (int, float)) else max(0, l_ - u)
                pct = u / l_
                alerta = pct >= 0.8 or r == 0
                if alerta:
                    perto += 1
                resta = f"{'resta' if r == 1 else 'restam'} {lines._num_int(r)}{quando}" if r else "cheio" if total else f"acabou{quando}"
                linhas.append((pct, {
                    "nome": rotulo,
                    "valor": f"{lines._num_int(u)} de {lines._num_int(l_)}{' fontes' if total else ''} · {resta}",
                    "n": u, "de": l_,
                    **({"tom": "atrasado"} if alerta else {}),
                    "cartao": {"ic": "sensor", "grande": f"{min(100, round(pct * 100))}%", "pequeno": resta[0].upper() + resta[1:]},
                }))
            elif isinstance(us, (int, float)):
                u = max(0, int(round(us)))
                usos = f"{'consulta' if u == 1 else 'consultas'}{quando}"
                linhas.append((-1.0, {
                    "nome": rotulo,
                    "valor": f"{lines._num_int(u)} {usos}",
                    "cartao": {"ic": "sensor", "grande": lines._num_int(u), "pequeno": usos},
                }))
            else:
                linhas.append((-2.0, {
                    "nome": rotulo,
                    "valor": "Sem consulta ainda",
                    "cartao": {"ic": "sensor", "grande": "—", "pequeno": "sem consulta"},
                }))
    if not linhas:
        return [lines._nada("Nenhuma integração com chave configurada")]
    linhas.sort(key=lambda x: (-x[0], dobrar(x[1]["nome"])))
    n_apis, n_apps = len(linhas), len(apps_com)
    n = perto or n_apis
    resumo = f"{n} {'integração' if n == 1 else 'integrações'}" + (" perto do limite" if perto else f" em {n_apps} {'módulo' if n_apps == 1 else 'módulos'}" if n_apps else "")
    hero = {"nome": resumo, "valor": "", "destaque": True, **({"tom": "atrasado"} if perto else {})}
    return [hero] + [x[1] for x in linhas[:14]]


def _dt_voo(s):
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})", str(s or "").strip())
    if not m:
        return None
    try:
        return datetime.datetime(*(int(x) for x in m.groups()))
    except ValueError:
        return None


def _falta_min(mins):
    mins = max(0, int(round(mins)))
    if mins < 60:
        return f"Em {mins} min" if mins > 0 else "Agora"
    h, m = divmod(mins, 60)
    if h < 24:
        return f"Em {h}h {m:02d}min" if m else f"Em {h}h"
    d = h // 24
    return "Amanhã" if d == 1 else f"Faltam {d} dias"


def _voo(texto, agora=None):
    """Próximo voo (AirLabs, da ferramenta `voos` da CronologIA): quanto tempo falta, origem → destino, horário,
    terminal, portão e situação, com payload `voo` para o cartão de embarque."""
    d = house._json_de(texto)
    if d is None or not isinstance(d.get("voos"), list):
        return []
    agora = agora or datetime.datetime.now().replace(tzinfo=None)
    hoje = agora.date()
    ontem = (hoje - datetime.timedelta(days=1)).isoformat()
    ativos = []
    for v in d["voos"]:
        if not isinstance(v, dict) or not v.get("codigo"):
            continue
        data = str(v.get("data") or "")[:10]
        st = v.get("status") if isinstance(v.get("status"), dict) else {}
        sit = str(st.get("situacao") or "")
        if data and data < ontem and sit != "active":
            continue
        if data and data < hoje.isoformat() and sit == "landed":
            continue
        ativos.append(v)
    if not ativos:
        return [lines._nada("Nenhum voo acompanhado" if d.get("tem_chave") else "Configure a AirLabs no CronologIA")]
    ativos.sort(key=lambda v: (
        0 if (v.get("status") or {}).get("situacao") == "active" else 1,
        str(v.get("data") or ""),
        str((v.get("status") or {}).get("partida_prev") or "9999"),
        str(v.get("codigo") or ""),
    ))
    out = []
    for v in ativos[:4]:
        cod = str(v.get("codigo") or "").strip().upper()
        nota = str(v.get("nota") or "").strip()
        data = str(v.get("data") or "")[:10]
        data_br = f"{data[8:10]}/{data[5:7]}" if len(data) == 10 and data[4] == "-" else ""
        st = v.get("status") if isinstance(v.get("status"), dict) else {}
        sit = str(st.get("situacao") or "")
        sit_txt = str(st.get("situacao_txt") or "")
        orig = str(st.get("origem") or "").upper()
        dest = str(st.get("destino") or "").upper()
        orig_nome = AEROPORTOS.get(orig, "")
        dest_nome = AEROPORTOS.get(dest, "")
        atraso = int(st.get("atraso_min") or 0)
        part_s = st.get("partida_est") or st.get("partida_prev") or ""
        cheg_s = st.get("chegada_est") or st.get("chegada_prev") or ""
        part_dt, cheg_dt = _dt_voo(part_s), _dt_voo(cheg_s)
        hora = part_dt.strftime("%H:%M") if part_dt else ""
        chegada = cheg_dt.strftime("%H:%M") if cheg_dt else ""
        term = str(st.get("terminal_partida") or "").strip()
        portao = str(st.get("portao_partida") or "").strip()
        tom = ""
        if sit == "cancelled":
            falta, tom = "Cancelado", "atrasado"
        elif sit == "diverted":
            falta, tom = "Desviado", "atrasado"
        elif sit == "active":
            tom = "hoje"
            falta = f"Pouso {_falta_min((cheg_dt - agora).total_seconds() / 60).lower()}" if cheg_dt and cheg_dt > agora else "Em voo"
        elif sit == "landed":
            falta, tom = "Pousou", "hoje"
        elif part_dt is not None:
            mins = (part_dt - agora).total_seconds() / 60
            if atraso >= 10:
                tom = "atrasado"
            elif mins <= 24 * 60:
                tom = "hoje"
            if mins < 0:
                falta = f"Atrasado {atraso} min" if atraso >= 10 else "Embarcando"
            elif mins < 24 * 60:
                falta = _falta_min(mins)
            else:
                dias = (part_dt.date() - hoje).days
                falta = f"Amanhã · {hora}" if dias == 1 else f"Faltam {dias} dias"
        elif len(data) == 10 and data[4] == "-":
            try:
                dias = (datetime.date.fromisoformat(data) - hoje).days
            except ValueError:
                dias = 0
            if dias < 0:
                falta = "Passou"
            elif dias == 0:
                falta, tom = "É hoje", "hoje"
            elif dias == 1:
                falta, tom = "Amanhã", "hoje"
            else:
                falta = f"Faltam {dias} dias"
        else:
            falta = sit_txt or "Acompanhado"
        if atraso >= 10 and sit not in ("cancelled", "diverted", "landed"):
            sit_txt = f"Atrasado {atraso} min"
            tom = "atrasado"
        rota = f"{orig} → {dest}" if orig and dest else dest or orig
        destino_txt = f"{rota} ({dest_nome})" if rota and dest_nome else rota
        det = [falta, destino_txt, hora, f"Portão {portao}" if portao else "", data_br if not hora and data_br else ""]
        out.append({
            "nome": f"{cod} · {nota}" if nota else cod,
            "valor": " · ".join(x for x in det if x),
            **({"tom": tom} if tom else {}),
            "cartao": {"ic": "voo", "grande": falta, "titulo": rota or cod, "pequeno": " · ".join(x for x in (dest_nome or data_br, hora, f"Portão {portao}" if portao else "") if x)},
            "voo": {
                "codigo": cod, "nota": nota, "origem": orig, "origem_nome": orig_nome,
                "destino": dest, "destino_nome": dest_nome, "falta": falta, "data": data_br,
                "hora": hora, "chegada": chegada, "terminal": term, "portao": portao,
                "situacao": sit_txt or ("Em voo" if sit == "active" else "Programado"), "atraso": atraso,
            },
        })
    return out
