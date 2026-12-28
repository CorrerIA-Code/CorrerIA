"""Arquivar, substituir, e os amados e odiados."""
import secrets

from data import clean
from helpers import dates, text
import settings


class Gostos:
    # dizer que a que tinha nunca mais vai ser comprada": o antigo vai para os arquivados (fora da lista, do Agora, dos outros
    # apps; o parecer fica guardado) e pode voltar a ser usado, substituindo outro.
    def _cons_item(self, iid) -> dict:
        it = self.item(iid)
        if not it:
            raise settings.ApiError(404, "Este item não existe mais. Atualize a página.")
        if not self.is_cons(it["room"]):
            raise settings.ApiError(400, f"{it.get('name')} não é um consumível: só os consumíveis vão para os arquivados.")
        return it

    def _mexeu(self, it, user, ts):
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
            self._mexeu(it, user, ts)
            self.save()
            return it

    def set_gosto(self, iid: str, body: dict, user) -> dict:
        """O Amei ou o Odiei de um consumível (em uso ou arquivado): body {gosto: "amei", "odiei" ou "" (tira),
        porque?}. Sem porque, o de antes fica quando o gosto é o mesmo. at e by (o Desfazer) voltam como eram."""
        with self.lock:
            it = self._cons_item(iid)
            v = body.get("gosto")
            ts = dates.now_iso()
            if v in (None, "", False):
                it.pop("gosto", None)
            elif v not in clean.GOSTOS:
                raise settings.ApiError(400, 'gosto vale "amei", "odiei" ou "" (tira).')
            else:
                antes = clean.clean_gosto(it.get("gosto")) or {}
                por = clean.text(body["porque"], clean.MAX_PORQUE, "por quê") if "porque" in body else antes.get("por", "") if antes.get("v") == v else ""
                g = {"v": v, "at": antes["at"] if antes.get("v") == v and antes.get("at") else ts}
                if por:
                    g["por"] = " ".join(por.split())
                quem = (antes.get("by") or user) if antes.get("v") == v else user  # quem marcou primeiro
                if quem:
                    g["by"] = str(quem)[:40]
                for k in ("at", "by"):  # o Desfazer
                    if isinstance(body.get(k), str) and body[k].strip():
                        g[k] = body[k].strip()[:40]
                it["gosto"] = g
            self._mexeu(it, user, ts)
            self.save()
            return it

    # -- 1.178.0: as marcas e os produtos odiados (Mais › Amados e odiados › Odiados); E os amados de fora do inventário
    def odiados(self) -> list:
        return clean.clean_odiados(self.data.get("odiados"))

    def amados(self) -> list:
        return clean.clean_odiados(self.data.get("amados"))

    @staticmethod
    def _cabe_odiado(lista: list, chave: str):
        if len(lista) >= clean.MAX_ODIADOS:
            raise settings.ApiError(409, f"Já são {clean.MAX_ODIADOS} marcas e produtos {chave}: tire algum antes.")

    def add_odiado(self, body: dict, user, chave="odiados") -> dict:
        """body {tipo: marca ou produto, nome, porque?; id, at e by no Desfazer}. O mesmo tipo e nome (sem acento nem
        maiúscula) não repete: o porquê novo, se veio, troca o de antes. Devolve o odiado. chave "amados": a lista dos amados."""
        if not isinstance(body, dict) or body.get("tipo") not in clean.TIPOS_ODIADO:
            raise settings.ApiError(400, 'tipo vale "marca" ou "produto".')
        nome = " ".join(clean.text(body.get("nome"), clean.MAX_NOME_ODIADO, "nome", required=True).split())
        por = " ".join(clean.text(body.get("porque"), clean.MAX_PORQUE, "por quê").split()) if "porque" in body else None
        with self.lock:
            lista = clean.clean_odiados(self.data.get(chave))
            o = next((x for x in lista if x["tipo"] == body["tipo"] and text.fold(x["nome"]) == text.fold(nome)), None)
            if o is None:
                self._cabe_odiado(lista, chave)
                oid = str(body.get("id") or "")
                if not clean.ID_ODIADO.fullmatch(oid) or any(x["id"] == oid for x in lista):
                    oid = f"{'am' if chave == 'amados' else 'od'}-{secrets.token_hex(4)}"
                o = {"id": oid, "tipo": body["tipo"], "nome": nome, "at": dates.now_iso()}
                if user:
                    o["by"] = str(user)[:40]
                for k in ("at", "by"):  # o Desfazer
                    if isinstance(body.get(k), str) and body[k].strip():
                        o[k] = body[k].strip()[:40]
                lista.append(o)
            if por is not None:
                if por:
                    o["por"] = por
                else:
                    o.pop("por", None)
            self.data[chave] = lista
            self.save()
            return dict(o)

    def edit_odiado(self, oid: str, body: dict, chave="odiados") -> dict:
        """
        o lápis de Mais › Gostos. body {lista: "amados" ou "odiados", tipo, nome, porque}; o que não veio fica. É o mesmo
        registro: o id, o quando e o quem (o «pelo EconomIA») não mudam, e com a outra lista ele passa para ela. Um nome que já
        está lá (o mesmo tipo, sem acento nem maiúscula) é recusado: nem dois iguais, nem o porquê do outro perdido."""
        if not isinstance(body, dict):
            raise settings.ApiError(400, "Mande {nome, tipo, porque, lista}.")
        para = body.get("lista") or chave
        if para not in clean.GOSTO_LISTA.values():
            raise settings.ApiError(400, 'lista vale "amados" ou "odiados".')
        with self.lock:
            lista = clean.clean_odiados(self.data.get(chave))
            o = next((x for x in lista if x["id"] == oid), None)
            if o is None:
                raise settings.ApiError(404, f"Esta marca ou produto não está mais nos {chave}.")
            tipo = body.get("tipo") or o["tipo"]
            if tipo not in clean.TIPOS_ODIADO:
                raise settings.ApiError(400, 'tipo vale "marca" ou "produto".')
            nome = " ".join(clean.text(body.get("nome"), clean.MAX_NOME_ODIADO, "nome", required=True).split()) if "nome" in body else o["nome"]
            por = " ".join(clean.text(body.get("porque"), clean.MAX_PORQUE, "por quê").split()) if "porque" in body else o.get("por", "")
            la = [x for x in (lista if para == chave else clean.clean_odiados(self.data.get(para))) if x is not o]
            igual = next((x["nome"] for x in la if x["tipo"] == tipo and text.fold(x["nome"]) == text.fold(nome)), None)
            if igual:
                raise settings.ApiError(409, f"{igual} já está nos {para}.")
            novo = {k: v for k, v in o.items() if k != "por"} | {"tipo": tipo, "nome": nome} | ({"por": por} if por else {})
            if para == chave:
                self.data[chave] = [novo if x is o else x for x in lista]
            else:
                self._cabe_odiado(la, para)
                if any(x["id"] == oid for x in la):
                    novo["id"] = f"{para[:2]}-{secrets.token_hex(4)}"
                self.data[para] = [*la, novo]
                self.data[chave] = [x for x in lista if x is not o]
                if not self.data[chave]:
                    self.data.pop(chave)
            self.save()
            return dict(novo)

    def remove_odiado(self, oid: str, chave="odiados") -> dict:
        with self.lock:
            lista = clean.clean_odiados(self.data.get(chave))
            o = next((x for x in lista if x["id"] == oid), None)
            if o is None:
                raise settings.ApiError(404, f"Esta marca ou produto não está mais nos {chave}.")
            self.data[chave] = [x for x in lista if x is not o]
            if not self.data[chave]:
                self.data.pop(chave, None)
            self.save()
            return o

    def gosto_de_fora(self, body: dict, user) -> dict:
        """O Amar e o Odiar do Escolher a marca do EconomIA (POST /api/integracao/gostos): body {nome, tipo: produto
        (de início) ou marca, gosto: "amei", "odiei" ou "" (tira), porque?, at?, by? (o Desfazer)}. Um consumível daqui com
        esse nome (sem acento nem maiúscula; o em uso primeiro) recebe o Amei ou o Odiei dele (set_gosto); senão, a marca ou
        o produto vai para os amados ou os odiados (add_odiado), e sai da outra lista. O mesmo gosto de novo não muda nada.
        Devolve {nome, tipo, gosto, antes: {gosto, porque?, at?, by?}, mudou}."""
        if not isinstance(body, dict):
            raise settings.ApiError(400, "Mande {nome, gosto}.")
        tipo = body.get("tipo") or "produto"
        if tipo not in clean.TIPOS_ODIADO:
            raise settings.ApiError(400, 'tipo vale "marca" ou "produto".')
        v = body.get("gosto")
        if v not in ("amei", "odiei", ""):
            raise settings.ApiError(400, 'gosto vale "amei", "odiei" ou "" (tira).')
        nome = " ".join(clean.text(body.get("nome"), clean.MAX_NOME_ODIADO, "nome", required=True).split())
        volta = {k: body[k] for k in ("porque", "at", "by") if isinstance(body.get(k), str)}
        with self.lock:
            room = self.consumiveis_room()
            achados = clean.pelo_nome([i for i in self.data["items"] if room and i.get("room") == room["id"]], nome)
            it = next((i for i in achados if not i.get("archived")), achados[0] if achados else None)
            nas = {g: next((x for x in clean.clean_odiados(self.data.get(ch)) if x["tipo"] == tipo and text.fold(x["nome"]) == text.fold(nome)), None)
                   for g, ch in clean.GOSTO_LISTA.items()}
            g0 = clean.clean_gosto(it.get("gosto")) if it else None
            if g0:
                antes = {"gosto": g0["v"], **{k2: g0[k1] for k1, k2 in (("por", "porque"), ("at", "at"), ("by", "by")) if g0.get(k1)}}
            else:
                o = nas["amei"] or nas["odiei"]
                antes = {"gosto": "amei" if nas["amei"] else "odiei", **{k2: o[k1] for k1, k2 in (("por", "porque"), ("at", "at"), ("by", "by")) if o.get(k1)}} if o else {"gosto": ""}
            soltos = [g for g, o in nas.items() if o and (it is not None or g != v)]  # o que fica na lista errada (ou repetido no consumível)
            mudou = antes["gosto"] != v or bool(soltos) or ("porque" in volta and volta["porque"] != antes.get("porque", ""))
            if not mudou:
                return {"nome": nome, "tipo": tipo, "gosto": v, "antes": antes, "mudou": False}
            for g in soltos:
                self.remove_odiado(nas[g]["id"], clean.GOSTO_LISTA[g])
            if it is not None and (v or g0):
                self.set_gosto(it["id"], {"gosto": v, **volta}, user)
            elif v:
                self.add_odiado({"tipo": tipo, "nome": nome, **volta}, user, clean.GOSTO_LISTA[v])
            return {"nome": nome, "tipo": tipo, "gosto": v, "antes": antes, "mudou": True}

    def substitute(self, old_id: str, body: dict, user) -> dict:
        """Substituir um consumível em uso: body {id} (outro consumível; um arquivado volta a ser usado) ou {name, details?, cat?, photos?, source?}
        (um novo, com a categoria e os cômodos onde se usa do antigo); dur? (dias; sem ela, o novo fica com a do antigo e o que já existia, com a
        dele). O que entra no lugar conta a duração de hoje (foi comprado agora; E perde a validade e o lote da embalagem antiga, como no Comprei
        hoje); o antigo vai para os arquivados, com o replacedBy. Devolve {antigo, novo, criado, reativado}."""
        text.cat_pedida(body)
        with self.lock:
            old = self._cons_item(old_id)
            if old.get("archived"):
                raise settings.ApiError(409, f"{old.get('name')} já está nos arquivados.")
            dur = clean.clean_dur(body.get("dur")) if body.get("dur") not in (None, "", 0) else 0
            if body.get("dur") not in (None, "", 0) and not dur:
                raise settings.ApiError(400, "Duração estimada: de 1 a 3650 dias.")
            ts = dates.now_iso()
            criado = reativado = False
            if str(body.get("id") or ""):
                new = self._cons_item(str(body["id"]))
                if new is old:
                    raise settings.ApiError(400, "Escolha outro consumível para entrar no lugar.")
                reativado = bool(new.get("archived"))
                new.pop("archived", None), new.pop("replacedBy", None)
                if dur:
                    new["dur"] = dur
                if clean.clean_dur(new.get("dur")):
                    new["durAt"] = ts
                self._embalagem(dict(new), {"_comprado": True}, new)
                self._mexeu(new, user, ts)
            else:
                cat = body.get("cat") if body.get("cat") in self.cons_cat_map() else old.get("cat")
                new = self.build_item({"room": old["room"], "name": body.get("name"), "details": body.get("details"), "cat": cat,
                                       "dur": dur or old.get("dur"), "usedIn": old.get("usedIn") or [], "photos": body.get("photos") or [],
                                       "photoSrc": body.get("photoSrc"), "source": body.get("source") or "manual"}, user)
                self.data["items"].append(new)
                criado = True
            old["archived"], old["replacedBy"] = ts, new["id"]
            self._mexeu(old, user, ts)
            self.save()
            return {"antigo": old, "novo": new, "criado": criado, "reativado": reativado}
