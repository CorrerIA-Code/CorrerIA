"""Achar um item ou um cômodo, e a ordem deles."""

from data import clean
from helpers import text_inventaria as text
import settings


class Consultas:
    def room(self, rid):
        return next((r for r in self.data["rooms"] if r["id"] == rid), None)

    def home_room(self, rid):
        """Um cômodo da casa (não as áreas Bens e Consumíveis) com esse id, ou None."""
        r = self.room(rid) if isinstance(rid, str) and rid else None
        return r if r and not r.get("kind") else None

    def home_rooms(self, v):
        """Os cômodos onde um consumível é usado: os ids (de uma lista ou de um id só, o formato antigo) que são cômodos da casa, sem
        repetir, até 40."""
        ids = v if isinstance(v, list) else [v]
        out = []
        for rid in ids:
            if self.home_room(rid) and rid not in out:
                out.append(rid)
        return out[:40]

    def item(self, iid):
        return next((i for i in self.data["items"] if i["id"] == iid), None)

    def next_seq(self, rid):
        """O próximo número do cômodo. Um número que já foi usado não volta (o ResolvIA liga tarefas pelo id do item)."""
        room = self.room(rid) or {}
        # o maior número de cada código fica também fora do cômodo (lastSeqs), porque o Começar do zero e o Apagar cômodo levam o cômodo
        # junto; sem isso, a Sala nova recomeçava no sal-001 e herdava as tarefas do de antes
        marca = clean.limpa_marcas(self.data.get("lastSeqs")).get(str(room.get("code") or "").upper(), 0)
        return max([i.get("seq") or 0 for i in self.data["items"] if i["room"] == rid] + [text.num_pos(room.get("lastSeq")), marca]) + 1

    def _marca_seq(self, code, seq):
        if not code or not isinstance(seq, int) or isinstance(seq, bool) or seq <= 0:
            return
        marcas = self.data["lastSeqs"] = clean.limpa_marcas(self.data.get("lastSeqs"))
        k = str(code).upper()
        marcas[k] = max(marcas.get(k, 0), seq)

    def _retire_seq(self, it):
        room = self.room(it.get("room"))
        if room and isinstance(it.get("seq"), int):
            room["lastSeq"] = max(text.num_pos(room.get("lastSeq")), it["seq"])
            self._marca_seq(room.get("code"), it["seq"])
        m = settings.ID_SEQ.fullmatch(str(it.get("id") or ""))
        if m:  # o código de quando o item nasceu (o cômodo pode ter mudado de código depois)
            self._marca_seq(m.group(1), int(m.group(2)))

    def _marca_tudo(self):
        """Antes de os cômodos e os itens saírem todos (Começar do zero, restaurar, importar): os números não voltam."""
        data = self.data
        for r in data.get("rooms") or []:
            if isinstance(r, dict):
                self._marca_seq(r.get("code"), text.num_pos(r.get("lastSeq")))
        for it in list(data.get("items") or []) + list(data.get("sold") or []):
            if isinstance(it, dict):
                self._retire_seq(it)

    def sorted_items(self):
        order = {r["id"]: r.get("order", 99) for r in self.data["rooms"]}
        return sorted(self.data["items"], key=lambda i: (order.get(i["room"], 99), i.get("seq") or 0))

    def tag(self, it):
        r = self.room(it["room"])
        return f"{(r or {}).get('code') or 'ITM'}-{int(it.get('seq') or 0):03d}"

    def public(self):
        return {
            "rev": self.data["rev"], "updatedAt": self.data.get("updatedAt"),
            "rooms": self.data["rooms"], "items": self.data["items"], "cats": self.cats(), "consCats": self.cons_cats(),
            "sold": self.sold(), "odiados": self.odiados(), "amados": self.amados(),  # Os amados de fora do inventário
            "lentNames": clean.clean_lent_names(self.data.get("lentNames")),
        }
