"""Juntar itens repetidos e trazer de volta os apagados."""
import copy
import secrets
from datetime import date

from services import merge_rules
from data import clean
from helpers import dates, text_inventaria as text
from integrations import gerencia
from services import attachments as services_attachments, enabled
import settings


class Merge:
    def _mergeables(self, ids) -> tuple[list, bool]:
        """Os itens pedidos e se são consumíveis; de 2 a 6, todos da casa, todos bens ou todos consumíveis."""
        ids = list(dict.fromkeys(str(x) for x in ids)) if isinstance(ids, list) else []
        if not merge_rules.MIN <= len(ids) <= merge_rules.MAX:
            raise settings.ApiError(400, f"Escolha de {merge_rules.MIN} a {merge_rules.MAX} itens para juntar.")
        items = [self.item(x) for x in ids]
        if None in items:
            raise settings.ApiError(404, "Um dos itens não existe mais. Atualize a página.")
        kinds = {(self.room(i.get("room")) or {}).get("kind") or "" for i in items}
        if len(kinds) > 1:
            raise settings.ApiError(400, "Só dá para juntar itens do mesmo tipo: da casa, bens ou consumíveis.")
        return items, kinds == {"consumiveis"}

    def join_preview(self, ids) -> dict:
        """Antes de juntar: {fica: o mais completo, cons, opcoes: {id: (o veio do juntar.junta somando, o de quem é o mesmo item)}},
        com cada um no lugar do que fica."""
        with self.lock:
            items, cons = self._mergeables(ids)
            return {"fica": merge_rules.most_complete(items)["id"], "cons": cons,
                    "opcoes": {f["id"]: tuple(merge_rules.merge(f, [i for i in items if i is not f], cons, total)[1] for total in (True, False)) for f in items}}

    def join_items(self, stays, ids, user, total=True) -> dict:
        """Um fica com o que os outros tinham; os outros vão para os Apagados (junto). Sem fica, o mais completo; sem soma, a
        quantidade e o valor são os dele. Tudo ou nada, gravado uma vez. Devolve {item, saem, cons, veio, antes: o que o unjoin
        precisa}."""
        with self.lock:
            items, cons = self._mergeables(ids)
            it = next((i for i in items if i["id"] == stays), None) if stays else merge_rules.most_complete(items)
            if not it:
                raise settings.ApiError(400, "O que fica precisa ser um dos escolhidos.")
            they_leave = [i for i in items if i is not it]
            new_item, came = merge_rules.merge(it, they_leave, cons, total)
            if total and not cons:  # O valor de hoje continua o mesmo, também com os valores de datas diferentes
                rates = gerencia.gerencia_rates() or {}
                day = merge_rules.total_day(new_item, items, lambda i: enabled.item_rate(i, rates), enabled.today_value, date.today())
                if day:
                    new_item["valueAt"] = day
            if not cons:
                self._card(new_item)  # Até quando vai, com a garantia e o cartão que ficaram
            new_item["updatedAt"] = dates.now_iso()
            if user:
                new_item["updatedBy"] = user
            order = {i["id"]: n for n, i in enumerate(self.data["items"])}
            before = {"fica": copy.deepcopy(it), "saem": copy.deepcopy(sorted(they_leave, key=lambda i: order[i["id"]])), "ordem": order,
                     "depois": new_item["updatedAt"], "trocados": {}}
            leaving_ids = {i["id"] for i in they_leave}
            for a in self.data["items"]:  # os arquivados que diziam «substituído por» um dos que saem
                if a.get("replacedBy") in leaving_ids and a is not it:
                    before["trocados"][a["id"]] = a["replacedBy"]
                    a["replacedBy"] = it["id"]
            it.clear()
            it.update(new_item)
            for i in they_leave:
                self._retire_seq(i)
            self.data["items"] = [i for i in self.data["items"] if i["id"] not in leaving_ids]
            self.save()
            for i in they_leave:
                services_attachments.loose_attachments(i)  # só os que não couberam no que ficou
            self.deleted.did_delete("item", they_leave, lambda d: self.room(d.get("room")), together=True)
            return {"item": it, "saem": they_leave, "cons": cons, "veio": came, "antes": before}

    def unjoin(self, before: dict) -> list:
        """O Desfazer do Juntar: o que ficou e os que saíram como eram, no lugar deles. Devolve todos."""
        with self.lock:
            it = self.item(before["fica"]["id"])
            if not it or it.get("updatedAt") != before["depois"] or any(self.item(i["id"]) or not self.room(i.get("room")) for i in before["saem"]):
                raise settings.ApiError(409, "O item mudou depois de juntar. O que saiu está em Mais › Configurações › Dados › Apagados.")
            it.clear()
            it.update(copy.deepcopy(before["fica"]))
            come_back = copy.deepcopy(before["saem"])
            for iid, was in before["trocados"].items():
                a = self.item(iid)
                if a and a.get("replacedBy") == it["id"]:
                    a["replacedBy"] = was
            last = len(before["ordem"])
            self.data["items"] = sorted(self.data["items"] + come_back, key=lambda i: before["ordem"].get(i["id"], last))
            self.save()
            self.deleted.came_back(come_back)
            return [it, *come_back]

    def _splits(self, d: dict) -> None:
        """Um que o Juntar pôs em outro voltou a ser um item: o outro não responde mais por ele."""
        dele = {d["id"], *(j["id"] for j in merge_rules.clean_joined(d.get("joined")))}
        names = {text.fold(n) for n in d.get("oldNames") or []}
        for i in self.data["items"]:
            if i is not d and d["id"] in (j["id"] for j in merge_rules.clean_joined(i.get("joined"))) and i.get("oldNames"):
                i["oldNames"] = [n for n in i["oldNames"] if text.fold(n) not in names]
            if i is not d and i.get("joined"):
                i["joined"] = [j for j in merge_rules.clean_joined(i["joined"]) if j["id"] not in dele]
                if not i["joined"]:
                    i.pop("joined")

    def delete_item(self, iid: str, stash: bool = True) -> dict:
        """guardar: vai para os Apagados (não, no Desfazer de quem acabou de criar)."""
        with self.lock:
            it = self.item(iid)
            if not it:
                raise settings.ApiError(404, "Este item não existe mais.")
            self.data["items"].remove(it)
            self._retire_seq(it)
            self.save()
            services_attachments.loose_attachments(it)  # Os arquivos ficam 30 dias (o Desfazer, as Versões anteriores) e saem
            if stash:
                self.deleted.did_delete("item", [it], lambda d: self.room(d.get("room")))
            return it

    # --: o Trazer de volta dos Apagados (Mais › Configurações › Dados e o CorrerIA)
    def bring_back(self, aid) -> dict:
        """Um dos Apagados volta como era, com as fotos, os anexos, o gosto e as datas: o item para o cômodo dele (o que não
        existe mais: o Sem cômodo), o vendido para os Vendidos e o cômodo para o lugar dele na lista. Com o mesmo id, o que o
        app guarda dele (as novidades, o parecer, as tarefas do ResolvIA) volta junto. Devolve {tipo, item, sold ou room, onde}."""
        with self.lock:
            x = self.deleted.grab(aid)
            if not x:
                raise settings.ApiError(404, "Este item não está mais nos Apagados. Atualize a página.")
            d = copy.deepcopy(x["dado"])
            if x["tipo"] != "comodo" and (self.item(d["id"]) or self.sold_item(d["id"])):
                d["id"] = f"{d['id']}-{secrets.token_hex(2)}"  # outro ficou com o código dele (um inventário importado depois)
            if x["tipo"] == "comodo":
                out = {"room": self._restore_room(d), "onde": "Cômodos"}
            elif x["tipo"] == "vendido":
                item_list, when = list(self.sold()), str(d.get("soldTs") or "")
                item_list.insert(next((n for n, v in enumerate(item_list) if str(v.get("soldTs") or "") > when), len(item_list)), d)
                self.data["sold"] = item_list[-clean.MAX_SOLD:]
                out = {"sold": d, "onde": "Vendidos"}
            else:
                room = self._restore_item(d, x.get("area"))
                self._splits(d)
                out = {"item": d, "onde": room["name"]}
            self.save()
            self.deleted.strip(x["id"])
            return {"tipo": x["tipo"], **out}

    def _restore_item(self, d: dict, area) -> dict:
        room = self.room(d.get("room"))
        if not room or room.get("kind") != area:  # o cômodo saiu depois
            room = self._ensure_assets() if area == "bens" else self._ensure_consumables() if area == "consumiveis" else self._without_room()
            d.update(room=room["id"], seq=None)
        if d.get("seq") in {None, *(i.get("seq") for i in self.data["items"] if i.get("room") == room["id"])}:
            d["seq"] = self.next_seq(room["id"])
        d["photos"] = [p for p in d.get("photos") or [] if isinstance(p, str) and clean.photo_exists(p)]
        if area == "consumiveis":
            d["cat"] = d["cat"] if d.get("cat") in self.cons_cat_map() else settings.CONS_OTHERS  # a categoria apagada depois
            used = self.home_rooms(d.pop("usedIn", None))
            d.update({"usedIn": used} if used else {})
        elif d.get("cat") not in self.cat_map():
            d["cat"] = "outros"
        self.data["items"].append(d)
        return room

    def _restore_room(self, d: dict) -> dict:
        ids = {r["id"] for r in self.data["rooms"]}
        if d["id"] in ids:
            d["id"] = self._room_id(d["name"], ids)
        d["code"] = self._unique_code(str(d.get("code") or d["name"]))
        d["photos"] = [p for p in d.get("photos") or [] if isinstance(p, dict) and clean.photo_exists(p.get("file") or "")]
        if d.get("cover", 0) >= max(1, len(d["photos"])):
            d["cover"] = 0
        d["order"] = d.get("order", 0) - 0.5  # entre os que estavam ao lado dele
        self.data["rooms"].append(d)
        self._normalize_order()
        return d

    def _without_room(self) -> dict:
        """O cômodo de quem volta e não tem mais o dele: criado na primeira vez."""
        return next((r for r in self.data["rooms"] if not r.get("kind") and text.fold(r.get("name") or "") == "sem comodo"), None) or self._new_room("Sem cômodo", "SEM")
