"""Os tipos de popularidade do IGDB («Visits», «Playing»…). O número de cada um quem diz é o próprio IGDB (o popularity_types), uma vez por dia, com a conta da casa. A última
resposta fica guardada, para o dia em que ele não responde. Um tipo que sumiu não vira outro: quem pediu fica sabendo."""
import json
import threading
from datetime import datetime, timedelta

from shared import safe_files

EVERY = timedelta(days=1)
QUERY = "fields name,popularity_source,external_popularity_source; sort id asc; limit 200;"
OWN = 121  # o número do próprio IGDB entre as fontes: um «Visits» de outro site não vale por ele


def _simple(name):
    """«IGDB Visits» e «Visits» são o mesmo: a página da API escreve dos dois jeitos."""
    return " ".join(str(name or "").lower().split()).removeprefix("igdb ")


def read_types(rows):
    """{o nome: o número}. Com o nome repetido, vale o do próprio IGDB; sem ele, o primeiro."""
    types, own = {}, set()
    for row in rows:
        name, number = _simple(row.get("name")), row.get("id")
        if not name or type(number) is not int:
            continue
        is_own = OWN in (row.get("popularity_source"), row.get("external_popularity_source"))
        if name not in types or is_own and name not in own:
            types[name] = number
        if is_own:
            own.add(name)
    return types


class PopularityTypes:
    """path: onde fica a última resposta; sem ele, só na memória."""

    def __init__(self, path="", log=lambda *a: None, now=datetime.now):
        self.path, self.log, self.now = path, log, now
        self._lock, self._read = threading.Lock(), None

    def _saved(self):
        """(quando leu, {nome: número})"""
        if self._read is None:
            try:
                with open(self.path, encoding="utf-8") as f:
                    saved = json.load(f)
                self._read = (datetime.fromisoformat(saved["em"]), {k: v for k, v in saved["tipos"].items() if type(v) is int})
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                self._read = (datetime.min, {})
        return self._read

    def number(self, name, ask, again=False):
        """O número do tipo com este nome, ou None quando o IGDB não tem mais. ask(): as linhas do popularity_types; again: lê de novo antes da hora."""
        with self._lock:
            when, types = self._saved()
            now = self.now()
            if again or not types or not timedelta(0) <= now - when < EVERY:
                try:
                    fresh = read_types(ask())
                except Exception as e:
                    if not types:
                        raise
                    self.log("IGDB: não li os tipos de popularidade, valem os de antes:", e)
                    return types.get(name)
                if fresh != types:
                    self.log(f"IGDB: os tipos de popularidade: {', '.join(f'{k} {v}' for k, v in fresh.items()) or 'nenhum'}")
                types, self._read = fresh, (now, fresh)
                if self.path:
                    try:
                        safe_files.gravar(self.path, json.dumps({"em": now.isoformat(timespec="seconds"), "tipos": fresh}, ensure_ascii=False), 0o600)
                    except OSError as e:
                        self.log("IGDB: não guardei os tipos de popularidade:", e)
            return types.get(name)
