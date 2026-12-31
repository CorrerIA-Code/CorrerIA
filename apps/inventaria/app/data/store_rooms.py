"""Os cômodos."""

from services import room_check
from data import clean, files
from helpers import dates, text_inventaria as text
from services import enabled
from shared.text_sizes import NAME
import settings


class Rooms:
    def _unique_code(self, wanted: str, skip_id=None) -> str:
        return files.free_code(wanted, {r["code"] for r in self.data["rooms"] if r["id"] != skip_id})

    def assets_room(self) -> dict | None:
        """A área Bens: o que não fica dentro de casa (casa, terreno, carro). É um "cômodo" do sistema, fora da lista de cômodos."""
        return next((r for r in self.data["rooms"] if r.get("kind") == "bens"), None)

    def consumables_room(self) -> dict | None:
        """A área Consumíveis (sabão em pó, filtro de café): o que se gasta e se compra de novo. Como a Bens,
        um "cômodo" do sistema fora da lista de cômodos; não conta no patrimônio."""
        return next((r for r in self.data["rooms"] if r.get("kind") == "consumiveis"), None)

    def _ensure_consumables(self) -> dict:
        room = self.consumables_room()
        if room:
            return room
        ids = {r["id"] for r in self.data["rooms"]}
        rid, n = "consumiveis", 2
        while rid in ids:
            rid, n = f"consumiveis-{n}", n + 1
        room = {"id": rid, "code": self._unique_code("CON"), "name": "Consumíveis", "kind": "consumiveis",
                "order": max([r.get("order", 0) for r in self.data["rooms"]] or [0]) + 1, "cover": 0, "photos": [], "updatedAt": dates.now_iso()}
        self.data["rooms"].append(room)
        self._normalize_order()
        self.save()
        return room

    def _ensure_assets(self) -> dict:
        room = self.assets_room()
        if room:
            return room
        ids = {r["id"] for r in self.data["rooms"]}
        rid, n = "bens", 2
        while rid in ids:
            rid, n = f"bens-{n}", n + 1
        room = {"id": rid, "code": self._unique_code("BEN"), "name": "Bens", "kind": "bens",
                "order": max([r.get("order", 0) for r in self.data["rooms"]] or [0]) + 1, "cover": 0, "photos": [], "updatedAt": dates.now_iso()}
        self.data["rooms"].append(room)
        # Imóveis e Veículos na lista de categorias da casa (a lista editada não tinha): só acrescenta, nada muda nos itens
        cats = self.cats()
        missing = [{"id": c, "name": settings.CATS[c]} for c in settings.ASSET_CATS if not any(x["id"] == c for x in cats)]
        if missing and self.data.get("cats"):
            at = next((i for i, c in enumerate(cats) if c["id"] == "outros"), len(cats))
            self.data["cats"] = cats[:at] + missing + cats[at:]
        self._normalize_order()
        self.save()
        return room

    def create_room(self, body: dict) -> dict:
        with self.lock:
            if body.get("kind") == "bens":  # a área Bens: criada na primeira vez, depois devolve a mesma
                if not enabled.assets_enabled():
                    raise settings.ApiError(409, "Os bens estão desligados. Para usar, ligue em Mais › Configurações › Opções.")
                return self._ensure_assets()
            if body.get("kind") == "consumiveis":  # a área Consumíveis: criada com o primeiro, depois devolve a mesma
                if not enabled.consumables_enabled():
                    raise settings.ApiError(409, "Os consumíveis estão desligados. Para usar, ligue em Mais › Configurações › Opções.")
                return self._ensure_consumables()
            if not enabled.items_enabled():
                raise settings.ApiError(409, "Os itens da casa estão desligados. Para usar, ligue em Mais › Configurações › Opções.")
            if body.get("kind"):
                raise settings.ApiError(400, "Tipo de cômodo inválido.")
            name = clean.text(body.get("name"), NAME, "nome do cômodo", required=True)
            code_in = clean.text(body.get("code"), 4, "código") or name
            room = self._new_room(name, code_in, self._color(body))  # Sem cor no pedido, a primeira livre (rooms_with_color, no _normalize_order)
            self.save()
            return room

    @staticmethod
    def _room_id(name: str, ids: set) -> str:
        rid, n = text.slug(name), 2
        while rid in ids:
            rid, n = f"{text.slug(name)}-{n}", n + 1
        return rid

    def _new_room(self, name: str, code_in: str, color=None) -> dict:
        general = self.room("geral")
        house = [r.get("order", 0) for r in self.data["rooms"] if not r.get("kind")]
        room = {
            "id": self._room_id(name, {r["id"] for r in self.data["rooms"]}), "code": self._unique_code(code_in), "name": name,
            # novos cômodos entram no fim da lista, antes de "Geral" (e a área Bens fica sempre depois de todos)
            "order": (general.get("order", 0) - 0.5) if general else max(house or [0]) + 1,
            "cover": 0, "photos": [], "updatedAt": dates.now_iso(), **({"cor": color} if color else {}),
        }
        self.data["rooms"].append(room)
        self._normalize_order()
        return room

    def update_room(self, rid: str, body: dict) -> dict:
        with self.lock:
            room = self.room(rid)
            if not room:
                raise settings.ApiError(404, "Este cômodo não existe mais.")
            if "_base" in body and str(body["_base"] or "") != str(room.get("updatedAt") or ""):  # Como no item
                raise settings.ApiError(409, "Este cômodo foi alterado em outro aparelho. Confira a versão atual antes de salvar.", room=room)
            upd = {}  # confere tudo antes: um pedido recusado não muda nada
            if "name" in body:
                upd["name"] = clean.text(body["name"], NAME, "nome do cômodo", required=True)
            if "code" in body:
                code = text.room_code(body["code"])
                if not code:
                    raise settings.ApiError(400, "O código precisa ter de 1 a 4 letras ou números.")
                if code != room["code"] and any(r["code"] == code for r in self.data["rooms"] if r["id"] != rid):
                    raise settings.ApiError(400, f"O código {code} já é usado por outro cômodo.")
                upd["code"] = code
            if self._color(body):  # A cor do cômodo (uma das 12 da paleta)
                upd["cor"] = body["cor"]
            if "photos" in body:
                photos = []
                for p in body["photos"] or []:
                    if not isinstance(p, dict) or not clean.photo_exists(p.get("file", "")):
                        raise settings.ApiError(400, "Uma das fotos do cômodo não foi encontrada.")
                    photos.append({"file": p["file"], "label": clean.text(p.get("label"), NAME, "legenda")})
                upd["photos"] = photos
            room.update(upd)
            if "cover" in body:
                c = body["cover"]
                room["cover"] = c if isinstance(c, int) and not isinstance(c, bool) and 0 <= c < max(1, len(room["photos"])) else 0
            if room.get("cover", 0) >= max(1, len(room["photos"])):
                room["cover"] = 0
            room["updatedAt"] = dates.now_iso()
            self.save()
            return room

    def _add_room_photo(self, rid, file, label):
        room = self.room(rid)
        if not room or not clean.photo_exists(file or ""):
            return
        if not any(p["file"] == file for p in room["photos"]):
            room["photos"].append({"file": file, "label": clean.text(label, NAME, "legenda")})
            room["updatedAt"] = dates.now_iso()

    def add_room_photo(self, rid, body):
        with self.lock:
            if not self.room(rid):
                raise settings.ApiError(404, "Este cômodo não existe mais.")
            if not clean.photo_exists(body.get("file", "")):
                raise settings.ApiError(400, "A foto não foi encontrada. Envie de novo.")
            self._add_room_photo(rid, body["file"], body.get("label"))
            self.save()
            return self.room(rid)

    def check_room(self, rid: str, body: dict) -> dict:
        """A conferência de um cômodo (room_check.py). de_novo: começa outra (True: sempre; o fim da que a tela mostrava: só se ela ainda é
        a de lá, porque outra pessoa pode já ter começado a nova, e a marca entra nela); marcas: {id: "aqui", "nao" ou ""}; terminar:
        fecha, com o resto ("aqui" ou "nao") para os sem marca. O updatedAt do cômodo fica: quem está com o Editar cômodo aberto não
        perde nada."""
        with self.lock:
            room = self.room(rid)
            if not room or room.get("kind"):
                raise settings.ApiError(404, "Este cômodo não existe mais.")
            ids, now, conf = room_check.of_room(self.data["items"], rid), dates.now_iso(), room.get("conf")
            if not ids:
                raise settings.ApiError(409, "Este cômodo não tem itens para conferir.")
            try:
                new_item = body.get("de_novo")
                if new_item is True or new_item and new_item == (conf or {}).get("fim"):
                    conf = room_check.new_one(conf, now)
                if "marcas" in body:
                    conf = room_check.brand(conf, ids, body["marcas"], now)
                if body.get("terminar") is True:
                    conf = room_check.ends(conf, ids, now, body.get("resto"))
            except ValueError as e:
                raise settings.ApiError(409, str(e)) from None
            if conf != room.get("conf"):
                room["conf"] = conf
                self.save()
            return room

    def reorder_rooms(self, ids: list):
        with self.lock:
            pos = {rid: n for n, rid in enumerate(ids or [])}
            for r in self.data["rooms"]:
                r["order"] = pos.get(r["id"], len(pos) + r.get("order", 0))
            self._normalize_order()
            self.save()
            return self.data["rooms"]

    def _normalize_order(self, data=None):
        rooms = (self.data if data is None else data)["rooms"]
        rooms.sort(key=lambda r: (settings.AREAS.index(r.get("kind")) + 1 if r.get("kind") in settings.AREAS else 0, r.get("order", 0)))
        for n, r in enumerate(rooms):
            r["order"] = n
        clean.rooms_with_color(rooms)  # O cômodo novo, o restaurado ou o importado sem cor ganha uma

    def delete_room(self, rid):
        with self.lock:
            room = self.room(rid)
            if not room:
                raise settings.ApiError(404, "Este cômodo não existe mais.")
            if any(i["room"] == rid for i in self.data["items"]):
                raise settings.ApiError(400, "Mova ou apague os itens deste cômodo antes de apagá-lo.")
            self._mark_seq(room.get("code"), text.num_pos(room.get("lastSeq")))  # um cômodo novo com o mesmo código continua dali
            self.data["rooms"].remove(room)
            self._normalize_order()
            self.save()
            self.deleted.did_delete("comodo", [room], lambda d: None)
            return room
