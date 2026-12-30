"""Os vendidos: vender, receber e desfazer."""
from datetime import date, timedelta

from data import clean
from helpers import dates, text_inventaria as text
from services import attachments as services_attachments, news
import settings


class SoldItems:
    # inteiro, com o valor e o dia da venda; o Desfazer o traz de volta.
    def sold(self) -> list:
        return self.data.get("sold") if isinstance(self.data.get("sold"), list) else []

    def sold_item(self, iid):
        return next((i for i in self.sold() if i.get("id") == iid), None)

    def sell_item(self, iid: str, value, when, user) -> dict:
        with self.lock:
            it = self.item(iid)
            if not it:
                raise settings.ApiError(404, "Este item não existe mais.")
            if self.is_cons(it.get("room")):
                raise settings.ApiError(400, "Um consumível não se vende por aqui.")
            amount = text.parse_value(value)
            day = str(when or "").strip() or news.news_today().isoformat()
            try:
                day = date.fromisoformat(day).isoformat()
            except ValueError:
                raise settings.ApiError(400, "A data da venda: como 2026-11-28.") from None
            # o dia é o do relógio de quem vende (o celular): um dia de folga para o fuso
            if day > (max(news.news_today(), date.today()) + timedelta(days=1)).isoformat():
                raise settings.ApiError(400, "A data da venda não pode ser no futuro.")
            room = self.room(it.get("room")) or {}
            vend = dict(it, soldValue=amount, soldAt=day, soldTs=dates.now_iso(), soldRoom=room.get("name") or "", soldTag=self.tag(it))
            if user:
                vend["soldBy"] = user
            self.data["items"].remove(it)
            self._retire_seq(it)
            self.data["sold"] = ([*self.sold(), vend])[-clean.MAX_SOLD:]
            self.save()
            return vend

    def unsell_item(self, iid: str) -> dict:
        with self.lock:
            vend = self.sold_item(iid)
            if not vend:
                raise settings.ApiError(404, "Este item não está mais nos vendidos.")
            if not self.room(vend.get("room")):
                raise settings.ApiError(409, "O cômodo deste item não existe mais: não dá para trazê-lo de volta.")
            if self.item(iid):
                raise settings.ApiError(409, "Já há um item com este código no inventário.")
            it = {k: v for k, v in vend.items() if not k.startswith("sold")}
            used_items = {i.get("seq") for i in self.data["items"] if i.get("room") == it["room"]}
            if it.get("seq") in used_items:
                it["seq"] = self.next_seq(it["room"])
            self.data["sold"] = [i for i in self.sold() if i is not vend]
            self.data["items"].append(it)
            self.save()
            return it

    def delete_sold(self, iid: str) -> dict:
        with self.lock:
            vend = self.sold_item(iid)
            if not vend:
                raise settings.ApiError(404, "Este item não está mais nos vendidos.")
            self.data["sold"] = [i for i in self.sold() if i is not vend]
            self.save()
            services_attachments.loose_attachments(vend)  # O recibo da venda sai depois de 30 dias
            self.deleted.did_delete("vendido", [vend], lambda d: {"name": d.get("soldRoom")})
            return vend

    def reserve_receive(self, iid: str) -> dict:
        """confere e marca, na trava, que o recebimento vai para o GerencIA: dois toques (ou a tela e o CorrerIA
         juntos) não lançam a mesma venda duas vezes. Devolve uma cópia do vendido; o release_receive tira a marca."""
        with self.lock:
            vend = self.sold_item(iid)
            if not vend:
                raise settings.ApiError(404, "Este item não está mais nos vendidos.")
            if vend.get("soldReceived"):
                raise settings.ApiError(409, "O recebimento deste item já foi lançado.")
            if iid in self.receiving:
                raise settings.ApiError(409, "O recebimento deste item já está indo para o GerencIA.")
            self.receiving.add(iid)
            return dict(vend)

    def release_receive(self, iid: str):
        with self.lock:
            self.receiving.discard(iid)

    def mark_received(self, iid: str, where: str) -> dict:
        with self.lock:
            vend = self.sold_item(iid)
            if not vend:
                raise settings.ApiError(404, "Este item não está mais nos vendidos.")
            vend["soldReceived"] = where
            self.save()
            return vend
