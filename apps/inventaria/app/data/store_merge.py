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


class Juntar:
    def _juntaveis(self, ids) -> tuple[list, bool]:
        """Os itens pedidos e se são consumíveis; de 2 a 6, todos da casa, todos bens ou todos consumíveis."""
        ids = list(dict.fromkeys(str(x) for x in ids)) if isinstance(ids, list) else []
        if not merge_rules.MIN <= len(ids) <= merge_rules.MAX:
            raise settings.ApiError(400, f"Escolha de {merge_rules.MIN} a {merge_rules.MAX} itens para juntar.")
        itens = [self.item(x) for x in ids]
        if None in itens:
            raise settings.ApiError(404, "Um dos itens não existe mais. Atualize a página.")
        tipos = {(self.room(i.get("room")) or {}).get("kind") or "" for i in itens}
        if len(tipos) > 1:
            raise settings.ApiError(400, "Só dá para juntar itens do mesmo tipo: da casa, bens ou consumíveis.")
        return itens, tipos == {"consumiveis"}

    def join_preview(self, ids) -> dict:
        """Antes de juntar: {fica: o mais completo, cons, opcoes: {id: (o veio do juntar.junta somando, o de quem é o mesmo item)}},
        com cada um no lugar do que fica."""
        with self.lock:
            itens, cons = self._juntaveis(ids)
            return {"fica": merge_rules.mais_completo(itens)["id"], "cons": cons,
                    "opcoes": {f["id"]: tuple(merge_rules.junta(f, [i for i in itens if i is not f], cons, soma)[1] for soma in (True, False)) for f in itens}}

    def join_items(self, fica, ids, user, soma=True) -> dict:
        """Um fica com o que os outros tinham; os outros vão para os Apagados (junto). Sem fica, o mais completo; sem soma, a
        quantidade e o valor são os dele. Tudo ou nada, gravado uma vez. Devolve {item, saem, cons, veio, antes: o que o unjoin
        precisa}."""
        with self.lock:
            itens, cons = self._juntaveis(ids)
            it = next((i for i in itens if i["id"] == fica), None) if fica else merge_rules.mais_completo(itens)
            if not it:
                raise settings.ApiError(400, "O que fica precisa ser um dos escolhidos.")
            saem = [i for i in itens if i is not it]
            novo, veio = merge_rules.junta(it, saem, cons, soma)
            if soma and not cons:  # O valor de hoje continua o mesmo, também com os valores de datas diferentes
                taxas = gerencia.gerencia_taxas() or {}
                dia = merge_rules.dia_do_total(novo, itens, lambda i: enabled.taxa_do_item(i, taxas), enabled.valor_hoje, date.today())
                if dia:
                    novo["valueAt"] = dia
            if not cons:
                self._cartao(novo)  # Até quando vai, com a garantia e o cartão que ficaram
            novo["updatedAt"] = dates.now_iso()
            if user:
                novo["updatedBy"] = user
            ordem = {i["id"]: n for n, i in enumerate(self.data["items"])}
            antes = {"fica": copy.deepcopy(it), "saem": copy.deepcopy(sorted(saem, key=lambda i: ordem[i["id"]])), "ordem": ordem,
                     "depois": novo["updatedAt"], "trocados": {}}
            ids_saem = {i["id"] for i in saem}
            for a in self.data["items"]:  # os arquivados que diziam «substituído por» um dos que saem
                if a.get("replacedBy") in ids_saem and a is not it:
                    antes["trocados"][a["id"]] = a["replacedBy"]
                    a["replacedBy"] = it["id"]
            it.clear()
            it.update(novo)
            for i in saem:
                self._retire_seq(i)
            self.data["items"] = [i for i in self.data["items"] if i["id"] not in ids_saem]
            self.save()
            for i in saem:
                services_attachments.anexos_soltos(i)  # só os que não couberam no que ficou
            self.apagados.apagou("item", saem, lambda d: self.room(d.get("room")), junto=True)
            return {"item": it, "saem": saem, "cons": cons, "veio": veio, "antes": antes}

    def unjoin(self, antes: dict) -> list:
        """O Desfazer do Juntar: o que ficou e os que saíram como eram, no lugar deles. Devolve todos."""
        with self.lock:
            it = self.item(antes["fica"]["id"])
            if not it or it.get("updatedAt") != antes["depois"] or any(self.item(i["id"]) or not self.room(i.get("room")) for i in antes["saem"]):
                raise settings.ApiError(409, "O item mudou depois de juntar. O que saiu está em Mais › Configurações › Dados › Apagados.")
            it.clear()
            it.update(copy.deepcopy(antes["fica"]))
            voltam = copy.deepcopy(antes["saem"])
            for iid, era in antes["trocados"].items():
                a = self.item(iid)
                if a and a.get("replacedBy") == it["id"]:
                    a["replacedBy"] = era
            ultimo = len(antes["ordem"])
            self.data["items"] = sorted(self.data["items"] + voltam, key=lambda i: antes["ordem"].get(i["id"], ultimo))
            self.save()
            self.apagados.voltou(voltam)
            return [it, *voltam]

    def _separa(self, d: dict) -> None:
        """Um que o Juntar pôs em outro voltou a ser um item: o outro não responde mais por ele."""
        dele = {d["id"], *(j["id"] for j in merge_rules.clean_joined(d.get("joined")))}
        nomes = {text.fold(n) for n in d.get("oldNames") or []}
        for i in self.data["items"]:
            if i is not d and d["id"] in (j["id"] for j in merge_rules.clean_joined(i.get("joined"))) and i.get("oldNames"):
                i["oldNames"] = [n for n in i["oldNames"] if text.fold(n) not in nomes]
            if i is not d and i.get("joined"):
                i["joined"] = [j for j in merge_rules.clean_joined(i["joined"]) if j["id"] not in dele]
                if not i["joined"]:
                    i.pop("joined")

    def delete_item(self, iid: str, guardar: bool = True) -> dict:
        """guardar: vai para os Apagados (não, no Desfazer de quem acabou de criar)."""
        with self.lock:
            it = self.item(iid)
            if not it:
                raise settings.ApiError(404, "Este item não existe mais.")
            self.data["items"].remove(it)
            self._retire_seq(it)
            self.save()
            services_attachments.anexos_soltos(it)  # Os arquivos ficam 30 dias (o Desfazer, as Versões anteriores) e saem
            if guardar:
                self.apagados.apagou("item", [it], lambda d: self.room(d.get("room")))
            return it

    # --: o Trazer de volta dos Apagados (Mais › Configurações › Dados e o CorrerIA)
    def trazer_de_volta(self, aid) -> dict:
        """Um dos Apagados volta como era, com as fotos, os anexos, o gosto e as datas: o item para o cômodo dele (o que não
        existe mais: o Sem cômodo), o vendido para os Vendidos e o cômodo para o lugar dele na lista. Com o mesmo id, o que o
        app guarda dele (as novidades, o parecer, as tarefas do ResolvIA) volta junto. Devolve {tipo, item, sold ou room, onde}."""
        with self.lock:
            x = self.apagados.pega(aid)
            if not x:
                raise settings.ApiError(404, "Este item não está mais nos Apagados. Atualize a página.")
            d = copy.deepcopy(x["dado"])
            if x["tipo"] != "comodo" and (self.item(d["id"]) or self.sold_item(d["id"])):
                d["id"] = f"{d['id']}-{secrets.token_hex(2)}"  # outro ficou com o código dele (um inventário importado depois)
            if x["tipo"] == "comodo":
                out = {"room": self._volta_comodo(d), "onde": "Cômodos"}
            elif x["tipo"] == "vendido":
                lista, quando = list(self.sold()), str(d.get("soldTs") or "")
                lista.insert(next((n for n, v in enumerate(lista) if str(v.get("soldTs") or "") > quando), len(lista)), d)
                self.data["sold"] = lista[-clean.MAX_SOLD:]
                out = {"sold": d, "onde": "Vendidos"}
            else:
                room = self._volta_item(d, x.get("area"))
                self._separa(d)
                out = {"item": d, "onde": room["name"]}
            self.save()
            self.apagados.tira(x["id"])
            return {"tipo": x["tipo"], **out}

    def _volta_item(self, d: dict, area) -> dict:
        room = self.room(d.get("room"))
        if not room or room.get("kind") != area:  # o cômodo saiu depois
            room = self._ensure_bens() if area == "bens" else self._ensure_consumiveis() if area == "consumiveis" else self._sem_comodo()
            d.update(room=room["id"], seq=None)
        if d.get("seq") in {None, *(i.get("seq") for i in self.data["items"] if i.get("room") == room["id"])}:
            d["seq"] = self.next_seq(room["id"])
        d["photos"] = [p for p in d.get("photos") or [] if isinstance(p, str) and clean.photo_exists(p)]
        if area == "consumiveis":
            d["cat"] = d["cat"] if d.get("cat") in self.cons_cat_map() else settings.CONS_OUTROS  # a categoria apagada depois
            usado = self.home_rooms(d.pop("usedIn", None))
            d.update({"usedIn": usado} if usado else {})
        elif d.get("cat") not in self.cat_map():
            d["cat"] = "outros"
        self.data["items"].append(d)
        return room

    def _volta_comodo(self, d: dict) -> dict:
        ids = {r["id"] for r in self.data["rooms"]}
        if d["id"] in ids:
            d["id"] = self._id_comodo(d["name"], ids)
        d["code"] = self._unique_code(str(d.get("code") or d["name"]))
        d["photos"] = [p for p in d.get("photos") or [] if isinstance(p, dict) and clean.photo_exists(p.get("file") or "")]
        if d.get("cover", 0) >= max(1, len(d["photos"])):
            d["cover"] = 0
        d["order"] = d.get("order", 0) - 0.5  # entre os que estavam ao lado dele
        self.data["rooms"].append(d)
        self._normalize_order()
        return d

    def _sem_comodo(self) -> dict:
        """O cômodo de quem volta e não tem mais o dele: criado na primeira vez."""
        return next((r for r in self.data["rooms"] if not r.get("kind") and text.fold(r.get("name") or "") == "sem comodo"), None) or self._novo_comodo("Sem cômodo", "SEM")
