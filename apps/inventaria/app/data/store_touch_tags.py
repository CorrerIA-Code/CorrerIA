"""As etiquetas de encostar dos cômodos, no inventário guardado."""
from services import enabled, touch_tags
import settings


class TouchTags:
    def link_tag(self, room_id: str, zone: str, code: str) -> tuple[dict, str]:
        """(o cômodo, de que lugar ela era). O updatedAt do cômodo fica: quem está com o Editar cômodo aberto não perde nada."""
        with self.lock:
            room = self.room(room_id)
            if not room or room.get("kind"):
                raise settings.ApiError(404, "Este cômodo não existe mais.")
            if zone and not any(i.get("room") == room_id and i.get("zone") == zone for i in self.data["items"]):
                raise settings.ApiError(404, "Esta zona não existe mais neste cômodo.")
            before = touch_tags.link(self.data["rooms"], room, zone, code)
            self.save()
            return room, before

    def place_of_tag(self, code: str) -> tuple[dict, str] | None:
        with self.lock:
            rooms, items = enabled.visible_data(consumables=False)
            return touch_tags.find_place(rooms, items, code)
