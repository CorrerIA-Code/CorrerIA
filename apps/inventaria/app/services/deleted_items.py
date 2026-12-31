"""Os Apagados (Configurações › Dados): o que a pessoa apagou, inteiro, para o Trazer de volta, pelo prazo que a casa escolheu. No documento apagados do
banco; não vai no Exportar nem no backup da pasta share (o do Home Assistant leva). Um erro ao ler ou gravar só vai para o
registro: nunca segura nem derruba o pedido de apagar.

Cada um: {id, em (segundos), tipo, comodo (o nome de onde saiu), area (bens, consumiveis ou nada), dado (o registro como estava)} e, no
que saiu pelo Juntar, junto: true. As fotos e os anexos dele esperam no disco o mesmo tempo."""
from __future__ import annotations

import copy
import json
import logging
import secrets
import threading
import time

from shared import house_numbers, kept_copies

DAY = 86400
KINDS = ("item", "vendido", "comodo")
log = logging.getLogger("inventaria")


def _serve(x) -> bool:
    return (isinstance(x, dict) and isinstance(x.get("id"), str) and isinstance(x.get("em"), (int, float)) and not isinstance(x["em"], bool)
            and x.get("tipo") in KINDS and isinstance(x.get("dado"), dict) and bool(x["dado"].get("id")) and bool(x["dado"].get("name")))


class Deleted:
    """ler(caminho, padrão) e gravar(caminho, valor): o read_json e o write_json_atomic do files.py."""

    def __init__(self, file, read, write, options=dict):
        self.file, self.read, self.write, self.options = file, read, write, options  # options(): o que a casa escolheu
        self.lock = threading.RLock()
        self.items: list[dict] = []  # o mais novo primeiro

    def open_(self) -> None:
        with self.lock:
            try:
                read_data = self.read(self.file, {})
            except (ValueError, OSError) as e:
                log.warning("Apagados: não consegui ler o %s: %s. A lista recomeça.", self.file, e)
                read_data = {}
            item_list = read_data.get("itens") if isinstance(read_data, dict) else None
            now = time.time()  # o relógio que andou para trás não guarda ninguém para sempre
            self.items = [dict(x, em=min(x["em"], now)) for x in (item_list if isinstance(item_list, list) else []) if _serve(x)]

    def _writes(self) -> None:
        try:
            self.write(self.file, {"versao": 1, "itens": self.items})
        except (OSError, ValueError) as e:
            log.warning("Apagados: não consegui gravar o %s: %s", self.file, e)

    def _stay(self, they_stay) -> None:
        if len(they_stay) != len(self.items):
            self.items = they_stay
            self._writes()

    # ------------------------------------------------------------ entra e sai
    def did_delete(self, kind: str, data: list[dict], where, together: bool = False) -> None:
        """Os que saíram agora; onde(dado): o cômodo dele (ou None)."""
        if not data:
            return
        at, new_ones = int(time.time()), []
        for d in data:
            room = where(d) or {}
            new_ones.append({"id": secrets.token_hex(6), "em": at, "tipo": kind, "comodo": room.get("name") or "",
                          **({"area": room["kind"]} if room.get("kind") else {}), **({"junto": True} if together else {}), "dado": copy.deepcopy(d)})
        with self.lock:
            self.items = new_ones + self.items
            self._writes()

    def came_back(self, data) -> None:
        """Os que estão de novo no inventário (Desfazer, restaurar, importar) saem daqui: o mesmo id, nascido na mesma hora."""
        keys = {(d.get("id"), d.get("createdAt")) for d in data}
        with self.lock:
            self._stay([x for x in self.items if (x["dado"].get("id"), x["dado"].get("createdAt")) not in keys])

    def strip(self, aid: str) -> None:
        with self.lock:
            self._stay([x for x in self.items if x["id"] != aid])

    def clean(self, now: float | None = None) -> None:
        """Os que passaram do prazo saem do arquivo."""
        with self.lock:
            self._stay(self.outside(now))

    def reset(self) -> None:
        """Começar do zero."""
        with self.lock:
            self._stay([])

    # ------------------------------------------------------------ consultas
    def outside(self, now: float | None = None) -> list[dict]:
        """Os que estão no prazo da casa (0: para sempre)."""
        keep = house_numbers.get(kept_copies.DELETED_NUMBERS, self.options(), "apagados_dias")
        limit = (time.time() if now is None else now) - keep * DAY if keep else 0
        with self.lock:
            return [x for x in self.items if x["em"] > limit]

    def grab(self, aid) -> dict | None:
        return next((x for x in self.outside() if x["id"] == aid), None)

    def has(self, iid) -> bool:
        """Um item com esse id está aqui: o que o app guarda pelo id (os recursos, o parecer, o preço) espera com ele."""
        return any(x["tipo"] == "item" and x["dado"]["id"] == iid for x in self.outside())

    def attachments(self, now: float | None = None) -> set:
        """Os arquivos dos anexos de quem está aqui."""
        return {a["file"] for x in self.outside(now) for a in x["dado"].get("anexos") or [] if isinstance(a, dict) and isinstance(a.get("file"), str)}

    def photos(self, default_value) -> dict:
        """{foto: quando saiu}, também dos que já passaram do prazo; padrao: o da foto num .json (PHOTO_IN_JSON)."""
        out: dict = {}
        with self.lock:
            for x in self.items:
                for f in default_value.findall(json.dumps(x["dado"], ensure_ascii=False)):
                    out[f] = max(out.get(f, 0), int(x["em"]))
        return out
