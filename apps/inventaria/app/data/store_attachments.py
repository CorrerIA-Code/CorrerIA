"""Os anexos de um item."""

from data import clean
import settings


class Anexos:
    def anexo_dono(self, iid: str) -> dict:
        """O item, o bem ou o vendido (o recibo da venda) dos anexos; um consumível não tem."""
        it = self.item(iid)
        if it is None:
            it = self.sold_item(iid)
        if not it:
            raise settings.ApiError(404, "Este item não existe mais. Atualize a página.")
        if self.is_cons(it.get("room")) and not it.get("soldAt"):
            raise settings.ApiError(400, "Um consumível não tem anexos.")
        return it

    def anexos_em_uso(self) -> set:
        return {a["file"] for i in self.data["items"] + self.sold() for a in clean.clean_anexos(i.get("anexos"))}

    def add_anexo(self, iid: str, meta: dict) -> dict:
        with self.lock:
            it = self.anexo_dono(iid)
            lista = clean.clean_anexos(it.get("anexos"))
            if len(lista) >= settings.ANEXOS_MAX:
                raise settings.ApiError(400, f"Cada item tem até {settings.ANEXOS_MAX} anexos. Apague um antes.")
            it["anexos"] = [*lista, meta]
            self.save()  # o updatedAt do item fica: o Editar aberto ao lado salva sem dar conflito
            return it

    def del_anexo(self, iid: str, file: str) -> dict:
        with self.lock:
            it = self.anexo_dono(iid)
            lista = clean.clean_anexos(it.get("anexos"))
            if not any(a["file"] == file for a in lista):
                raise settings.ApiError(404, "Este anexo não existe mais. Atualize a página.")
            lista = [a for a in lista if a["file"] != file]
            if lista:
                it["anexos"] = lista
            else:
                it.pop("anexos", None)
            self.save()
            return it

    def marca_nb(self, iid: str, file: str, quando: str) -> None:
        with self.lock:
            it = self.anexo_dono(iid)
            lista = clean.clean_anexos(it.get("anexos"))
            for a in lista:
                if a["file"] == file:
                    a["nb"] = quando
            it["anexos"] = lista
            self.save()
