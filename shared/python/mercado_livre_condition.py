"""Novo ou usado no Mercado Livre, pelo SerpApi. O anúncio não diz a condição, e cada uma é um filtro da busca com um código do próprio site. O código vem da lista de filtros da
resposta, pelo nome da opção («Novo», «Usado»), nunca do código daqui: uma vez por mês, uma busca sem filtro pergunta quais são. Sem eles, NotSeparated: quem chama fica sem o
Mercado Livre, em vez de misturar o preço de um usado com o de um novo. https://serpapi.com/mercado-libre-search-api"""
import json
import re
import time

from shared import safe_files

NEW, USED = "novo", "usado"
CODE = re.compile(r"[A-Z_]{3,40}:\d{1,15}")
PROBE = "celular"  # uma busca que sempre tem os dois
EVERY, RETRY = 30 * 86400, 86400


class NotSeparated(Exception):
    """O Mercado Livre não disse como separar os novos dos usados."""


def read_codes(answer):
    """{novo, usado: o código de cada um}, da lista de filtros da resposta; {} se ela não traz os dois."""
    for group in (answer.get("filters") if isinstance(answer, dict) else None) or []:
        options = group.get("options") if isinstance(group, dict) else None
        codes = {str(o.get("name") or "").strip().lower(): str(o.get("value") or "") for o in options if isinstance(o, dict)} if isinstance(options, list) else {}
        found = {name: codes[name] for name in (NEW, USED) if CODE.fullmatch(codes.get(name, ""))}
        if len(set(found.values())) == 2:
            return found
    return {}


class Conditions:
    """path: onde ficam os últimos códigos; search(params): a busca no Mercado Livre pelo SerpApi, com o q e, às vezes, o filters."""

    def __init__(self, path, search, clock=time.time):
        self.path, self.search, self.clock = path, search, clock

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                saved = json.load(f)
        except (OSError, ValueError):
            return {}
        return saved if isinstance(saved, dict) else {}

    def _save(self, codes):
        safe_files.gravar(self.path, json.dumps({**codes, "em": self.clock()}))

    def codes(self):
        saved = self._load()
        known = {name: saved[name] for name in (NEW, USED) if CODE.fullmatch(str(saved.get(name) or ""))}
        when = saved.get("em")
        age = self.clock() - when if isinstance(when, (int, float)) else EVERY
        if not 0 <= age < (EVERY if known else RETRY):
            try:
                known = read_codes(self.search({"q": PROBE}))
            except Exception:  # noqa: BLE001 (cada módulo tem o erro dele): sem resposta, valem os do mês passado
                if not known:
                    raise
                return known
            self._save(known)
        return known

    def ask(self, condition, term):
        """A resposta só com os anúncios desta condição."""
        code = self.codes().get(condition)
        if not code:
            raise NotSeparated()
        answer = self.search({"q": term, "filters": code})
        said = read_codes(answer)
        if said and said[condition] != code:  # o site trocou os códigos: o filtro de antes não separou nada
            self._save(said)
            answer = self.search({"q": term, "filters": said[condition]})
        return answer
