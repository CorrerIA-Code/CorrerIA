"""Arquivar, substituir, e os amados e odiados."""
import secrets

from data import clean
from helpers import dates, text_inventaria as text
import settings


class Tastes:
    # Substituir um consumível por outro: o antigo vai para os arquivados (fora da lista, do Agora e dos outros apps; o parecer fica
    # guardado) e pode voltar a ser usado, substituindo outro.
    def _cons_item(self, iid) -> dict:
        it = self.item(iid)
        if not it:
            raise settings.ApiError(404, "Este item não existe mais. Atualize a página.")
        if not self.is_cons(it["room"]):
            raise settings.ApiError(400, f"{it.get('name')} não é um consumível: só os consumíveis vão para os arquivados.")
        return it

    def _did_touch(self, it, user, ts):
        it["updatedAt"] = ts
        if user:
            it["updatedBy"] = user

    def archive_item(self, iid: str, on: bool, user) -> dict:
        """Arquivar (on) ou voltar a usar um consumível. Voltar tira também o substituído por."""
        with self.lock:
            it = self._cons_item(iid)
            ts = dates.now_iso()
            if on and not it.get("archived"):
                it["archived"] = ts
            elif not on:
                it.pop("archived", None), it.pop("replacedBy", None)
            self._did_touch(it, user, ts)
            self.save()
            return it

    def set_taste(self, iid: str, body: dict, user) -> dict:
        """O Amei ou o Odiei de um consumível (em uso ou arquivado): body {gosto: "amei", "odiei" ou "" (tira),
        porque?}. Sem porque, o de antes fica quando o gosto é o mesmo. at e by (o Desfazer) voltam como eram."""
        with self.lock:
            it = self._cons_item(iid)
            v = body.get("gosto")
            ts = dates.now_iso()
            if v in (None, "", False):
                it.pop("gosto", None)
            elif v not in clean.TASTES:
                raise settings.ApiError(400, 'gosto vale "amei", "odiei" ou "" (tira).')
            else:
                before = clean.clean_taste(it.get("gosto")) or {}
                by = clean.text(body["porque"], clean.MAX_WHY, "por quê") if "porque" in body else before.get("por", "") if before.get("v") == v else ""
                g = {"v": v, "at": before["at"] if before.get("v") == v and before.get("at") else ts}
                if by:
                    g["por"] = " ".join(by.split())
                who = (before.get("by") or user) if before.get("v") == v else user  # quem marcou primeiro
                if who:
                    g["by"] = str(who)[:40]
                for k in ("at", "by"):  # o Desfazer
                    if isinstance(body.get(k), str) and body[k].strip():
                        g[k] = body[k].strip()[:40]
                it["gosto"] = g
            self._did_touch(it, user, ts)
            self.save()
            return it

    # -- as marcas e os produtos odiados (Mais › Amados e odiados › Odiados); E os amados de fora do inventário
    def disliked(self) -> list:
        return clean.clean_disliked_ones(self.data.get("odiados"))

    def loved(self) -> list:
        return clean.clean_disliked_ones(self.data.get("amados"))

    @staticmethod
    def _fits_disliked(item_list: list, key: str):
        if len(item_list) >= clean.MAX_DISLIKED:
            raise settings.ApiError(409, f"Já são {clean.MAX_DISLIKED} marcas e produtos {key}: tire algum antes.")

    def add_disliked(self, body: dict, user, key="odiados") -> dict:
        """body {tipo: marca ou produto, nome, porque?; id, at e by no Desfazer}. O mesmo tipo e nome (sem acento nem maiúscula) não repete:
        o porquê novo, se veio, troca o de antes. chave "amados": a lista dos amados."""
        if not isinstance(body, dict) or body.get("tipo") not in clean.DISLIKED_KINDS:
            raise settings.ApiError(400, 'tipo vale "marca" ou "produto".')
        name = " ".join(clean.text(body.get("nome"), clean.MAX_DISLIKED_NAME, "nome", required=True).split())
        by = " ".join(clean.text(body.get("porque"), clean.MAX_WHY, "por quê").split()) if "porque" in body else None
        with self.lock:
            item_list = clean.clean_disliked_ones(self.data.get(key))
            o = next((x for x in item_list if x["tipo"] == body["tipo"] and text.fold(x["nome"]) == text.fold(name)), None)
            if o is None:
                self._fits_disliked(item_list, key)
                oid = str(body.get("id") or "")
                if not clean.ID_DISLIKED.fullmatch(oid) or any(x["id"] == oid for x in item_list):
                    oid = f"{'am' if key == 'amados' else 'od'}-{secrets.token_hex(4)}"
                o = {"id": oid, "tipo": body["tipo"], "nome": name, "at": dates.now_iso()}
                if user:
                    o["by"] = str(user)[:40]
                for k in ("at", "by"):  # o Desfazer
                    if isinstance(body.get(k), str) and body[k].strip():
                        o[k] = body[k].strip()[:40]
                item_list.append(o)
            if by is not None:
                if by:
                    o["por"] = by
                else:
                    o.pop("por", None)
            self.data[key] = item_list
            self.save()
            return dict(o)

    def edit_disliked(self, oid: str, body: dict, key="odiados") -> dict:
        """O lápis de Mais › Gostos. body {lista: "amados" ou "odiados", tipo, nome, porque}; o que não veio fica. É o mesmo registro: o id,
        o quando e o quem (o «pelo EconomIA») não mudam, e com a outra lista ele passa para ela. Um nome que já está lá é recusado: nem
        dois iguais, nem o porquê do outro perdido."""
        if not isinstance(body, dict):
            raise settings.ApiError(400, "Mande {nome, tipo, porque, lista}.")
        to = body.get("lista") or key
        if to not in clean.TASTE_LIST.values():
            raise settings.ApiError(400, 'lista vale "amados" ou "odiados".')
        with self.lock:
            item_list = clean.clean_disliked_ones(self.data.get(key))
            o = next((x for x in item_list if x["id"] == oid), None)
            if o is None:
                raise settings.ApiError(404, f"Esta marca ou produto não está mais nos {key}.")
            kind = body.get("tipo") or o["tipo"]
            if kind not in clean.DISLIKED_KINDS:
                raise settings.ApiError(400, 'tipo vale "marca" ou "produto".')
            name = " ".join(clean.text(body.get("nome"), clean.MAX_DISLIKED_NAME, "nome", required=True).split()) if "nome" in body else o["nome"]
            by = " ".join(clean.text(body.get("porque"), clean.MAX_WHY, "por quê").split()) if "porque" in body else o.get("por", "")
            la = [x for x in (item_list if to == key else clean.clean_disliked_ones(self.data.get(to))) if x is not o]
            is_equal = next((x["nome"] for x in la if x["tipo"] == kind and text.fold(x["nome"]) == text.fold(name)), None)
            if is_equal:
                raise settings.ApiError(409, f"{is_equal} já está nos {to}.")
            new_item = {k: v for k, v in o.items() if k != "por"} | {"tipo": kind, "nome": name} | ({"por": by} if by else {})
            if to == key:
                self.data[key] = [new_item if x is o else x for x in item_list]
            else:
                self._fits_disliked(la, to)
                if any(x["id"] == oid for x in la):
                    new_item["id"] = f"{to[:2]}-{secrets.token_hex(4)}"
                self.data[to] = [*la, new_item]
                self.data[key] = [x for x in item_list if x is not o]
                if not self.data[key]:
                    self.data.pop(key)
            self.save()
            return dict(new_item)

    def remove_disliked(self, oid: str, key="odiados") -> dict:
        with self.lock:
            item_list = clean.clean_disliked_ones(self.data.get(key))
            o = next((x for x in item_list if x["id"] == oid), None)
            if o is None:
                raise settings.ApiError(404, f"Esta marca ou produto não está mais nos {key}.")
            self.data[key] = [x for x in item_list if x is not o]
            if not self.data[key]:
                self.data.pop(key, None)
            self.save()
            return o

    def outside_taste(self, body: dict, user) -> dict:
        """O Amar e o Odiar do Escolher a marca do EconomIA (POST /api/integracao/gostos): body {nome, tipo: produto (de início) ou marca,
        gosto: "amei", "odiei" ou "" (tira), porque?, at?, by? (o Desfazer)}. Um consumível daqui com esse nome (o em uso primeiro)
        recebe o gosto (set_taste); senão, a marca ou o produto vai para os amados ou os odiados e sai da outra lista. O mesmo gosto de
        novo não muda nada. Devolve {nome, tipo, gosto, antes: {gosto, porque?, at?, by?}, mudou}."""
        if not isinstance(body, dict):
            raise settings.ApiError(400, "Mande {nome, gosto}.")
        kind = body.get("tipo") or "produto"
        if kind not in clean.DISLIKED_KINDS:
            raise settings.ApiError(400, 'tipo vale "marca" ou "produto".')
        v = body.get("gosto")
        if v not in ("amei", "odiei", ""):
            raise settings.ApiError(400, 'gosto vale "amei", "odiei" ou "" (tira).')
        name = " ".join(clean.text(body.get("nome"), clean.MAX_DISLIKED_NAME, "nome", required=True).split())
        back = {k: body[k] for k in ("porque", "at", "by") if isinstance(body.get(k), str)}
        with self.lock:
            room = self.consumables_room()
            findings = clean.by_name([i for i in self.data["items"] if room and i.get("room") == room["id"]], name)
            it = next((i for i in findings if not i.get("archived")), findings[0] if findings else None)
            nas = {g: next((x for x in clean.clean_disliked_ones(self.data.get(ch)) if x["tipo"] == kind and text.fold(x["nome"]) == text.fold(name)), None)
                   for g, ch in clean.TASTE_LIST.items()}
            g0 = clean.clean_taste(it.get("gosto")) if it else None
            if g0:
                before = {"gosto": g0["v"], **{k2: g0[k1] for k1, k2 in (("por", "porque"), ("at", "at"), ("by", "by")) if g0.get(k1)}}
            else:
                o = nas["amei"] or nas["odiei"]
                before = {"gosto": "amei" if nas["amei"] else "odiei", **{k2: o[k1] for k1, k2 in (("por", "porque"), ("at", "at"), ("by", "by")) if o.get(k1)}} if o else {"gosto": ""}
            loose = [g for g, o in nas.items() if o and (it is not None or g != v)]  # o que fica na lista errada (ou repetido no consumível)
            changed = before["gosto"] != v or bool(loose) or ("porque" in back and back["porque"] != before.get("porque", ""))
            if not changed:
                return {"nome": name, "tipo": kind, "gosto": v, "antes": before, "mudou": False}
            for g in loose:
                self.remove_disliked(nas[g]["id"], clean.TASTE_LIST[g])
            if it is not None and (v or g0):
                self.set_taste(it["id"], {"gosto": v, **back}, user)
            elif v:
                self.add_disliked({"tipo": kind, "nome": name, **back}, user, clean.TASTE_LIST[v])
            return {"nome": name, "tipo": kind, "gosto": v, "antes": before, "mudou": True}

    def substitute(self, old_id: str, body: dict, user) -> dict:
        """Substituir um consumível em uso: body {id} (outro consumível; um arquivado volta a ser usado) ou {name, details?, cat?, photos?,
        source?} (um novo, com a categoria e os cômodos do antigo); dur? (dias; sem ela, o novo fica com a do antigo, e o que já existia,
        com a dele). O que entra no lugar conta a duração de hoje e perde a validade e o lote da embalagem antiga; o antigo vai para os
        arquivados, com o replacedBy. Devolve {antigo, novo, criado, reativado}."""
        text.requested_cat(body)
        with self.lock:
            old = self._cons_item(old_id)
            if old.get("archived"):
                raise settings.ApiError(409, f"{old.get('name')} já está nos arquivados.")
            dur = clean.clean_dur(body.get("dur")) if body.get("dur") not in (None, "", 0) else 0
            if body.get("dur") not in (None, "", 0) and not dur:
                raise settings.ApiError(400, "Duração estimada: de 1 a 3650 dias.")
            ts = dates.now_iso()
            created = reactivated = False
            if str(body.get("id") or ""):
                new = self._cons_item(str(body["id"]))
                if new is old:
                    raise settings.ApiError(400, "Escolha outro consumível para entrar no lugar.")
                reactivated = bool(new.get("archived"))
                new.pop("archived", None), new.pop("replacedBy", None)
                if dur:
                    new["dur"] = dur
                if clean.clean_dur(new.get("dur")):
                    new["durAt"] = ts
                self._packaging(dict(new), {"_comprado": True}, new)
                self._did_touch(new, user, ts)
            else:
                cat = body.get("cat") if body.get("cat") in self.cons_cat_map() else old.get("cat")
                new = self.build_item({"room": old["room"], "name": body.get("name"), "details": body.get("details"), "cat": cat,
                                       "dur": dur or old.get("dur"), "usedIn": old.get("usedIn") or [], "photos": body.get("photos") or [],
                                       "photoSrc": body.get("photoSrc"), "source": body.get("source") or "manual"}, user)
                self.data["items"].append(new)
                created = True
            old["archived"], old["replacedBy"] = ts, new["id"]
            self._did_touch(old, user, ts)
            self.save()
            return {"antigo": old, "novo": new, "criado": created, "reativado": reactivated}
