"""O que era de um item vendido no InventarIA e ficou nos outros apps.

O InventarIA pede (POST /api/central/venda/ver, /encerrar e /voltar, com a chave dele, como o /api/central/gerencia/*) e a pessoa
escolhe lá o que parar: nada vem marcado, e tudo volta. Aqui só se usam as ferramentas que cada app já tem:
- CronologIA: a manutenção, a rotina e a conta com o item ou com o nome dele (cadastros), que param em apagar_compromisso com
  este_e_proximos; e o carro da lista dos quilômetros (tirar_carro). Voltam por trazer_de_volta e voltar_carro.
- GerencIA: o fixo com o nome dele, que para no mês que vem (encerrar_fixo) e volta por reabrir_fixo.
- ResolvIA: a tarefa aberta ligada ao item (tarefas com equipamento), que sai por apagar_tarefa e volta por trazer_de_volta.
Um app sem a ferramenta de voltar fica de fora: o que não dá para desfazer não se oferece. Só biblioteca padrão."""
import json
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from integrations import apps as A

ROTAS = {"/api/central/venda/ver": "ver", "/api/central/venda/encerrar": "encerrar", "/api/central/venda/voltar": "voltar"}
MAX = 40          # quantos se mostram, e quantos se param de uma vez
TEMPO = 12        # cada pedido a um app, em segundos
PRAZO = 50        # o encerrar e o voltar inteiros: o que não deu tempo é dito, e não some
NOME = {"cronologia": "CronologIA", "gerencia": "GerencIA", "resolvia": "ResolvIA"}
# o que cada app precisa ter: (ferramenta, campo da entrada ou None)
PRECISA = {"cronologia": (("cadastros", None), ("apagar_compromisso", None), ("trazer_de_volta", None)),
           "gerencia": (("cadastros", None), ("encerrar_fixo", None), ("reabrir_fixo", None)),
           "resolvia": (("tarefas", "equipamento"), ("apagar_tarefa", None), ("trazer_de_volta", None))}
VAZIAS = {"com", "sem", "para", "por", "dos", "das", "uma", "novo", "nova", "velho", "velha", "casa", "sala", "quarto", "cozinha", "preto", "preta",
          "branco", "branca", "prata", "cinza", "azul", "vermelho", "vermelha", "verde", "grande", "pequeno", "pequena"}
DO_CARRO = {"seguro", "ipva", "licenciamento", "estacionamento", "garagem", "consorcio", "rastreador", "pedagio", "carro", "moto", "veiculo", "pneus"}
SEGURO_DE = {"vida", "residencial", "casa", "saude", "viagem", "celular", "dental", "odontologico"}
VOLTA = re.compile(r"Para desfazer: [a-z_]+, (?:id|carro) ([^\s,]{1,300}?)(?:, voltar_carro true)?\.(?:\s|$)")


def dobra(s):
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in unicodedata.normalize("NFD", str(s or "").lower()) if not unicodedata.combining(c))).strip()


def palavras(s):
    """As que dizem que coisa é: três letras ou mais (ou um número junto de letras), fora as de ligação, os cômodos e as cores."""
    return [p for p in dobra(s).split() if p not in VAZIAS and (len(p) > 2 or re.search(r"[a-z]\d|\d[a-z]", p))]


def parecido(nome, texto, equipamentos=(), carro=False):
    """O texto é deste item? O que já diz de que itens é vale por isso; sem dizer, o nome; do carro, também o seguro e os impostos."""
    if equipamentos:
        return dobra(nome) in {dobra(e) for e in equipamentos}
    dele, la = palavras(nome), set(palavras(texto))
    if dele and (dele[0] in la and len(dele[0]) > 3 or len(la & set(dele)) >= min(2, len(set(dele)))):
        return True
    return carro and bool(la & DO_CARRO) and not la & SEGURO_DE


def _linha(v, n=120):
    return " ".join(str(v or "").split())[:n]


def _dm(iso):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(iso or ""))
    return f"{m[3]}/{m[2]}/{m[1]}" if m else ""


def _reais(v):
    return f"R$ {float(v):,.2f}".replace(",", "x").replace(".", ",").replace("x", ".")


def mes_que_vem(hoje):
    return f"{hoje.year + hoje.month // 12:04d}-{hoje.month % 12 + 1:02d}"


class Venda:
    def __init__(self, apps, log, hoje=date.today, agora=time.monotonic):
        self.apps, self.log, self.hoje, self.agora = apps, log, hoje, agora

    # ---------------------------------------------------------------- os apps
    def _app(self, qual):
        """O app ligado e com o que é preciso, ou None (sem ele, ou de uma versão de antes)."""
        a = next((x for x in self.apps.lista() if x.get("app") == qual and x.get("ferramentas")), None)
        if not a:
            return None
        cache = 0 if isinstance(self.apps.guardado(a), A.SemResposta) else 60
        tem = {f["nome"]: f["entrada"].get("properties") or {} for f in self.apps.ferramentas(a, cache)["ferramentas"]}
        return {**a, "tem": tem} if all(n in tem and (c is None or c in tem[n]) for n, c in PRECISA[qual]) else None

    def _usar(self, a, nome, args, maximo=None):
        return self.apps.usar(a, nome, args, None, "InventarIA", timeout=TEMPO, maximo=maximo)

    def _json(self, a, nome, args):
        try:
            d = json.loads(self._usar(a, nome, args) or "{}")
        except ValueError:
            return {}
        return d if isinstance(d, dict) else {}

    # ---------------------------------------------------------------- o que ficou
    def _cronologia(self, a, p):
        d, out = self._json(a, "cadastros", {}), []
        for c in d.get("cadastrados") or []:
            if not isinstance(c, dict) or not c.get("id") or dobra(c.get("tipo")).split(" ")[:1] not in (["manutencao"], ["rotina"], ["conta"]):
                continue
            do_carro = p["carro"] and c.get("carro") and dobra(c["carro"]) == dobra(p["nome"])
            if do_carro or not c.get("carro") and parecido(p["nome"], c.get("nome"), c.get("equipamentos") or (), p["carro"]):
                quando = " · ".join(x for x in (_linha(c.get("tipo"), 40), _linha(c.get("repete"), 60), f"próxima em {_dm(c['proxima'])}" if _dm(c.get("proxima")) else "") if x)
                out.append(self._item("cronologia", "evento", c["id"], c.get("nome"), quando))
        if p["carro"] and "tirar_carro" in a["tem"].get("anotar_quilometros", {}):
            for nome in p["carros"]:
                out.append(self._item("cronologia", "carro", nome, nome, "Carro na lista dos quilômetros"))
        return out

    def _gerencia(self, a, p):
        ja, vem, out = self.hoje().strftime("%Y-%m"), mes_que_vem(self.hoje()), []
        for f in self._json(a, "cadastros", {}).get("fixos") or []:
            if not isinstance(f, dict) or not f.get("id") or f.get("tipo") == "receita" or str(f.get("desde") or "") > ja or str(f.get("ate") or "9") < vem:
                continue
            if parecido(p["nome"], f.get("descricao"), (), p["carro"]):
                cada = {"mensal": "por mês", "anual": "por ano"}.get(f.get("repete"), f"a cada {f.get('cada')} meses")
                out.append(self._item("gerencia", "fixo", f["id"], f.get("descricao"), f"{_reais(f.get('valor') or 0)} {cada} · fica até {ja[5:]}/{ja[:4]}"))
        return out

    def _resolvia(self, a, p):
        out = []
        for t in self._json(a, "tarefas", {"equipamento": p["id"], "situacao": "pendentes"}).get("tarefas") or []:
            if isinstance(t, dict) and t.get("id") and not t.get("cronologia"):  # a que vem do CronologIA para lá
                prazo = _dm(t.get("prazo"))
                out.append(self._item("resolvia", "tarefa", t["id"], t.get("texto"), f"Tarefa em {_linha(t.get('lista'), 60)}" + (f" · até {prazo}" if prazo else "")))
        return out

    @staticmethod
    def _item(app, tipo, iid, nome, diz):
        return {"id": f"{app}|{tipo}|{iid}", "app": NOME[app], "tipo": tipo, "nome": _linha(nome), "diz": diz}

    @staticmethod
    def _pedido(c):
        iid, nome = c.get("id"), _linha(c.get("nome"))
        if not isinstance(iid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", iid) or not nome:
            raise ValueError("Diga o item: o id e o nome.")
        carros = [_linha(x, 60) for x in c.get("carros") or [] if isinstance(x, str) and x.strip()][:5] if isinstance(c.get("carros"), list) else []
        return {"id": iid, "nome": nome, "carro": c.get("carro") is True, "carros": carros}

    def ver(self, c):
        """{itens: [{id, app, tipo, nome, diz}], mudos: [os apps que não responderam]}."""
        p, itens, mudos = self._pedido(c), [], []

        def um(qual):
            try:
                a = self._app(qual)
                return getattr(self, "_" + qual)(a, p) if a else []
            except (A.ErroApp, A.ErroFerramenta) as e:
                self.log(f"Vendido no InventarIA: o {NOME[qual]} não disse o que é do item:", e)
                return None
        with ThreadPoolExecutor(len(NOME)) as ex:
            for qual, r in zip(NOME, ex.map(um, NOME), strict=True):
                if r is None:
                    mudos.append(NOME[qual])
                else:
                    itens += r
        return {"itens": itens[:MAX], "mudos": mudos}

    # ---------------------------------------------------------------- parar e voltar
    def _passo(self, tipo, iid, parar):
        """(app, ferramenta, argumentos) de parar ou de voltar um."""
        return {("evento", True): ("cronologia", "apagar_compromisso", {"id": iid, "escopo": "este_e_proximos"}),
                ("evento", False): ("cronologia", "trazer_de_volta", {"id": iid}),
                ("carro", True): ("cronologia", "anotar_quilometros", {"carro": iid, "tirar_carro": True}),
                ("carro", False): ("cronologia", "anotar_quilometros", {"carro": iid, "voltar_carro": True}),
                ("fixo", True): ("gerencia", "encerrar_fixo", {"id": iid, "a_partir": mes_que_vem(self.hoje())}),
                ("fixo", False): ("gerencia", "reabrir_fixo", {"id": iid}),
                ("tarefa", True): ("resolvia", "apagar_tarefa", {"id": iid}),
                ("tarefa", False): ("resolvia", "trazer_de_volta", {"id": iid})}[(tipo, parar)]

    def _fazer(self, lista, parar):
        """Cada um da lista ({tipo, id, nome}); devolve (os feitos com o texto da resposta, os que não deram com o porquê)."""
        fim, feitos, falhas = self.agora() + PRAZO, [], []
        for x in lista:
            app, ferramenta, args = self._passo(x["tipo"], x["id"], parar)
            erro = ""
            if self.agora() > fim:
                erro = "não deu tempo"
            else:
                try:
                    a = self._app(app)
                    if a:
                        feitos.append((x, self._usar(a, ferramenta, args, 4000)))
                        continue
                    erro = f"o {NOME[app]} não está ligado ao CorrerIA"
                except A.SemResposta:
                    erro = f"o {NOME[app]} não respondeu"
                except (A.ErroApp, A.ErroFerramenta) as e:
                    erro = _linha(e, 300)
            falhas.append({"app": NOME[app], "nome": x["nome"], "erro": erro})
        return feitos, falhas

    def encerrar(self, c):
        """{feitos: [{app, tipo, nome, volta}], falhas: [{app, nome, erro}]}: só o que o ver mostra para este item. O volta é o que o
        InventarIA guarda e manda no voltar."""
        quer = [x for x in c.get("ids") or [] if isinstance(x, str)][:MAX] if isinstance(c.get("ids"), list) else []
        if not quer:
            raise ValueError("Diga o que parar.")
        la = {i["id"]: i for i in self.ver(c)["itens"]}
        lista = [{"tipo": la[k]["tipo"], "id": k.split("|", 2)[2], "nome": la[k]["nome"]} for k in dict.fromkeys(quer) if k in la]
        lista.sort(key=lambda x: x["tipo"] == "carro")  # o carro sai por último, e volta primeiro: a manutenção dele acha o carro
        feitos, falhas = self._fazer(lista, True)
        falhas += [{"app": NOME.get(k.split("|")[0], ""), "nome": "", "erro": "não está mais lá"} for k in dict.fromkeys(quer) if k not in la]
        out = []
        for x, texto in feitos:
            m = VOLTA.search(str(texto) + " ")
            out.append({"app": NOME[self._passo(x["tipo"], "", True)[0]], "tipo": x["tipo"], "nome": x["nome"], "volta": m[1] if m else ""})
        return {"feitos": out, "falhas": falhas}

    def voltar(self, c):
        """{voltaram: quantos, falhas: [...]}: os feitos de um encerrar, do último para o primeiro."""
        lista = [{"tipo": x["tipo"], "id": x["volta"], "nome": _linha(x.get("nome"))} for x in (c.get("feitos") if isinstance(c.get("feitos"), list) else [])[:MAX]
                 if isinstance(x, dict) and x.get("tipo") in ("evento", "carro", "fixo", "tarefa") and isinstance(x.get("volta"), str) and 0 < len(x["volta"]) <= 300]
        if not lista:
            raise ValueError("Nada para voltar.")
        feitos, falhas = self._fazer(lista[::-1], False)
        return {"voltaram": len(feitos), "falhas": falhas}
