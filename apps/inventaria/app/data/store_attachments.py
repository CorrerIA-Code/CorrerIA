"""Os anexos de um item."""

from data import clean
import settings


class Attachments:
    def attachment_owner(self, iid: str) -> dict:
        """O item, o bem ou o vendido (o recibo da venda) dos anexos; um consumível não tem."""
        it = self.item(iid)
        if it is None:
            it = self.sold_item(iid)
        if not it:
            raise settings.ApiError(404, "Este item não existe mais. Atualize a página.")
        if self.is_cons(it.get("room")) and not it.get("soldAt"):
            raise settings.ApiError(400, "Um consumível não tem anexos.")
        return it

    def attachments_in_use(self) -> set:
        return {a["file"] for i in self.data["items"] + self.sold() for a in clean.clean_attachments(i.get("anexos"))}

    def add_attachment(self, iid: str, meta: dict) -> dict:
        with self.lock:
            it = self.attachment_owner(iid)
            item_list = clean.clean_attachments(it.get("anexos"))
            if len(item_list) >= settings.ATTACHMENTS_MAX:
                raise settings.ApiError(400, f"Cada item tem até {settings.ATTACHMENTS_MAX} anexos. Apague um antes.")
            it["anexos"] = [*item_list, meta]
            self.save()  # o updatedAt do item fica: o Editar aberto ao lado salva sem dar conflito
            return it

    def del_attachment(self, iid: str, file: str) -> dict:
        with self.lock:
            it = self.attachment_owner(iid)
            item_list = clean.clean_attachments(it.get("anexos"))
            if not any(a["file"] == file for a in item_list):
                raise settings.ApiError(404, "Este anexo não existe mais. Atualize a página.")
            item_list = [a for a in item_list if a["file"] != file]
            if item_list:
                it["anexos"] = item_list
            else:
                it.pop("anexos", None)
            self.save()
            return it

    def mark_nb(self, iid: str, file: str, when: str) -> None:
        with self.lock:
            it = self.attachment_owner(iid)
            item_list = clean.clean_attachments(it.get("anexos"))
            for a in item_list:
                if a["file"] == file:
                    a["nb"] = when
            it["anexos"] = item_list
            self.save()
