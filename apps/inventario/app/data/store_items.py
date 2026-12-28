"""Criar, mudar e apagar itens."""
import re
import secrets
from datetime import date, datetime

from integrations import aparelhos
from ai import busca
from services import cartao
from services import juntar
from services import luz
from services import pecas
from data import clean
from helpers import dates, text
from integrations import gerencia
from services import market_price, news, warranty
import settings


class Itens:
    def build_item(self, body: dict, user: str | None, restore=False) -> dict:
        text.cat_pedida(body)
        if not restore:  # o Desfazer volta o item como era
            body = dict(body)
            text.tirar_ids([body])
        room = self.room(body.get("room"))
        if not room:
            raise settings.ApiError(400, "Escolha um cômodo que exista.")
        ts = dates.now_iso()
        it = {
            "id": None, "room": room["id"], "seq": None,
            "zone": clean.text(body.get("zone"), 120, "zona"),
            "name": clean.text(body.get("name"), 200, "nome", required=True),
            "details": clean.text(body.get("details"), 4000, "detalhes"),
            "cat": body.get("cat") if body.get("cat") in self.cat_map() else "outros",
            "qty": clean.text(body.get("qty") or "1", 30, "quantidade") or "1",
            "value": text.parse_value(body.get("value")),
            "photos": clean.clean_photos(body.get("photos")),
            "checked": bool(body.get("checked")), "flag": clean.text(body.get("flag"), 200, "observação") or None,
            "approx": True, "source": clean.text(body.get("source") or "manual", 40, "origem"),
            "createdAt": ts, "updatedAt": ts, "valueAt": ts,
        }
        if room.get("kind") == "consumiveis":
            # Um consumível tem a categoria dos consumíveis e a duração estimada; sem quantidade e sem valor
            it["cat"] = body.get("cat") if body.get("cat") in self.cons_cat_map() else settings.CONS_OUTROS
            it["dur"] = clean.clean_dur(body.get("dur"))
            if it["dur"]:
                it["durAt"] = ts  # Desde quando a duração conta (o Dura até)
            if self.home_rooms(body.get("usedIn")):  # Onde se usa (Consumíveis por cômodo); Um ou vários, numa lista
                it["usedIn"] = self.home_rooms(body["usedIn"])
            val, lote = dates.validade_de(body) if restore else clean.clean_validade(body.get("validade")), clean.clean_lote(body.get("lote"))
            it.update({k: v for k, v in (("validade", val), ("lote", lote), ("valAt", ts if val or lote else "")) if v})  # IN-R46
            if not restore:
                it["qty"], it["value"] = "1", 0
        elif clean.clean_warranty(body.get("warranty")):  # A Garantia até (os itens da casa e os bens)
            it["warranty"] = clean.clean_warranty(body["warranty"])
        if room.get("kind") != "consumiveis" and clean.clean_arrived(body.get("arrived")):
            it["arrived"] = clean.clean_arrived(body["arrived"])
        if room.get("kind") != "consumiveis":  # A marca e o modelo (o Manual e recall); o manual guardado volta no Desfazer
            for k, campo in (("brand", "A marca"), ("model", "O modelo")):
                if clean.marca_modelo(body.get(k), campo):
                    it[k] = clean.marca_modelo(body[k], campo)
            if restore and clean.clean_manual(body.get("manual")):
                it["manual"] = clean.clean_manual(body["manual"])
            if aparelhos.clean_pilha(body.get("pilha")):  # IN-N02
                it["pilha"] = aparelhos.clean_pilha(body["pilha"])
            ha = self._livres(body.get("ha"), None, calado=restore)
            if ha:  # IN-N01: os aparelhos do Home Assistant (no Desfazer, os que ninguém ligou nesse meio tempo)
                it["ha"] = ha
            if self._medidor(body.get("medidor"), None, calado=restore):  # IN-S02
                it["medidor"] = self._medidor(body["medidor"], None, calado=restore)
            if pecas.clean(body.get("pecas")):  # IN-V02
                it["pecas"] = pecas.clean(body["pecas"])
        if room.get("kind") != "consumiveis" and clean.clean_sale(body.get("sale")):  # À venda (um consumível não)
            it["sale"] = clean.clean_sale(body["sale"], body["sale"] if restore else None)
        if room.get("kind") != "consumiveis":  # Um consumível se gasta, não se empresta
            self._empresta(it, body)
        if room.get("kind") != "consumiveis" and it["cat"] == "veiculos" and body.get("fipe"):  # A Tabela FIPE de um veículo
            it["fipe"], it["fipeYear"] = clean.clean_fipe(body["fipe"], body.get("fipeYear"))
        src = clean.clean_photo_src(body.get("photoSrc"), it["photos"])
        if src:
            it["photoSrc"] = src
        if user:
            it["createdBy"] = it["updatedBy"] = user
        want_id = body.get("id") if restore else None
        want_seq = body.get("seq") if restore else None
        if restore:
            for k in ("createdAt", "createdBy", "updatedAt", "updatedBy", "valueAt", "durAt", "approx", "checkedAt", "valAt"):  # Desfazer volta o item como era
                if body.get(k) is not None:
                    it[k] = body[k]
            if not body.get("valueAt"):
                it["valueAt"] = it["createdAt"]  # item de antes da data do valor: vale a de criação, como para os outros apps
            if room.get("kind") != "consumiveis" and clean.clean_anexos(body.get("anexos")):  # Os anexos voltam junto
                it["anexos"] = clean.clean_anexos(body["anexos"])
            if juntar.clean_joined(body.get("joined")):  # Quem o Juntar pôs nele
                it["joined"] = juntar.clean_joined(body["joined"])
            if room.get("kind") == "consumiveis" and juntar.clean_nomes(body.get("oldNames"), it["name"]):
                it["oldNames"] = juntar.clean_nomes(body["oldNames"], it["name"])
            if room.get("kind") == "consumiveis" and clean.clean_gosto(body.get("gosto")):  # O Amei ou o Odiei volta junto
                it["gosto"] = clean.clean_gosto(body["gosto"])
            if room.get("kind") == "consumiveis" and isinstance(body.get("archived"), str) and body["archived"]:
                it["archived"] = body["archived"][:40]
                if isinstance(body.get("replacedBy"), str) and settings.SAFE_ID.fullmatch(body["replacedBy"]):
                    it["replacedBy"] = body["replacedBy"]
        if room.get("kind") != "consumiveis" and body.get("card"):  # IN-P01: por último: a conta usa o dia da compra
            self._cartao(it, body["card"], livre=restore)
        seqs = {i.get("seq") for i in self.data["items"] if i["room"] == room["id"]}
        it["seq"] = want_seq if isinstance(want_seq, int) and want_seq > 0 and want_seq not in seqs else self.next_seq(room["id"])
        ids = {i["id"] for i in self.data["items"]}
        if isinstance(want_id, str) and settings.SAFE_ID.fullmatch(want_id) and want_id not in ids:
            it["id"] = want_id
        else:
            base = f"{room['code'].lower()}-{it['seq']:03d}"
            it["id"] = base if base not in ids else f"{base}-{secrets.token_hex(2)}"
        return it

    def _livres(self, ids, iid, calado=False) -> list:
        """IN-N01: os aparelhos do Home Assistant que este item pode ter. Cada um é de um item só: já em outro, 409 com o nome
        dele (calado, no Desfazer: fica com quem está)."""
        ha = aparelhos.clean_ha(ids)
        dono = {x: i for i in self.data["items"] if i["id"] != iid for x in i.get("ha") or []}
        if not calado and (outro := next((dono[x] for x in ha if x in dono), None)):
            raise settings.ApiError(409, f"Este aparelho já está associado a {outro.get('name') or 'outro item'}.")
        return [x for x in ha if x not in dono]

    def _medidor(self, v, iid, calado=False) -> str:
        """IN-S02: o medidor de luz deste item. Como o aparelho, um medidor é de um item só."""
        v = luz.clean_medidor(v)
        outro = next((i for i in self.data["items"] if v and i["id"] != iid and i.get("medidor") == v), None)
        if outro and not calado:
            raise settings.ApiError(409, f"Este medidor já é de {outro.get('name') or 'outro item'}.")
        return "" if outro else v

    def _empresta(self, it: dict, body: dict) -> None:
        """O Emprestado para do body no item: vazio, devolvido. Sem o desde, fica o que já valia para a mesma pessoa; outra, hoje."""
        if "lentTo" not in body and "lentAt" not in body:
            return
        antes = str(it.get("lentTo") or "")
        quem, dia = clean.clean_lent(body["lentTo"]) if "lentTo" in body else antes, clean.clean_lent_at(body.get("lentAt"))
        if not quem:
            it.pop("lentTo", None), it.pop("lentAt", None)
            return
        it["lentAt"] = dia or (it.get("lentAt") if text.fold(quem) == text.fold(antes) else "") or news.news_today().isoformat()
        it["lentTo"] = quem

    def _lembra_quem(self, it: dict) -> None:
        """Quem está com o item vira sugestão do campo, também depois de devolver (os últimos EMP_NOMES, o mais novo primeiro)."""
        if it.get("lentTo"):
            self.data["lentNames"] = clean.clean_lent_names([it["lentTo"], *clean.clean_lent_names(self.data.get("lentNames"))])

    def create_items(self, bodies: list[dict], user, restore=False, room_photo=None):
        with self.lock:
            created = []
            try:
                for b in bodies:
                    if not isinstance(b, dict):
                        raise settings.ApiError(400, "Item inválido.")
                    it = self.build_item(b, user, restore=restore)
                    self.data["items"].append(it)  # já na lista: o próximo do lote não repete o número
                    created.append(it)
                if room_photo:
                    self._add_room_photo(room_photo.get("room"), room_photo.get("file"), room_photo.get("label"))
            except Exception:
                for it in created:  # um item ruim (ou a foto do cômodo) desfaz o lote inteiro, também na memória
                    self.data["items"].remove(it)
                raise
            for it in created:
                self._lembra_quem(it)
            self.save()
            if restore:  # o Desfazer: não está mais nos Apagados
                self.apagados.voltou(created)
            return created

    def update_item(self, iid: str, body: dict, user) -> dict:
        with self.lock:
            it = self.item(iid)
            if not it:
                raise settings.ApiError(404, "Este item não existe mais. Atualize a página.")
            text.cat_pedida(body)
            body = dict(body)
            text.tirar_ids([body], antes=it)
            base = body.get("_base")
            if base and base != it.get("updatedAt"):
                raise settings.ApiError(409, "Este item foi alterado em outro aparelho. Confira a versão atual antes de salvar.", item=it)
            new = dict(it)
            if "room" in body and body["room"] != it["room"]:
                room = self.room(body["room"])
                if not room:
                    raise settings.ApiError(400, "Escolha um cômodo que exista.")
                new["room"] = room["id"]
                want = body.get("seq")  # Desfazer o Mover: volta com o número de antes, se ninguém o usa
                used = {i.get("seq") for i in self.data["items"] if i["room"] == room["id"]}
                new["seq"] = want if isinstance(want, int) and not isinstance(want, bool) and want > 0 and want not in used else self.next_seq(room["id"])
            if "zone" in body:
                new["zone"] = clean.text(body["zone"], 120, "zona")
            if "name" in body:
                new["name"] = clean.text(body["name"], 200, "nome", required=True)
            if "details" in body:
                new["details"] = clean.text(body["details"], 4000, "detalhes")
            cons = self.is_cons(new["room"])
            if cons and text.fold(new["name"]) != text.fold(it.get("name") or ""):  # O EconomIA conhece o consumível pelo nome
                # O nome que não durou um dia era um engano, já corrigido: o produto dele é outro
                sai = [] if dates.com_menos_de_um_dia(self.nome_desde.get(iid) or it.get("createdAt")) else [it.get("name")]
                new["oldNames"] = juntar.clean_nomes([*(it.get("oldNames") or []), *sai], new["name"])
                self.nome_desde[iid] = dates.now_iso()
            if "cat" in body:
                new["cat"] = body["cat"] if body["cat"] in self.cat_map() else "outros"
            if cons:  # A categoria dos consumíveis e a duração; a quantidade e o valor não mudam por aqui
                want = body["cat"] if "cat" in body else it.get("cat")
                new["cat"] = want if want in self.cons_cat_map() else settings.CONS_OUTROS
                if "usedIn" in body:  # O cômodo onde se usa; vazio ou desconhecido tira
                    if self.home_rooms(body["usedIn"]):
                        new["usedIn"] = self.home_rooms(body["usedIn"])
                    else:
                        new.pop("usedIn", None)
                if "dur" in body:
                    new["dur"] = clean.clean_dur(body["dur"])
                    if new["dur"] != clean.clean_dur(it.get("dur")):
                        new["durAt"] = dates.now_iso()  # A duração mudou: o Dura até conta de hoje
                if body.get("_comprado") is True and clean.clean_dur(new.get("dur")):
                    new["durAt"] = clean.anexo_dia(body.get("_em")) or dates.now_iso()  # Comprado de novo (o Comprei hoje do EconomIA): conta de hoje, com a mesma duração; Ou do dia da compra que chegou depois
                self._embalagem(it, body, new)
            elif new.get("cat") not in self.cat_map():  # saiu dos consumíveis: a categoria de lá não vale na casa
                new["cat"] = "outros"
            if not cons:  # Só um consumível fica nos arquivados; E só ele tem o Amei
                new.pop("archived", None), new.pop("replacedBy", None), new.pop("gosto", None)
                new.pop("validade", None), new.pop("lote", None), new.pop("valAt", None)  # E só ele tem a validade
            if "qty" in body and not cons:
                new["qty"] = clean.text(body["qty"] or "1", 30, "quantidade") or "1"
            if "value" in body and not cons:
                new["value"] = text.parse_value(body["value"])
                if new["value"] != it.get("value"):
                    new["valueAt"] = dates.now_iso()  # quando o valor mudou (o GerencIA deprecia a partir daqui)
            if "valueAt" in body and not cons:  # A data da compra (o Ler com a IA de um anexo): o valor é desse dia
                dia = clean.anexo_dia(body["valueAt"])
                if not dia or dia > news.news_today().isoformat():
                    raise settings.ApiError(400, "A data da compra: uma data até hoje, como 14/03/2026.")
                # O Desfazer devolve a de antes com a hora; a data da compra é a que fica à meia-noite (seguro.compra)
                new["valueAt"] = (clean.com_hora(body["valueAt"])
                                  or datetime.combine(date.fromisoformat(dia), datetime.min.time()).astimezone().isoformat(timespec="seconds"))
            if "photos" in body:
                new["photos"] = clean.clean_photos(body["photos"])
            if "photos" in body or "photoSrc" in body:
                src = clean.clean_photo_src(body.get("photoSrc", it.get("photoSrc")), new["photos"])
                if src:
                    new["photoSrc"] = src
                else:
                    new.pop("photoSrc", None)
            if "flag" in body:
                new["flag"] = clean.text(body["flag"], 200, "observação") or None
            if cons:  # Um consumível não vai à venda
                new.pop("sale", None)
            elif "sale" in body:
                venda = clean.clean_sale(body["sale"], it.get("sale"))
                if venda:
                    new["sale"] = venda
                else:
                    new.pop("sale", None)
            if cons:  # Um consumível não tem garantia
                new.pop("warranty", None)
            elif "warranty" in body and self.settings.get("garantia") is not False:  # Desligada, a data gravada fica
                if clean.clean_warranty(body["warranty"]):
                    new["warranty"] = clean.clean_warranty(body["warranty"])
                else:
                    new.pop("warranty", None)
            if cons:  # Nem o dia em que chegou
                new.pop("arrived", None)
            elif "arrived" in body and self.settings.get("garantia") is not False:
                new["arrived"] = clean.clean_arrived(body["arrived"])
                if not new["arrived"]:
                    new.pop("arrived")
            if cons:
                new.pop("card", None)
            else:
                self._cartao(new, body.get("card") if "card" in body and warranty.cartao_on() else None)
            if cons:
                new.pop("lentTo", None), new.pop("lentAt", None)
            else:
                self._empresta(new, body)
            if cons or "pilha" in body:  # Um consumível não tem pilha nem aparelho
                new.pop("pilha", None)
                if not cons and aparelhos.clean_pilha(body["pilha"]):
                    new["pilha"] = aparelhos.clean_pilha(body["pilha"])
            if cons or "ha" in body:
                new.pop("ha", None)
                if not cons and self._livres(body["ha"], iid):
                    new["ha"] = self._livres(body["ha"], iid)
            if cons or "medidor" in body:
                new.pop("medidor", None)
                if not cons and self._medidor(body["medidor"], iid):
                    new["medidor"] = self._medidor(body["medidor"], iid)
            if cons or "pecas" in body:  # Um consumível não usa peça: ele é a peça
                new.pop("pecas", None)
                if not cons and pecas.clean(body["pecas"]):
                    new["pecas"] = pecas.clean(body["pecas"])
            if cons:  # Um consumível não tem marca, modelo nem manual
                new.pop("brand", None), new.pop("model", None), new.pop("manual", None)
            else:
                for k, campo in (("brand", "A marca"), ("model", "O modelo")):
                    if k in body:
                        v = clean.marca_modelo(body[k], campo)
                        if v:
                            new[k] = v
                        else:
                            new.pop(k, None)
                if busca.chave_de(new.get("brand"), new.get("model")) != busca.chave_de(it.get("brand"), it.get("model")):
                    new.pop("manual", None)  # o manual guardado era da marca e do modelo de antes
            if cons or new.get("cat") != "veiculos":  # A Tabela FIPE é só de um veículo
                new.pop("fipe", None), new.pop("fipeYear", None)
            elif "fipe" in body:
                cod, ano = clean.clean_fipe(body["fipe"], body.get("fipeYear"))
                if cod:
                    new["fipe"], new["fipeYear"] = cod, ano
                else:
                    new.pop("fipe", None), new.pop("fipeYear", None)
            if "checked" in body:
                new["checked"] = bool(body["checked"])
                if new["checked"] and not it.get("checked"):
                    new["checkedAt"] = dates.now_iso()
                elif not new["checked"]:
                    new.pop("checkedAt", None)
            # Para os Consumíveis (ou de lá), o item perde o que não vale do outro lado (a categoria, a venda, a garantia, a marca, o emprestado, o
            # gosto): o Desfazer do Mover, logo depois, devolve o item como era
            lado, passou = self._lado, cons != self.is_cons(it["room"])
            if passou and lado and lado[:2] == (iid, base) and new["room"] == lado[2]["room"] and set(body) <= {"room", "zone", "seq", "_base"}:
                new, passou = {**lado[2], "seq": new["seq"], "zone": new.get("zone", "")}, False
            new["updatedAt"] = dates.now_iso()
            if user:
                new["updatedBy"] = user
            if passou:
                self._lado = (iid, new["updatedAt"], dict(it))
            if new["room"] != it["room"]:
                self._retire_seq(it)
            it.clear()
            it.update(new)
            if "lentTo" in body:
                self._lembra_quem(it)
            self.save()
            return it

    @staticmethod
    def _cartao(it, v=None, livre=False):
        """O Comprei no cartão no item (v; None deixa o que está, vazio tira) e até quando a garantia vai com a dele, de novo
        a cada mudança. livre: o Desfazer, com o que estava gravado."""
        try:
            c = it.get("card") or {} if v is None else cartao.limpa(v, None if livre else gerencia.gerencia_cartoes() or [], it.get("card"), news.news_today())
        except ValueError as e:
            raise settings.ApiError(400, str(e)) from None
        if not c:
            it.pop("card", None)
            return
        ate = cartao.ate(it.get("warranty"), c, market_price.conserto_dia(it))
        it["card"] = {**{k: x for k, x in c.items() if k != "ate"}, **({"ate": ate} if ate else {})}

    @staticmethod
    def _embalagem(it, body, new):
        """IN-R46: a validade e o lote são da embalagem. O comprado de novo (_comprado) tira os da antiga; os gravados
        do dia da compra em diante ficam (hoje ou, numa Nota fiscal, o _compra): a pessoa leu o código da nova e só depois tocou no
        Comprei hoje. A validade que já passou é sempre da antiga. valAt: quando a validade ou o lote mudou."""
        hoje = dates.now_iso()[:10]
        if body.get("_comprado") is True and (str(it.get("valAt") or "")[:10] < min(clean.anexo_dia(body.get("_compra")) or hoje, hoje) or "" < dates.validade_de(it) < hoje):
            new.update(validade="", lote="")
        new.update({k: limpa(body[k]) for k, limpa in (("validade", clean.clean_validade), ("lote", clean.clean_lote)) if k in body})
        if any((new.get(k) or "") != (it.get(k) or "") for k in ("validade", "lote")):
            new["valAt"] = dates.now_iso() if new.get("validade") or new.get("lote") else ""
        for k in ("validade", "lote", "valAt"):
            if not new.get(k):
                new.pop(k, None)

    def update_items(self, changes, user) -> list[dict]:
        """Vários itens de uma vez (Buscar › Selecionar: o cômodo, a categoria ou a zona, e o Desfazer): [{id, room?, seq?, zone?, cat?, usedIn? (só
        num consumível), sale?, warranty? (a Garantia até de vários bens; "" tira), durMais?, dur?, durAt?, validade?, lote?, valAt? (os seis, só
        num consumível: o _dur_lote), archived? (o Arquivar do Selecionar dos Consumíveis; false volta a usar; O dia de antes, com o replacedBy?,
        no Desfazer do Substituir)}], cada um com o que muda. Tudo ou nada, gravado uma vez. Em outro cômodo, o item ganha o próximo número de lá
        (ou o seq pedido, no Desfazer, se estiver livre), como no Mover."""
        if not isinstance(changes, list) or not changes:
            raise settings.ApiError(400, "Escolha os itens.")
        if len(changes) > 2000:
            raise settings.ApiError(400, "No máximo 2000 itens de uma vez.")
        with self.lock:
            cats, plan, seen = self.cat_map(), [], set()
            for ch in changes:
                if not isinstance(ch, dict):
                    raise settings.ApiError(400, "Item inválido.")
                it = self.item(ch.get("id"))
                if not it:
                    raise settings.ApiError(404, "Um dos itens não existe mais. Atualize a página.")
                if it["id"] in seen:
                    continue
                seen.add(it["id"])
                new = {}
                if "room" in ch and ch["room"] != it["room"]:
                    room = self.room(ch["room"])
                    if not room:
                        raise settings.ApiError(400, "Escolha um cômodo que exista.")
                    new["room"] = room["id"]
                if "cat" in ch:
                    text.cat_pedida(ch)
                    if ch["cat"] not in (self.cons_cat_map() if self.is_cons(new.get("room", it["room"])) else cats):
                        raise settings.ApiError(400, "Escolha uma categoria que exista.")
                    new["cat"] = ch["cat"]
                if "zone" in ch:
                    new["zone"] = clean.text(text.sem_ids(ch["zone"]), 120, "zona")
                if "usedIn" in ch and self.is_cons(new.get("room", it["room"])):  # O cômodo onde o consumível é usado ("" tira)
                    quer = [x for x in (ch["usedIn"] if isinstance(ch["usedIn"], list) else [ch["usedIn"]]) if x not in ("", None)]
                    if len(self.home_rooms(quer)) != len(set(map(str, quer))):
                        raise settings.ApiError(400, "Escolha um cômodo que exista.")
                    new["usedIn"] = self.home_rooms(quer)
                if "sale" in ch and not self.is_cons(new.get("room", it["room"])):  # Pôr ou tirar da venda
                    new["sale"] = clean.clean_sale(ch["sale"], it.get("sale"))
                if "warranty" in ch and not self.is_cons(new.get("room", it["room"])) and self.settings.get("garantia") is not False:  # o Alterar dos Bens: a Garantia até ("" tira); desligada, a data gravada fica
                    new["warranty"] = clean.clean_warranty(ch["warranty"])
                if self.is_cons(new.get("room", it["room"])):
                    self._dur_lote(it, ch, new)
                    if "archived" in ch and bool(ch["archived"]) != bool(it.get("archived")):  # Arquivar ou voltar a usar
                        new["archived"] = self._arquivado_em(ch) if ch["archived"] else ""
                        outro = self.item(ch.get("replacedBy")) if ch["archived"] else None
                        if outro:
                            new["replacedBy"] = outro["id"]
                plan.append((it, new, ch.get("seq")))
            t, out = dates.now_iso(), []
            for it, new, want in plan:
                if "room" in new:
                    used = {i.get("seq") for i in self.data["items"] if i["room"] == new["room"]}
                    seq = want if isinstance(want, int) and not isinstance(want, bool) and want > 0 and want not in used else self.next_seq(new["room"])
                    self._retire_seq(it)
                    it["room"], it["seq"] = new["room"], seq
                for k in ("cat", "zone", "dur"):
                    if k in new:
                        it[k] = new[k]
                if "durAt" in new:
                    if new["durAt"]:
                        it["durAt"] = new["durAt"]
                    else:
                        it.pop("durAt", None)  # o Desfazer de um consumível de antes: o Dura até volta a contar do cadastro
                if "usedIn" in new:
                    if new["usedIn"]:
                        it["usedIn"] = new["usedIn"]
                    else:
                        it.pop("usedIn", None)
                for k in ("validade", "lote", "valAt"):  # O Desfazer do Comprei hoje e do Substituir
                    if new.get(k):
                        it[k] = new[k]
                    elif k in new:
                        it.pop(k, None)
                if "sale" in new:
                    if new["sale"]:
                        it["sale"] = new["sale"]
                    else:
                        it.pop("sale", None)
                if "warranty" in new:
                    if new["warranty"]:
                        it["warranty"] = new["warranty"]
                    else:
                        it.pop("warranty", None)
                if "archived" in new:  # como o archive_item: voltar a usar tira também o substituído por
                    if new["archived"]:
                        it["archived"] = new["archived"]
                        if new.get("replacedBy"):
                            it["replacedBy"] = new["replacedBy"]
                    else:
                        it.pop("archived", None), it.pop("replacedBy", None)
                if self.is_cons(it["room"]):  # a revisão: como no update_item, um consumível não tem venda nem garantia
                    it.pop("sale", None), it.pop("warranty", None), it.pop("arrived", None), it.pop("lentTo", None), it.pop("lentAt", None)
                    it.pop("ha", None), it.pop("pilha", None), it.pop("medidor", None), it.pop("pecas", None)
                    it.pop("card", None)
                else:  # e só um consumível fica nos arquivados e tem a validade
                    it.pop("archived", None), it.pop("replacedBy", None)
                    it.pop("validade", None), it.pop("lote", None), it.pop("valAt", None)
                    self._cartao(it)
                # Mudou de lado (casa ou consumíveis): a categoria do outro lado não vale; vai para Outros
                if self.is_cons(it["room"]):
                    if it.get("cat") not in self.cons_cat_map() and "room" in new:
                        it["cat"] = settings.CONS_OUTROS
                elif it.get("cat") not in cats:
                    it["cat"] = "outros"
                if self.is_cons(it["room"]) or it.get("cat") != "veiculos":  # a Tabela FIPE é só de um veículo
                    it.pop("fipe", None), it.pop("fipeYear", None)
                if new:
                    it["updatedAt"] = t
                    if user:
                        it["updatedBy"] = user
                out.append(it)
            self.save()
            return out

    @staticmethod
    def _arquivado_em(ch) -> str:
        """O dia em que foi arquivado: o que veio (o Desfazer do Substituir devolve o de antes) ou agora (archived: true)."""
        dia = ch["archived"]
        return dia[:40] if isinstance(dia, str) and re.match(r"\d{4}-\d{2}-\d{2}", dia) else dates.now_iso()

    def _dur_lote(self, it, ch, new):
        """A duração de um consumível no update_items. `durMais` soma ou tira dias da duração de cada um, de 1 a 3650, e o Dura até anda junto (o
        durAt fica); sem duração, fica como está. `dur` grava a duração e, com `durAt` (o Desfazer), o dia de onde ela conta ("" volta ao do
        cadastro); sem `durAt`, a duração que mudou conta de hoje, como no update_item. `validade`, `lote` e `valAt`, os da embalagem de antes,
        também no Desfazer do Comprei hoje."""
        if "validade" in ch or "lote" in ch:
            new.update(validade=clean.clean_validade(ch.get("validade")), lote=clean.clean_lote(ch.get("lote")))
            new["valAt"] = (clean.text(ch.get("valAt"), 40, "valAt") or dates.now_iso()) if new["validade"] or new["lote"] else ""
        if "durMais" in ch:
            n = ch["durMais"]
            if isinstance(n, bool) or not isinstance(n, (int, float)) or n != int(n) or not -3650 <= n <= 3650:
                raise settings.ApiError(400, "durMais: um número inteiro de dias, de -3650 a 3650.")
            atual = clean.clean_dur(it.get("dur"))
            if atual and n:
                new["dur"] = min(3650, max(1, atual + int(n)))
        elif "dur" in ch:
            new["dur"] = clean.clean_dur(ch["dur"])
            if "durAt" in ch:
                quando = ch["durAt"]
                if quando in ("", None):
                    new["durAt"] = ""
                elif isinstance(quando, str) and re.match(r"\d{4}-\d{2}-\d{2}", quando):
                    new["durAt"] = quando[:40]
                else:
                    raise settings.ApiError(400, "durAt: a data de onde a duração conta, como 2026-11-28.")
            elif new["dur"] != clean.clean_dur(it.get("dur")):
                new["durAt"] = dates.now_iso()
