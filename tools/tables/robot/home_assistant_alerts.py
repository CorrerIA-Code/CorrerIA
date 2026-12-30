"""As duas listas de onde sai o aviso «Correção urgente» do CorrerIA: os alertas do Home Assistant e as falhas corrigidas no Core. Toda semana, o robô confere que elas têm os
campos que o módulo lê, e abre uma issue quando aparece um nome que ele não conhece ou uma correção escrita de um jeito que ele não entende. Quem baixa as listas é o módulo."""
import json
import re

import fetch

ALERTS, ADVISORIES = "ha_alerts", "ha_advisories"  # na service-addresses.json
QUERY = "?state=published&per_page=100"
ALERT_FIELDS, ADVISORY_FIELDS = {"title", "integrations", "homeassistant"}, {"severity", "state", "withdrawn_at", "vulnerabilities"}
# o que também aparece na lista e não é o Core
OTHERS = re.compile(r"(?i)companion|supervisor|operating system|websocket|actions|frontend|android|ios")
VERSION = re.compile(r"20\d\d\.\d{1,2}")
FIX = "**O que fazer:** confira o `apps/correria/app/integrations/ha_alerts.py` do repositório CorrerIA. "


def letters(name):
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def core_names(address):
    """O dono e o repositório do endereço, que é como o módulo reconhece o Core."""
    m = re.fullmatch(r"https://api\.github\.com/repos/([\w.-]+)/([\w.-]+)/security-advisories", address)
    if not m:
        raise fetch.WrongPage(f"o endereço das falhas não é o de um repositório: {address}")
    return {letters(m[1]), letters(m[1] + m[2])}


def read(address, fields, get):
    """A lista, com pelo menos um item que tem todos os campos."""
    try:
        rows = json.loads(get(address))
    except ValueError as e:
        raise fetch.WrongPage(f"não veio uma lista: {address}") from e
    if not isinstance(rows, list) or not any(isinstance(row, dict) and fields <= row.keys() for row in rows):
        raise fetch.WrongPage(f"a lista não tem mais os campos {', '.join(sorted(fields))}: {address}")
    return [row for row in rows if isinstance(row, dict)]


def review(addresses, get=fetch.download):
    """(as issues, o resumo). WrongPage: uma das listas mudou de forma."""
    names = core_names(addresses[ADVISORIES])
    alert_list, advisories = read(addresses[ALERTS], ALERT_FIELDS, get), read(addresses[ADVISORIES] + QUERY, ADVISORY_FIELDS, get)
    issues, of_core = [], 0
    for row in advisories:
        for part in row.get("vulnerabilities") or []:
            package = part.get("package") or {}
            name = str(package.get("name") or package.get("ecosystem") or "").strip()
            where = str(row.get("html_url") or addresses[ADVISORIES])
            if letters(name) in names:
                of_core += 1
                if row.get("severity") in ("high", "critical") and not row.get("withdrawn_at") and not VERSION.search(str(part.get("patched_versions") or "")):
                    issues.append({"mark": f"ha-alerts range {row.get('ghsa_id')}", "title": "Home Assistant: uma falha grave sem a versão que corrige",
                                   "body": f"**Onde:** {where}\n\nA lista diz «{part.get('patched_versions')}», e o módulo não acha a versão ali: esta falha não avisa ninguém.\n\n{FIX}Se a frase é só mal escrita, feche esta issue."})
            elif not OTHERS.search(name):
                issues.append({"mark": f"ha-alerts name {letters(name)}", "title": f"Home Assistant: um nome novo na lista de falhas, «{name[:60]}»",
                               "body": f"**Onde:** {where}\n\nO módulo só avisa das falhas do próprio Home Assistant, e este nome não é nenhum dos que ele conhece.\n\n{FIX}Se for o Core, ele precisa aprender o nome. "
                                       "Se não for, ponha o nome no `OTHERS` do `robot/home_assistant_alerts.py`."})
    if not of_core:
        raise fetch.WrongPage("nenhuma falha da lista é do próprio Home Assistant: o nome dele deve ter mudado")
    first = {}
    for issue in issues:
        first.setdefault(issue["mark"], issue)
    return list(first.values()), f"{len(alert_list)} alertas e {len(advisories)} falhas, {of_core} do Core"
