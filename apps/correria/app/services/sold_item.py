"""O que era de um item vendido no InventarIA e ficou nos outros apps. O InventarIA pede (POST /api/central/venda/ver, /encerrar e /voltar,
com a chave dele), e a pessoa escolhe lá o que parar: nada vem marcado, e tudo volta. Aqui só se usam as ferramentas que cada app já tem:

- CronologIA: a manutenção, a rotina e a conta com o item ou com o nome dele, que param em apagar_compromisso com este_e_proximos; e o
carro da lista dos quilômetros (tirar_carro). Voltam por trazer_de_volta e voltar_carro.
- GerencIA: o fixo com o nome dele, que para no mês que vem (encerrar_fixo) e volta por reabrir_fixo.
- ResolvIA: a tarefa aberta ligada ao item, que sai por apagar_tarefa e volta por trazer_de_volta.

Um app sem a ferramenta de voltar fica de fora: o que não dá para desfazer não se oferece."""
import json
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from integrations import apps as A

ROUTE_LIST = {"/api/central/venda/ver": "ver", "/api/central/venda/encerrar": "encerrar", "/api/central/venda/voltar": "voltar"}
MAX = 40          # quantos se mostram, e quantos se param de uma vez
TIME = 12        # cada pedido a um app, em segundos
DUE_DATE = 50        # o encerrar e o voltar inteiros: o que não deu tempo é dito, e não some
NAME = {"cronologia": "CronologIA", "gerencia": "GerencIA", "resolvia": "ResolvIA"}
# o que cada app precisa ter: (ferramenta, campo da entrada ou None)
NEEDS = {"cronologia": (("cadastros", None), ("apagar_compromisso", None), ("trazer_de_volta", None)),
           "gerencia": (("cadastros", None), ("encerrar_fixo", None), ("reabrir_fixo", None)),
           "resolvia": (("tarefas", "equipamento"), ("apagar_tarefa", None), ("trazer_de_volta", None))}
BLANKS = {"com", "sem", "para", "por", "dos", "das", "uma", "novo", "nova", "velho", "velha", "casa", "sala", "quarto", "cozinha", "preto", "preta",
          "branco", "branca", "prata", "cinza", "azul", "vermelho", "vermelha", "verde", "grande", "pequeno", "pequena"}
OF_CAR = {"seguro", "ipva", "licenciamento", "estacionamento", "garagem", "consorcio", "rastreador", "pedagio", "carro", "moto", "veiculo", "pneus"}
INSURANCE_OF = {"vida", "residencial", "casa", "saude", "viagem", "celular", "dental", "odontologico"}
RETURN = re.compile(r"Para desfazer: [a-z_]+, (?:id|carro) ([^\s,]{1,300}?)(?:, voltar_carro true)?\.(?:\s|$)")


def fold(s):
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in unicodedata.normalize("NFD", str(s or "").lower()) if not unicodedata.combining(c))).strip()


def words(s):
    """As que dizem que coisa é: três letras ou mais (ou um número junto de letras), fora as de ligação, os cômodos e as cores."""
    return [p for p in fold(s).split() if p not in BLANKS and (len(p) > 2 or re.search(r"[a-z]\d|\d[a-z]", p))]


def similar(name, text, equipment_list=(), car=False):
    """O texto é deste item? O que já diz de que itens é vale por isso; sem dizer, o nome; do carro, também o seguro e os impostos."""
    if equipment_list:
        return fold(name) in {fold(e) for e in equipment_list}
    dele, la = words(name), set(words(text))
    if dele and (dele[0] in la and len(dele[0]) > 3 or len(la & set(dele)) >= min(2, len(set(dele)))):
        return True
    return car and bool(la & OF_CAR) and not la & INSURANCE_OF


def _row(v, n=120):
    return " ".join(str(v or "").split())[:n]


def _dm(iso):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(iso or ""))
    return f"{m[3]}/{m[2]}/{m[1]}" if m else ""


def _brl(v):
    return f"R$ {float(v):,.2f}".replace(",", "x").replace(".", ",").replace("x", ".")


def next_month(today):
    return f"{today.year + today.month // 12:04d}-{today.month % 12 + 1:02d}"


class Sale:
    def __init__(self, apps, log, today=date.today, now=time.monotonic):
        self.apps, self.log, self.today, self.now = apps, log, today, now

    # ---------------------------------------------------------------- os apps
    def _app(self, which):
        """O app ligado e com o que é preciso, ou None (sem ele, ou de uma versão de antes)."""
        a = next((x for x in self.apps.item_list() if x.get("app") == which and x.get("ferramentas")), None)
        if not a:
            return None
        cache = 0 if isinstance(self.apps.kept(a), A.NoResponse) else 60
        has = {f["nome"]: f["entrada"].get("properties") or {} for f in self.apps.tools(a, cache)["ferramentas"]}
        return {**a, "tem": has} if all(n in has and (c is None or c in has[n]) for n, c in NEEDS[which]) else None

    def _use(self, a, name, args, maximum=None):
        return self.apps.use(a, name, args, None, "InventarIA", timeout=TIME, maximum=maximum)

    def _json(self, a, name, args):
        try:
            d = json.loads(self._use(a, name, args) or "{}")
        except ValueError:
            return {}
        return d if isinstance(d, dict) else {}

    # ---------------------------------------------------------------- o que ficou
    def _cronologia(self, a, p):
        d, out = self._json(a, "cadastros", {}), []
        for c in d.get("cadastrados") or []:
            if not isinstance(c, dict) or not c.get("id") or fold(c.get("tipo")).split(" ")[:1] not in (["manutencao"], ["rotina"], ["conta"]):
                continue
            of_car = p["carro"] and c.get("carro") and fold(c["carro"]) == fold(p["nome"])
            if of_car or not c.get("carro") and similar(p["nome"], c.get("nome"), c.get("equipamentos") or (), p["carro"]):
                when = " · ".join(x for x in (_row(c.get("tipo"), 40), _row(c.get("repete"), 60), f"próxima em {_dm(c['proxima'])}" if _dm(c.get("proxima")) else "") if x)
                out.append(self._item("cronologia", "evento", c["id"], c.get("nome"), when))
        if p["carro"] and "tirar_carro" in a["tem"].get("anotar_quilometros", {}):
            for name in p["carros"]:
                out.append(self._item("cronologia", "carro", name, name, "Carro na lista dos quilômetros"))
        return out

    def _gerencia(self, a, p):
        already, comes, out = self.today().strftime("%Y-%m"), next_month(self.today()), []
        for f in self._json(a, "cadastros", {}).get("fixos") or []:
            if not isinstance(f, dict) or not f.get("id") or f.get("tipo") == "receita" or str(f.get("desde") or "") > already or str(f.get("ate") or "9") < comes:
                continue
            if similar(p["nome"], f.get("descricao"), (), p["carro"]):
                each = {"mensal": "por mês", "anual": "por ano"}.get(f.get("repete"), f"a cada {f.get('cada')} meses")
                out.append(self._item("gerencia", "fixo", f["id"], f.get("descricao"), f"{_brl(f.get('valor') or 0)} {each} · fica até {already[5:]}/{already[:4]}"))
        return out

    def _resolvia(self, a, p):
        out = []
        for t in self._json(a, "tarefas", {"equipamento": p["id"], "situacao": "pendentes"}).get("tarefas") or []:
            if isinstance(t, dict) and t.get("id") and not t.get("cronologia"):  # a que vem do CronologIA para lá
                due_date = _dm(t.get("prazo"))
                out.append(self._item("resolvia", "tarefa", t["id"], t.get("texto"), f"Tarefa em {_row(t.get('lista'), 60)}" + (f" · até {due_date}" if due_date else "")))
        return out

    @staticmethod
    def _item(app, kind, iid, name, says):
        return {"id": f"{app}|{kind}|{iid}", "app": NAME[app], "tipo": kind, "nome": _row(name), "diz": says}

    @staticmethod
    def _request(c):
        iid, name = c.get("id"), _row(c.get("nome"))
        if not isinstance(iid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", iid) or not name:
            raise ValueError("Diga o item: o id e o nome.")
        cars = [_row(x, 60) for x in c.get("carros") or [] if isinstance(x, str) and x.strip()][:5] if isinstance(c.get("carros"), list) else []
        return {"id": iid, "nome": name, "carro": c.get("carro") is True, "carros": cars}

    def view(self, c):
        """{itens: [{id, app, tipo, nome, diz}], mudos: [os apps que não responderam]}."""
        p, items, muted_list = self._request(c), [], []

        def one(which):
            try:
                a = self._app(which)
                return getattr(self, "_" + which)(a, p) if a else []
            except (A.AppError, A.ToolError) as e:
                self.log(f"Vendido no InventarIA: o {NAME[which]} não disse o que é do item:", e)
                return None
        with ThreadPoolExecutor(len(NAME)) as ex:
            for which, r in zip(NAME, ex.map(one, NAME), strict=True):
                if r is None:
                    muted_list.append(NAME[which])
                else:
                    items += r
        return {"itens": items[:MAX], "mudos": muted_list}

    # ---------------------------------------------------------------- parar e voltar
    def _step(self, kind, iid, stop):
        """(app, ferramenta, argumentos) de parar ou de voltar um."""
        return {("evento", True): ("cronologia", "apagar_compromisso", {"id": iid, "escopo": "este_e_proximos"}),
                ("evento", False): ("cronologia", "trazer_de_volta", {"id": iid}),
                ("carro", True): ("cronologia", "anotar_quilometros", {"carro": iid, "tirar_carro": True}),
                ("carro", False): ("cronologia", "anotar_quilometros", {"carro": iid, "voltar_carro": True}),
                ("fixo", True): ("gerencia", "encerrar_fixo", {"id": iid, "a_partir": next_month(self.today())}),
                ("fixo", False): ("gerencia", "reabrir_fixo", {"id": iid}),
                ("tarefa", True): ("resolvia", "apagar_tarefa", {"id": iid}),
                ("tarefa", False): ("resolvia", "trazer_de_volta", {"id": iid})}[(kind, stop)]

    def _make(self, item_list, stop):
        """Cada um da lista ({tipo, id, nome}); devolve (os feitos com o texto da resposta, os que não deram com o porquê)."""
        end, done, failures = self.now() + DUE_DATE, [], []
        for x in item_list:
            app, tool, args = self._step(x["tipo"], x["id"], stop)
            error = ""
            if self.now() > end:
                error = "não deu tempo"
            else:
                try:
                    a = self._app(app)
                    if a:
                        done.append((x, self._use(a, tool, args, 4000)))
                        continue
                    error = f"o {NAME[app]} não está ligado ao CorrerIA"
                except A.NoResponse:
                    error = f"o {NAME[app]} não respondeu"
                except (A.AppError, A.ToolError) as e:
                    error = _row(e, 300)
            failures.append({"app": NAME[app], "nome": x["nome"], "erro": error})
        return done, failures

    def terminate(self, c):
        """{feitos: [{app, tipo, nome, volta}], falhas: [{app, nome, erro}]}: só o que o ver mostra para este item. O volta é o que o
        InventarIA guarda e manda no voltar."""
        wants = [x for x in c.get("ids") or [] if isinstance(x, str)][:MAX] if isinstance(c.get("ids"), list) else []
        if not wants:
            raise ValueError("Diga o que parar.")
        la = {i["id"]: i for i in self.view(c)["itens"]}
        item_list = [{"tipo": la[k]["tipo"], "id": k.split("|", 2)[2], "nome": la[k]["nome"]} for k in dict.fromkeys(wants) if k in la]
        item_list.sort(key=lambda x: x["tipo"] == "carro")  # o carro sai por último, e volta primeiro: a manutenção dele acha o carro
        done, failures = self._make(item_list, True)
        failures += [{"app": NAME.get(k.split("|")[0], ""), "nome": "", "erro": "não está mais lá"} for k in dict.fromkeys(wants) if k not in la]
        out = []
        for x, text in done:
            m = RETURN.search(str(text) + " ")
            out.append({"app": NAME[self._step(x["tipo"], "", True)[0]], "tipo": x["tipo"], "nome": x["nome"], "volta": m[1] if m else ""})
        return {"feitos": out, "falhas": failures}

    def go_back(self, c):
        """{voltaram: quantos, falhas: [...]}: os feitos de um encerrar, do último para o primeiro."""
        item_list = [{"tipo": x["tipo"], "id": x["volta"], "nome": _row(x.get("nome"))} for x in (c.get("feitos") if isinstance(c.get("feitos"), list) else [])[:MAX]
                 if isinstance(x, dict) and x.get("tipo") in ("evento", "carro", "fixo", "tarefa") and isinstance(x.get("volta"), str) and 0 < len(x["volta"]) <= 300]
        if not item_list:
            raise ValueError("Nada para voltar.")
        done, failures = self._make(item_list[::-1], False)
        return {"voltaram": len(done), "falhas": failures}
