"""As categorias dos itens e dos consumíveis."""
import re

from data import clean
from helpers import dates, text_inventaria as text
from shared.text_sizes import NAME
import settings


class Categories:
    def cats(self) -> list[dict]:
        cs = clean.clean_cats(self.data.get("cats")) or clean.default_cats()
        if not any(c["id"] == "eletronicos" for c in cs):  # a das novidades sempre existe (uma lista antiga pode não ter)
            cs.insert(0, {"id": "eletronicos", "name": settings.CATS["eletronicos"]})
        # Utilidades também sempre existe (os Recursos dos equipamentos), antes de Outros
        if not any(c["id"] == "utilidades" for c in cs):
            cs.insert(next((i for i, c in enumerate(cs) if c["id"] in ("imoveis", "veiculos", "outros")), len(cs)), {"id": "utilidades", "name": settings.CATS["utilidades"]})
        return clean.with_colors(cs)

    def cat_map(self) -> dict:
        return {c["id"]: c["name"] for c in self.cats()}

    def cat_colors(self) -> dict:
        """{id: #rrggbb}: a cor de cada categoria da casa (para os gráficos do relatório)."""
        return {c["id"]: settings.HEX_COLORS.get(c.get("cor"), settings.HEX_COLORS["grafite"]) for c in self.cats()}

    # -- as categorias dos consumíveis, à parte (a lista padrão até alguém editar)
    def cons_cats(self) -> list[dict]:
        return clean.clean_cons_cats(self.data.get("consCats")) or clean.with_colors([{"id": k, "name": v} for k, v in settings.CONS_CATS.items()])

    def cons_cat_map(self) -> dict:
        return {c["id"]: c["name"] for c in self.cons_cats()}

    def is_cons(self, rid) -> bool:
        room = self.room(rid)
        return bool(room and room.get("kind") == "consumiveis")

    def cat_of(self, it: dict) -> str:
        """O nome da categoria do item: a dos consumíveis para um consumível (o que ainda tem uma da casa: Outros)."""
        if self.is_cons(it.get("room")):
            cm = self.cons_cat_map()
            return cm.get(it.get("cat") or "") or cm.get(settings.CONS_OTHERS, "Outros")
        cm = self.cat_map()
        return cm.get(it.get("cat") or "outros") or cm.get("outros", "Outros")

    def _cat_name(self, body: dict, skip: str = "", cons: bool = False) -> str:
        name = " ".join(clean.text(body.get("name"), NAME, "nome da categoria", required=True).split())
        if any(text.fold(c["name"]) == text.fold(name) and c["id"] != skip for c in (self.cons_cats() if cons else self.cats())):
            raise settings.ApiError(400, f"Já existe a categoria {name}.")
        return name

    @staticmethod
    def _color(body: dict) -> str | None:
        """A cor pedida (uma das 12 da paleta), ou None sem cor no pedido."""
        if body.get("cor") in (None, ""):
            return None
        if body["cor"] not in settings.COLORS:
            raise settings.ApiError(400, "Escolha uma cor da paleta.")
        return body["cor"]

    def create_cat(self, body: dict) -> dict:
        color = self._color(body)
        with self.lock:
            if body.get("kind") == "consumiveis":
                name = self._cat_name(body, cons=True)
                cats = self.cons_cats()
                base = "c-" + (re.sub(r"[^a-z0-9]+", "-", text.fold(name)).strip("-")[:34] or "categoria")
                cid, n = base, 2
                while any(c["id"] == cid for c in cats):
                    cid, n = f"{base}-{n}", n + 1
                cat = {"id": cid, "name": name, **({"cor": color} if color else {})}
                cats.insert(next((i for i, c in enumerate(cats) if c["id"] == settings.CONS_OTHERS), len(cats)), cat)
                self.data["consCats"] = clean.with_colors(cats)
                self.save()
                return cat
            name = self._cat_name(body)
            cats = self.cats()
            base = re.sub(r"[^a-z0-9]+", "-", text.fold(name)).strip("-")[:36] or "categoria"
            cid, n = base, 2
            while any(c["id"] == cid for c in cats):
                cid, n = f"{base}-{n}", n + 1
            cat = {"id": cid, "name": name, **({"cor": color} if color else {})}
            cats.insert(next((i for i, c in enumerate(cats) if c["id"] == "outros"), len(cats)), cat)  # Outros fica no fim
            self.data["cats"] = clean.with_colors(cats)
            self.save()
            return cat

    def update_cat(self, cid: str, body: dict) -> dict:
        """Muda o nome (name), a cor (cor) e/ou quantos anos dura um item dela (anos; None: o de sempre). Numa categoria fixa, tudo menos o nome."""
        color = self._color(body)
        if body.get("anos") is not None and not clean.anos_ok(body["anos"]):
            raise settings.ApiError(400, f"Escreva de 1 a {settings.ANOS_MAX} anos.")
        with self.lock:
            cons = cid.startswith("c-") and cid in self.cons_cat_map()
            cats = self.cons_cats() if cons else self.cats()
            cat = next((c for c in cats if c["id"] == cid), None)
            if not cat:
                raise settings.ApiError(404, "Esta categoria não existe mais.")
            if "anos" in body and (cons or cid == "imoveis"):
                raise settings.ApiError(400, "Só as categorias de itens da casa e de veículos têm anos de duração.")
            if "name" in body or not color and "anos" not in body:
                name = self._cat_name(body, skip=cid, cons=cons)
                if name != cat["name"] and cid in settings.FIXED_CATS:
                    raise settings.ApiError(400, f"{settings.CATS[cid]} é uma categoria fixa das novidades e dos recursos. Não dá para renomear.")
                cat["name"] = name
            if color:
                cat["cor"] = color
            if "anos" in body:
                cat.pop("anos", None)
                if body["anos"] is not None:
                    cat["anos"] = body["anos"]
            self.data["consCats" if cons else "cats"] = cats
            self.save()
            return cat

    def delete_cat(self, cid: str) -> int:
        """Exclui a categoria; os itens dela vão para Outros. Devolve quantos itens mudaram."""
        with self.lock:
            if cid in ("outros", settings.CONS_OTHERS):
                raise settings.ApiError(400, "A categoria Outros não pode ser apagada.")
            if cid.startswith("c-") and cid in self.cons_cat_map():  # dos consumíveis: os dela vão para Outros (dos consumíveis)
                moved, t = 0, dates.now_iso()
                for it in self.data["items"]:
                    if it.get("cat") == cid:
                        it["cat"], it["updatedAt"] = settings.CONS_OTHERS, t
                        moved += 1
                self.data["consCats"] = [c for c in self.cons_cats() if c["id"] != cid]
                self.save()
                return moved
            if cid in settings.FIXED_CATS:
                raise settings.ApiError(400, f"{settings.CATS[cid]} é uma categoria fixa das novidades e dos recursos. Não dá para apagar.")
            cats = self.cats()
            if not any(c["id"] == cid for c in cats):
                raise settings.ApiError(404, "Esta categoria não existe mais.")
            moved, t = 0, dates.now_iso()
            for it in self.data["items"]:
                if it.get("cat") == cid:
                    it["cat"], it["updatedAt"] = "outros", t
                    moved += 1
            self.data["cats"] = [c for c in cats if c["id"] != cid]
            self.save()
            return moved
