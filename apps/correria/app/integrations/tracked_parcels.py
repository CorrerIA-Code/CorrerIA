"""As encomendas acompanhadas pelo código: o que fica guardado, a conta no PacoteVício e a pergunta na hora certa. As regras são do tracking.py.

As escolhas e a lista vão no backup (o rastreio.json, no banco). A chave, o CPF e o que a conta respondeu por último (a cota, a espera, o
erro) ficam em /data/rastreio_chave.json (600), fora do backup e do Exportar, e nunca vão para a tela, o registro nem a IA."""
import contextlib
import copy
import json
import os
import secrets
import threading
import time
from datetime import datetime

from integrations import notebook
from integrations import pacotevicio
from integrations.pacotevicio import TrackingError
from services import parcel_rules
from services import tracking
from services import tracking_codes

A_ROUND = 4  # por minuto; o limite do plano grátis é 10, e o resto fica para quem toca em Atualizar agora
WAITS = {**dict.fromkeys(tracking.ACCOUNT_ERRORS, 6 * 3600), "quota_exceeded": 86400, "rate_limit_exceeded": 60, "service_unavailable": 900, "internal_error": 900, "offline": 900}
FOR_ALL = ("quota_exceeded", "rate_limit_exceeded")  # esperar vale também para quem toca em Atualizar agora
LATER = 3600  # a transportadora que não respondeu: em uma hora


class TrackedParcels:
    """read e write: o documento com as escolhas e a lista; keep: o mesmo write, para o que muda sozinho, sem uma versão anterior a cada vez."""

    def __init__(self, account_path, read, write, keep, log=print, now=time.time, api=pacotevicio):
        self.account_path, self._read, self._write, self._keep, self.log, self.now, self.api = account_path, read, write, keep, log, now, api
        self.lock, self.asking = threading.RLock(), set()

    # ---- a conta
    def account(self):
        try:
            with self.lock, open(self.account_path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        d = d if isinstance(d, dict) else {}
        quota = d.get("cota") if isinstance(d.get("cota"), dict) and {"limite", "resta", "volta"} <= set(d["cota"]) else None
        return {"chave": str(d.get("chave") or ""), "documento": str(d.get("documento") or ""), "cota": quota, "espera": float(d.get("espera") or 0), "motivo": str(d.get("motivo") or ""), "todos": d.get("todos") is True,
                "erro": str(d.get("erro") or ""), "nomes": d.get("nomes") if isinstance(d.get("nomes"), dict) else {}}

    def quota(self):
        """A cota do mês, com o rastreio ligado e o mês dela não acabado; senão, None."""
        a = self.account()
        return a["cota"] if self.is_ready() and a["cota"] and a["cota"]["limite"] and a["cota"]["volta"] > self.now() else None

    def _dated(self, quota):
        """A cota com o dia em que volta, no lugar de quantos segundos faltam."""
        return quota and {"limite": quota["limite"], "resta": quota["resta"], "volta": int(self.now() + quota["segundos"])}

    def _save_account(self, **changes):
        with self.lock:
            notebook.gravar_so_dono(self.account_path, json.dumps({**self.account(), **changes}, ensure_ascii=False))

    def save_key(self, key):
        """Confere a chave com o PacoteVício e guarda. TrackingError: não valeu, e fica a de antes."""
        names, quota = self.api.couriers(key)
        self._save_account(chave=key, nomes=names, cota=self._dated(quota), espera=0, todos=False, erro="")

    def save_document(self, document):
        """O CPF de quem recebe; as encomendas que esperavam por ele perguntam de novo logo."""
        self._save_account(documento=document)
        with self.lock:
            d = self._data()
            for p in d["encomendas"]:
                if document and p["falta"] in ("document_required", "invalid_document"):
                    p.update(proxima=0, lida=0)
            self._keep(d)

    def forget(self):
        """O Apagar a chave e o Começar do zero: a chave, o CPF e o que a conta disse."""
        with self.lock, contextlib.suppress(FileNotFoundError):
            os.remove(self.account_path)

    # ---- as escolhas e a lista
    def _data(self):
        d = self._read()
        d = d if isinstance(d, dict) else {}
        parcels = [{**tracking.new("", "", "", ""), **p} for p in d.get("encomendas") or [] if isinstance(p, dict) and p.get("id") and p.get("codigo")]
        return {"ligado": d.get("ligado") is True, "avisos": d.get("avisos") is not False, "encomendas": tracking.tidy(parcels, self.today())}

    def _moment(self):
        return datetime.fromtimestamp(self.now())

    def today(self):
        return self._moment().date()

    def choices(self):
        d = self._data()
        return {"ligado": d["ligado"], "avisos": d["avisos"]}

    def change(self, **choices):
        with self.lock:
            self._write({**self._data(), **{k: v is True for k, v in choices.items() if k in ("ligado", "avisos")}})

    def is_on(self):
        return self.choices()["ligado"]

    def is_ready(self):
        return self.is_on() and bool(self.account()["chave"])

    def parcels(self):
        """Todas, também as que saíram da lista (tirada): por elas se sabe que a do e-mail não volta."""
        return self._data()["encomendas"]

    def find(self, parcel_id):
        return next((p for p in self.parcels() if p["id"] == parcel_id), None)

    def change_parcel(self, parcel_id, **fields):
        self._change([parcel_id], self._write, **fields)

    def mark(self, parcel_ids, **fields):
        """O que o próprio CorrerIA anota numa encomenda, como o aviso que já foi."""
        if parcel_ids:
            self._change(parcel_ids, self._keep, **fields)

    def _change(self, parcel_ids, save, **fields):
        with self.lock:
            d = self._data()
            for p in d["encomendas"]:
                if p["id"] in parcel_ids:
                    p.update(fields)
            save(d)

    def add(self, code, name):
        """Acompanha um código, já com a primeira resposta. O que não é um código de rastreio nem entra na lista; sem resposta agora, entra e
        pergunta de novo sozinho."""
        code, name = tracking_codes.clean(code), " ".join(str(name or "").split())[:parcel_rules.NA_TELA]
        self._room_for(code)
        self._may_ask(True)
        parcel = tracking.new("r" + secrets.token_hex(4), code, name, self.today().isoformat())
        try:
            self._ask(parcel)
        except TrackingError as e:
            if e.code in tracking.REFUSED or e.code in tracking.ACCOUNT_ERRORS or e.code in FOR_ALL:
                raise ValueError(tracking.explain(e.code, e.shipments)) from None
        with self.lock:
            d = self._room_for(code)
            d["encomendas"] = [*[p for p in d["encomendas"] if p["codigo"] != code], parcel]
            self._write(d)
        return parcel

    def _room_for(self, code):
        d = self._data()
        opened = [p for p in d["encomendas"] if parcel_rules.aberta(p)]
        if any(p["codigo"] == code for p in opened):
            raise ValueError("Essa encomenda já está na lista.")
        if len(opened) >= tracking.MAX_OPEN:
            raise ValueError(f"São até {tracking.MAX_OPEN} encomendas de cada vez. Tire uma da lista para pôr outra.")
        return d

    def adopt(self, from_emails):
        """O e-mail da loja que traz um código dos Correios: passa a acompanhar sozinho. A que a pessoa já tirou da lista não volta, e a que a
        loja cancelou sai. from_emails: todas, também as que já saíram da lista."""
        codes = {}
        for p in from_emails:
            code = p.get("rastreio") or (p.get("numero") if tracking_codes.is_correios(p.get("numero") or "") else "")
            if code and parcel_rules.aberta(p):
                codes[code] = p
        with self.lock:
            d = self._data()
            room = tracking.MAX_OPEN - sum(parcel_rules.aberta(p) for p in d["encomendas"])
            fresh = [c for c in codes if not any(tracking.same(codes[c], p) for p in d["encomendas"])][:max(0, room)]
            called_off = [p for p in d["encomendas"] if p["do_email"] and not p["tirada"] and any(e.get("tirada") and tracking.same(e, p) for e in from_emails)]
            for p in called_off:
                p["tirada"] = True
            for c in fresh:  # com o nome e a loja: a encomenda do e-mail sai da memória antes desta
                p = tracking.new("r" + secrets.token_hex(4), c, codes[c].get("produto") or "", self.today().isoformat(), from_email=True)
                d["encomendas"].append({**p, "de": codes[c].get("de") or "", "site": codes[c].get("site") or ""})
            if fresh or called_off:
                self._keep(d)

    # ---- a pergunta
    def _may_ask(self, by_hand):
        """ValueError com o porquê de não perguntar agora."""
        a, now = self.account(), self.now()
        if not self.is_ready():
            raise ValueError(f"Falta a chave do PacoteVício. Cole em {tracking.WHERE}." if self.is_on() else f"O Rastreio de encomendas está desligado. Ligue em {tracking.WHERE}.")
        if a["espera"] > now and (a["todos"] or not by_hand):
            raise ValueError(self._why_wait(a))

    @staticmethod
    def _why_wait(account):
        back = f" Voltam em {datetime.fromtimestamp(account['cota']['volta']):%d/%m/%Y}." if account["motivo"] == "quota_exceeded" and account["cota"] else ""
        return tracking.explain(account["motivo"]) + back

    def _ask(self, parcel):
        """Pergunta e põe a resposta nesta encomenda; TrackingError: não veio nenhuma. O CPF só vai depois que o PacoteVício diz que o código é
        da J&T."""
        a, moment = self.account(), self._moment()
        document = a["documento"] if parcel["transportadora"] == pacotevicio.JT else ""
        courier = parcel["transportadora"] if tracking.moves(parcel) else ""
        try:
            try:
                answer, quota = self.api.track(a["chave"], parcel["codigo"], courier, document)
            except TrackingError as e:
                if e.code != "document_required" or document or not a["documento"]:
                    raise
                answer, quota = self.api.track(a["chave"], parcel["codigo"], courier, a["documento"])
        except TrackingError as e:
            self._note(e)
            if e.code == "tracking_not_found" or e.code in tracking.NEEDS_HAND:
                tracking.miss(parcel, e.code, pacotevicio.JT if e.code == "document_required" else e.courier)
                parcel.update(lida=self.now(), proxima=self._next(parcel, moment))
            else:
                parcel.update(falta=parcel["falta"] or ("" if parcel["eventos"] else "sem_resposta"), proxima=self.now() + LATER)
            raise
        self._save_account(erro="", espera=0, todos=False, **({"cota": self._dated(quota)} if quota else {}))
        tracking.apply(parcel, answer, moment)
        parcel.update(lida=self.now(), proxima=self._next(parcel, moment))

    def _next(self, parcel, moment):
        followed = sum(tracking.is_followed(p, moment.date()) for p in self.parcels())
        return tracking.next_time(parcel, moment, tracking.hours_between(followed, self.account()["cota"], self.now())).timestamp()

    def _note(self, error):
        """O que a recusa diz da conta inteira."""
        quota = self._dated(error.quota) or self.account()["cota"]
        if error.code == "quota_exceeded":
            quota = {**(quota or {"limite": 0, "volta": int(self.now() + (error.wait or 86400))}), "resta": 0}
        changes = {"cota": quota} if quota else {}
        if error.code in WAITS:
            wait = max(60, quota["volta"] - self.now()) if error.code == "quota_exceeded" else error.wait or WAITS[error.code]
            changes.update(espera=self.now() + wait, motivo=error.code, todos=error.code in FOR_ALL or bool(error.wait), erro=error.code if error.code in tracking.ACCOUNT_ERRORS else "")
        if changes:
            self._save_account(**changes)

    def refresh(self, parcel_id, by_hand=True):
        """Pergunta por uma encomenda da lista. ValueError diz o que houve."""
        parcel = self.find(parcel_id)
        if not parcel:
            raise ValueError("Essa encomenda não está mais na lista.")
        if by_hand and self.now() - parcel["lida"] < tracking.MANUAL_GAP:
            return
        self._may_ask(by_hand)
        with self.lock:
            if parcel_id in self.asking:
                raise ValueError("Essa encomenda já está sendo atualizada. Espere um pouco.")
            self.asking.add(parcel_id)
        asked, failure = copy.deepcopy(parcel), None
        try:
            self._ask(asked)
        except TrackingError as e:
            failure = e
        finally:
            self.asking.discard(parcel_id)
        with self.lock:  # o que a pessoa mudou enquanto a resposta não vinha (Chegou, Tirar) fica
            d = self._data()
            for i, p in enumerate(d["encomendas"]):
                if p["id"] == parcel_id:
                    mine = ("produto", "chegou", "tirada", "avisou", "guardado", "sozinha", *(("avisar",) if asked["vista"] == p["vista"] else ()))
                    d["encomendas"][i] = {**asked, **{k: p[k] for k in mine if k in p}}
            self._keep(d)
        if failure and not (failure.code == "tracking_not_found" or failure.code in tracking.NEEDS_HAND):  # estas ficam escritas na própria encomenda
            raise ValueError(tracking.explain(failure.code))

    def round(self):
        """De minuto em minuto, de dia: pergunta pelas que estão na hora. Para antes do fim da cota."""
        moment, a = self._moment(), self.account()
        if not self.is_ready() or not tracking.is_awake(moment) or a["espera"] > self.now() or tracking.has_ended(a["cota"], self.now()):
            return 0
        due = sorted((p for p in self.parcels() if tracking.is_followed(p, moment.date()) and p["proxima"] <= self.now()), key=lambda p: (p["situacao"] != "saiu", p["proxima"]))
        for i, p in enumerate(due[:A_ROUND]):
            try:
                self.refresh(p["id"], by_hand=False)
            except ValueError as e:
                self.log("Rastreio de encomendas:", e)
                if self.account()["espera"] > self.now():
                    return i
        return len(due[:A_ROUND])
