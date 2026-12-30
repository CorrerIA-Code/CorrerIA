"""Os bens da casa, do InventarIA: o valor de cada item, depreciado por categoria desde a data do valor. O InventarIA grava
share/inventario/integracao.json com o endereço dele na rede interna e uma chave. Daqui só se lê /api/integracao/itens e
/api/integracao/comodos; nada muda lá."""
import json
import os
import threading
import time
import urllib.request
from datetime import date
import contextlib

from shared import safe_files
from shared.app_link import read_link

FILE_PATH = os.environ.get("GERENCIA_INVENTARIO", "/share/inventario/integracao.json")
CACHE_S = 10 * 60

# perda de valor por ano, em %, por categoria do InventarIA (dá para mudar em Configurações › Opções)
DEFAULT_RATES = {
    "imoveis": 0, "veiculos": 15, "eletronicos": 20, "moveis": 10, "decoracao": 5, "colecao": 0, "cozinha": 10, "texteis": 15, "plantas": 0,
    "livros": 5, "pets": 15, "saude": 10, "vestuario": 25, "utilidades": 10, "outros": 10,
}
DEFAULT_NAMES = {
    "imoveis": "Imóveis", "veiculos": "Veículos", "eletronicos": "Eletrônicos", "moveis": "Móveis", "decoracao": "Decoração e arte", "colecao": "Colecionáveis",
    "cozinha": "Cozinha e bar", "texteis": "Tapetes e têxteis", "plantas": "Plantas", "livros": "Livros e jogos",
    "pets": "Pets", "saude": "Saúde", "vestuario": "Roupas e calçados", "utilidades": "Utilidades", "outros": "Outros",
}


class AssetsError(Exception):
    pass


class Assets:
    def __init__(self, log, kept="", write=None):
        self.log = log
        self.kept, self.write = kept, write  # A última leitura boa, para o InventarIA fechado
        self.no_disco = None
        self.cache = None  # (quando, dados)
        self.lock = threading.Lock()

    def connection(self):
        return read_link(FILE_PATH)

    def _get(self, c, full_path):
        error = None
        for base in [x for x in (c.get("url"), c.get("ip_url")) if x]:
            req = urllib.request.Request(base.rstrip("/") + full_path, headers={"Authorization": f"Bearer {c['chave']}", "X-App": "GerencIA"})
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    return json.loads(r.read() or b"{}")
            except Exception as e:  # noqa: BLE001  (tenta o outro endereço)
                error = e
        self.log(f"Bens: {error}")
        raise AssetsError("O InventarIA não respondeu.")

    def read(self, force=False, stash=True):
        """{"itens": [...], "comodos": {id: nome}, "categorias": {id: nome}, "versao", "lido_em"}; erro vira AssetsError. guardar=False (os
        aparelhos das promoções): lê sem trocar o que os Bens da casa guardaram. Sem resposta, valem os da última leitura, com o "aviso":
        senão, os bens sairiam do patrimônio sem ninguém saber."""
        with self.lock:
            if not force and self.cache and time.time() - self.cache[0] < CACHE_S:
                return self.cache[1]
            c = self.connection()
            if not c:
                raise AssetsError("O InventarIA não foi encontrado. Ele precisa estar instalado e aberto uma vez (versão 1.16.0 ou mais nova).")
            try:
                items = self._get(c, "/api/integracao/itens")
                while (part := items.get("itens")) and len(part) < (items.get("total") or 0):  # a casa grande vem em partes
                    more = self._get(c, f"/api/integracao/itens?de={len(part)}").get("itens")
                    if not more:
                        break
                    part += more
            except AssetsError as e:
                before = self.cache[1] if self.cache else self._do_disco()
                if not before:
                    raise
                before = dict(before, aviso=str(e))
                if stash:
                    self.cache = (time.time() - CACHE_S + 60, before)  # pergunta de novo em 1 minuto
                return before
            item_list = items.get("itens") or []
            if item_list and "valor" not in item_list[0]:
                raise AssetsError("Atualize o InventarIA para a versão 1.16.0 ou mais nova: a versão instalada não envia os valores.")
            try:
                rooms = {x.get("id"): x.get("nome") or "" for x in (self._get(c, "/api/integracao/comodos").get("comodos") or [])}
            except AssetsError:
                rooms = {}
            # as categorias da casa vêm do InventarIA (lá dá para renomear, criar e excluir); sem elas, as de costume
            data = {"itens": item_list, "comodos": rooms, "categorias": dict(items.get("categorias") or DEFAULT_NAMES),
                     "versao": items.get("versao") or c.get("versao") or "", "lido_em": time.strftime("%Y-%m-%dT%H:%M:%S")}
            if stash:
                self.cache = (time.time(), data)
                self._to_disk(data)
            return data

    def _do_disco(self):
        d = safe_files.read_dict(self.kept)
        correct = isinstance(d.get("itens"), list) and all(isinstance(d.get(k), dict) for k in ("comodos", "categorias"))
        return d if correct else None

    def _to_disk(self, data):
        """Só quando algo mudou, ou uma vez por dia (o dia da leitura vai no aviso): a tela pergunta de 10 em 10 minutos."""
        no_time = dict(data, lido_em=data["lido_em"][:10])
        if not self.write or no_time == self.no_disco:
            return
        try:
            self.write(self.kept, json.dumps(data, ensure_ascii=False))
            self.no_disco = no_time
        except OSError as e:
            self.log(f"Bens: {e}")

    def forget(self):
        """O Começar do zero."""
        with self.lock:
            self.cache = self.no_disco = None
            with contextlib.suppress(OSError):
                os.remove(self.kept)


def notice_sentence(b):
    """O que dizer dos bens da casa quando o InventarIA não respondeu: de que dia são os que estão na conta, ou que ficaram de
    fora. b: o resumo daqui (o assets_state do apps.py)."""
    if isinstance(b, dict) and b.get("aviso"):
        return f"O InventarIA não respondeu: os bens da casa são os de {'/'.join(reversed(str(b.get('lido_em') or '')[:10].split('-')))}."
    return "Sem os bens da casa: o InventarIA não respondeu." if isinstance(b, dict) and b.get("fora") else ""


def rates(settings):
    t = dict(DEFAULT_RATES)
    for k, v in ((settings or {}).get("bens_taxas") or {}).items():
        with contextlib.suppress(TypeError, ValueError):
            t[k] = max(-50.0, min(100.0, float(v)))  # negativa: valoriza (um imóvel, por exemplo)
    return t


def today_value(value, value_at, rate, today=None):
    """Perde a taxa por ano, composta, desde a data do valor."""
    try:
        d0 = date.fromisoformat(str(value_at)[:10])
    except ValueError:
        return value
    years = max(0, ((today or date.today()) - d0).days) / 365.25
    return value * (1 - rate / 100) ** years


def items_today(data, settings, today=None):
    """Todos os itens com valor, já com o valor de hoje, a taxa da categoria (negativa: valoriza) e os nomes da
    categoria e do cômodo, do maior para o menor (para o Relatório de patrimônio)."""
    tx = rates(settings)
    item_list = []
    for it in data.get("itens") or []:
        try:
            v = float(it.get("valor") or 0)
        except (TypeError, ValueError):
            continue
        if v <= 0:
            continue
        cat = it.get("categoria") or "outros"
        cm = it.get("comodo") or ""
        item_list.append({"nome": it.get("nome") or "", "categoria": cat, "categoria_nome": (data.get("categorias") or {}).get(cat, cat),
                      "comodo": cm, "comodo_nome": (data.get("comodos") or {}).get(cm) or "", "valor": v,
                      "valor_em": it.get("valor_em") or "", "taxa": tx.get(cat, 10), "hoje": today_value(v, it.get("valor_em"), tx.get(cat, 10), today)})
    return sorted(item_list, key=lambda x: -x["hoje"])


def summary(data, settings, today=None):
    """Totais para a tela e os sensores: hoje (depreciado), registrado, perde por ano, por categoria e por cômodo."""
    tx = rates(settings)
    cats, coms, items = {}, {}, []
    tot_today = tot_reg = loses = 0.0
    for it in data.get("itens") or []:
        v = float(it.get("valor") or 0)
        if v <= 0:
            continue
        cat = it.get("categoria") or "outros"
        h = today_value(v, it.get("valor_em"), tx.get(cat, 10), today)
        tot_today += h
        tot_reg += v
        loses += h * tx.get(cat, 10) / 100
        c = cats.setdefault(cat, {"id": cat, "nome": data["categorias"].get(cat, cat), "taxa": tx.get(cat, 10), "hoje": 0.0, "registrado": 0.0, "n": 0})
        c["hoje"] += h
        c["registrado"] += v
        c["n"] += 1
        cm = it.get("comodo") or ""
        k = coms.setdefault(cm, {"id": cm, "nome": data["comodos"].get(cm) or "Sem cômodo", "hoje": 0.0, "n": 0})
        k["hoje"] += h
        k["n"] += 1
        items.append({"nome": it.get("nome") or "", "categoria": cat, "comodo": cm, "valor": round(v, 2), "valor_em": it.get("valor_em") or "", "hoje": round(h, 2)})
    rounded = lambda xs: sorted(({**x, "hoje": round(x["hoje"], 2), **({"registrado": round(x["registrado"], 2)} if "registrado" in x else {})} for x in xs), key=lambda x: -x["hoje"])
    return {"ok": True, "hoje": round(tot_today, 2), "registrado": round(tot_reg, 2), "perde_ano": round(loses, 2), "n": len(items),
            "categorias": rounded(cats.values()), "comodos": rounded(coms.values()),
            # todas as categorias do InventarIA, na ordem de lá, para o tipo Bens do GerencIA usar as mesmas
            "todas": [{"id": k, "nome": n, "taxa": tx.get(k, 10)} for k, n in (data.get("categorias") or {}).items()],
            "maiores": sorted(items, key=lambda x: -x["hoje"])[:10], "versao": data.get("versao"), "lido_em": data.get("lido_em"),
            **({"aviso": data["aviso"]} if data.get("aviso") else {})}
