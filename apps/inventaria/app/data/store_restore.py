"""Conferir um inventário inteiro e trocar pelo de um arquivo."""

from services import room_check, touch_tags
from data import clean, files, restore
from helpers import text_inventaria as text
from services import attachments as services_attachments
import settings


class Verification:
    @staticmethod
    def check_inventory(data):
        if not isinstance(data, dict) or not isinstance(data.get("rooms"), list) or not isinstance(data.get("items"), list):
            raise settings.ApiError(400, restore.NOT_A_BACKUP)  # Os textos da família

        def damaged(reason):  # o detalhe vai para o registro; a tela diz o que fazer
            settings.log.warning("Importar: o inventário do arquivo tem %s", reason)
            return settings.ApiError(400, restore.DAMAGED)

        def id_ok(v):  # o app grava texto; um número num .json feito à mão também vale (uma lista ou um objeto, não)
            return isinstance(v, (str, int)) and not isinstance(v, bool) and v != ""
        room_ids = set()
        for n, r in enumerate(data["rooms"]):
            if not isinstance(r, dict) or not id_ok(r.get("id")) or not r.get("name"):
                raise damaged("um cômodo sem id ou nome")
            if r["id"] in room_ids:
                raise damaged("dois cômodos com o mesmo id")
            if not r.get("code"):
                r["code"] = files.free_code(str(r["id"])[:3], {x.get("code") for x in data["rooms"] if isinstance(x, dict) and x.get("code")})
            if not isinstance(r.get("photos"), list):  # photos pode vir null
                r["photos"] = []
            r.setdefault("cover", 0)
            r["photos"] = [p if isinstance(p, dict) else {"file": p, "label": ""} for p in r["photos"]]
            conf = room_check.clean(r.pop("conf", None))
            if conf:
                r["conf"] = conf
            try:  # um "2" num cômodo e um 3 no outro não se comparam na hora de ordenar
                r["order"] = int(r.get("order", n))
            except (TypeError, ValueError):
                r["order"] = n
            room_ids.add(r["id"])
        touch_tags.clean_rooms(data["rooms"])
        item_ids, enabled = set(), set()
        for i in data["items"]:
            if not isinstance(i, dict) or not id_ok(i.get("id")) or not id_ok(i.get("room")) or i["room"] not in room_ids:
                raise damaged("um item sem id ou com cômodo desconhecido")
            if i["id"] in item_ids:
                raise damaged("dois itens com o mesmo id")
            item_ids.add(i["id"])
            if not isinstance(i.get("photos"), list):
                i["photos"] = [i["photo"]] if i.get("photo") else []
            i.pop("photo", None)
            try:
                i["value"] = text.parse_value(i.get("value"))  # "1.200,50" num .json feito à mão vira número (planilha e backup contam)
            except settings.ApiError:
                i["value"] = 0
            clean._file_attachments(i)
            clean._file_loan(i)
            clean._file_device(i, enabled)
            clean._file_parts(i)
            clean._beside_file(i)
            clean._file_card(i)
        names = clean.clean_lent_names(data.pop("lentNames", None))
        if names:
            data["lentNames"] = names
        sold = clean.clean_sold(data.get("sold"))
        if sold:
            for v in sold:
                clean._file_attachments(v)
                clean._file_parts(v)
                clean._beside_file(v)
            data["sold"] = sold
        else:
            data.pop("sold", None)
        for key in ("odiados", "amados"):  # As marcas e os produtos odiados; E os amados
            item_list = clean.clean_disliked_ones(data.get(key))
            if item_list:
                data[key] = item_list
            else:
                data.pop(key, None)
        ccats = clean.clean_cons_cats(data.get("consCats"))
        if ccats:
            data["consCats"] = ccats
        else:
            data.pop("consCats", None)
        cats = clean.clean_cats(data.get("cats"))
        if cats:
            data["cats"] = cats
        else:
            data.pop("cats", None)
        brands = clean.clean_brands(data.get("lastSeqs"))
        if brands:
            data["lastSeqs"] = brands
        else:
            data.pop("lastSeqs", None)
        if not isinstance(data.get("rev"), int) or isinstance(data.get("rev"), bool):
            data["rev"] = 0
        return data

    def has_data(self):
        return bool(self.data.get("items") or self.data.get("rooms"))

    def replace_all(self, data: dict, reason="restore"):
        data = self.check_inventory(data)
        with self.lock:
            self.snapshot_if_due(force=True, reason=reason)
            # tudo é conferido e arrumado no arquivo novo antes de ele entrar no lugar; com um erro, fica o de antes
            self._mark_all()  # os números de agora não voltam, nem depois de restaurar uma versão mais antiga
            for k, n in clean.clean_brands(self.data.get("lastSeqs")).items():
                data.setdefault("lastSeqs", {})[k] = max(data.get("lastSeqs", {}).get(k, 0), n)
            data["rev"] = max(int(self.data.get("rev", 0)), data["rev"])
            data.setdefault("format", "inventario-casa")
            data.setdefault("schema", 1)
            self._normalize_order(data)
            before = self.data
            usage = self.attachments_in_use()
            self.data = data
            try:
                self.save(new_item=True)
            except Exception:
                self.data = before
                raise
            services_attachments.loose_attachments(None, usage - self.attachments_in_use())  # Os que o arquivo novo não usa contam 30 dias de hoje
            self.deleted.came_back(data["rooms"] + data["items"] + self.sold())
