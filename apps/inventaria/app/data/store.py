"""O inventário no banco: abrir, ler, salvar e a volta de um arquivo que não abre."""
from shared import database
import json
import os
import shutil
import threading
from datetime import datetime

from services import deleted_items
from data import (
    clean, files, store_attachments, store_categories, store_history, store_items, store_merge, store_queries,
    store_restore, store_rooms, store_sold, store_tastes, store_touch_tags,
)
from helpers import dates
import settings
from shared import safe_files
import contextlib

# ---------------------------------------------------------------------------
# Armazenamento

# Um banco só, o /data/inventaria.db (database.py). O read_json e o write_json_atomic levam ao banco quem pede um destes arquivos pelo nome (DO_BANCO).
# As chaves, as fotos, os anexos, o que vem da internet e se refaz e os avisos já mandados continuam em arquivos
DOCS = {
    "inventario": {"arquivo": "inventario.json", "principal": True,
                   "listas": {"rooms": "comodos", "items": "itens", "sold": "vendidos", "cats": "categorias", "consCats": "categorias_consumiveis"}},
    "opcoes": {"arquivo": "settings.json"},
    "apagados": {"arquivo": "apagados.json", "listas": {"itens": "apagados"}},
    "novidades": {"arquivo": "novidades.json", "mapas": {"itens": "novidades_itens", "apps": "novidades_apps"}},
    "recursos": {"arquivo": "recursos.json"},
    "pareceres": {"arquivo": "pareceres.json"},
    "precos_mercado": {"arquivo": "precos_mercado.json"},
    "apps": {"arquivo": "apps.json", "mapas": {"apps": "apps_celular"}},
    "apps_pc": {"arquivo": "apps_pc.json", "mapas": {"apps": "apps_computador"}},
    "indicadores": {"arquivo": "indicadores.json", "mapas": {"meses": "indicadores_meses"}},
    "uso_ia": {"arquivo": "uso_ia.json", "listas": {"recent": "uso_ia_pedidos"}, "mapas": {"days": "uso_ia_dias"}},
}
DO_BANCO = {os.path.join(settings.DATA_DIR, d["arquivo"]): n for n, d in DOCS.items()}


def _visoes() -> dict:
    """As tabelas com os campos abertos em colunas, para consultar o banco em outro programa."""
    def categoria(tab, lista, de_fabrica):  # quem nunca mexeu nas categorias não tem a lista guardada
        caso = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in de_fabrica.items())
        c = f"json_extract({tab}.dados, '$.cat')"
        return f"coalesce((SELECT json_extract(x.dados, '$.name') FROM {lista} x WHERE x.id = {c}), CASE {c} {caso} END)"

    def comodo(tab, caminho="$.room"):
        return f"(SELECT json_extract(x.dados, '$.name') FROM comodos x WHERE x.id = json_extract({tab}.dados, '{caminho}'))"

    def area(quais):
        return f"WHERE coalesce((SELECT json_extract(x.dados, '$.kind') FROM comodos x WHERE x.id = json_extract(itens.dados, '$.room')), '') = '{quais}'"
    cat = categoria("itens", "categorias", settings.CATS)
    comuns = [("marca", "$.brand"), ("modelo", "$.model"), ("detalhes", "$.details"), ("quantidade", "$.qty"), ("valor", "$.value"),
              ("comprado_em", "$.arrived"), ("garantia_ate", "$.warranty"), ("emprestado_para", "$.lentTo"), ("emprestado_desde", "$.lentAt")]
    fim = [("criado_em", "$.createdAt"), ("mudou_em", "$.updatedAt")]
    usado = ("(SELECT group_concat(json_extract(x.dados, '$.name'), ', ') FROM json_each(itens.dados, '$.usedIn') u JOIN comodos x ON x.id = u.value)")
    return {
        "v_itens": database.colunas("itens", [("id", "id"), ("nome", "$.name"), ("comodo", comodo("itens")), ("zona", "$.zone"), ("categoria", cat), *comuns,
                                           ("conferido", "$.checked"), ("observacao", "$.flag"), *fim], area("")),
        "v_bens": database.colunas("itens", [("id", "id"), ("nome", "$.name"), ("categoria", cat), *comuns, *fim], area("bens")),
        "v_consumiveis": database.colunas("itens", [
            ("id", "id"), ("nome", "$.name"), ("categoria", categoria("itens", "categorias_consumiveis", settings.CONS_CATS)), ("detalhes", "$.details"),
            ("dura_dias", "$.dur"), ("dura_desde", "$.durAt"), ("validade", "$.validade"), ("lote", "$.lote"), ("usado_em", usado), *fim], area("consumiveis")),
        "v_vendidos": database.colunas("vendidos", [
            ("id", "id"), ("nome", "$.name"), ("comodo", "$.soldRoom"), ("categoria", categoria("vendidos", "categorias", settings.CATS)), ("valor", "$.value"),
            ("vendido_por", "$.soldValue"), ("vendido_em", "$.soldAt")]),
        "v_comodos": database.colunas("comodos", [
            ("id", "id"), ("codigo", "$.code"), ("nome", "$.name"), ("tipo", "$.kind"),
            ("itens", "(SELECT count(*) FROM itens i WHERE json_extract(i.dados, '$.room') = comodos.id)"),
            ("valor", "(SELECT coalesce(sum(json_extract(i.dados, '$.value')), 0) FROM itens i WHERE json_extract(i.dados, '$.room') = comodos.id)")]),
        "v_novidades": "SELECT n.id AS item, coalesce((SELECT json_extract(i.dados, '$.name') FROM itens i WHERE i.id = n.id), '') AS nome, "
                       "json_extract(v.value, '$.data') AS data, json_extract(v.value, '$.titulo') AS titulo, json_extract(v.value, '$.resumo') AS resumo, "
                       "json_extract(v.value, '$.fonte') AS fonte FROM novidades_itens n, json_each(n.dados, '$.news.novidades') v ORDER BY n.ordem, v.key",
        "v_precos_de_usados": "SELECT g.chave AS item, coalesce((SELECT json_extract(i.dados, '$.name') FROM itens i WHERE i.id = g.chave), '') AS nome, "
                              "json_extract(g.dados, '$.preco_medio') AS preco_medio, json_extract(g.dados, '$.preco_min') AS preco_menor, "
                              "json_extract(g.dados, '$.preco_max') AS preco_maior, json_extract(g.dados, '$.preco_novo') AS preco_novo, "
                              "json_extract(g.dados, '$.at') AS visto_em FROM geral g WHERE g.doc = 'precos_mercado' ORDER BY g.ordem",
        "v_uso_ia": database.colunas("uso_ia_dias", [("dia", "id"), ("pedidos", "$.calls"), ("tokens", "$.tokens"), ("segundos", "$.seconds"), ("erros", "$.errors"),
                                                  ("sem_limite", "$.quota"), ("custo_dolar", "$.custo_usd")]),
    }


def _ficou_de_fora(texto: str) -> None:
    """O banco e um inventario.json de uma versão antiga, os dois com dados: o que não vale mais vai para as Versões anteriores."""
    os.makedirs(settings.HISTORY_DIR, exist_ok=True)
    motivos = os.path.join(settings.HISTORY_DIR, settings.HISTORY_REASONS)
    nome = nome_da_versao()
    files.write_json_atomic(os.path.join(settings.HISTORY_DIR, nome), json.loads(texto))
    files.write_json_atomic(motivos, {**(files.read_json_ok(motivos, {}) or {}), nome: "ficou-de-fora"})


def nome_da_versao() -> str:
    """Um nome livre na pasta history: outra cópia no mesmo segundo não passa por cima da primeira."""
    base = f"inventario-{datetime.now():%Y%m%d-%H%M%S}"
    name, n = f"{base}.json", 2
    while os.path.exists(os.path.join(settings.HISTORY_DIR, name)):
        name, n = f"{base}-{n}.json", n + 1
    return name


BANCO = database.Banco(settings.DATA_DIR, "inventaria", DOCS, _visoes(), settings.VERSION, lambda *a: settings.log.info("%s", " ".join(str(x) for x in a)), _ficou_de_fora)


class Store(store_history.Historico, store_queries.Consultas, store_categories.Categorias, store_items.Itens, store_sold.Vendidos, store_tastes.Gostos, store_merge.Juntar, store_attachments.Anexos, store_rooms.Comodos, store_touch_tags.TouchTags, store_restore.Conferencia):
    def __init__(self):
        self.lock = threading.RLock()
        self.data: dict = {}
        self.nome_desde: dict[str, str] = {}  # {id do consumível: quando ele ganhou o nome de agora}, desde que o app abriu
        self.settings: dict = {}
        self.last_snapshot = 0.0
        self.snap_rev = None  # o rev do que a última cópia guardou
        # Ruim = o arquivo não abriu e não há versão boa (nada é gravado por cima até importar, restaurar ou começar do zero); voltou = a data da
        # versão que entrou no lugar dele, até alguém tocar em Entendi
        self.ruim, self.voltou = False, ""
        self._no_disco, self._opcoes_no_disco = "", "{}"  # o que está gravado: uma gravação que falha volta a memória para cá
        self.recebendo: set = set()  # os vendidos com o recebimento indo agora para o GerencIA (só na memória)
        self.apagados = deleted_items.Apagados(settings.APAGADOS_ARQ, files.read_json, files.write_json_atomic)
        self._lado: tuple = ()  # o último item que passou entre a casa e os Consumíveis, como era: (id, o updatedAt de depois, o item)

    # -- carga e gravação
    def load(self):
        for d in (settings.DATA_DIR, settings.PHOTOS_DIR, settings.THUMBS_DIR, settings.HISTORY_DIR, settings.TMP_DIR, settings.ANEXOS_DIR):
            os.makedirs(d, exist_ok=True)
        if not BANCO.existe("inventario"):
            self.seed()
        era_ruim, self.ruim = self.ruim, False
        self.voltou = str((files.read_json_ok(settings.VOLTOU_FILE, {}) or {}).get("em") or "")
        try:
            self.data = files.read_json(settings.DATA_FILE)
            if not files.inventory_ok(self.data):
                raise ValueError("não é um inventário")
        except ValueError as e:
            self.data = self.recover(e, era_ruim)
        except OSError as e:  # não deu para ler (pode ser passageiro): nada muda no disco, e a tela tenta de novo (reabrir)
            if not era_ruim:
                settings.log.error("os dados não abriram: %s", e)
            self.data, self.ruim = {}, True
        if not self.ruim:
            self.conferir_banco()
        self.apagados.abrir()
        self.data.setdefault("format", "inventario-casa")
        self.data.setdefault("schema", 1)
        self.data.setdefault("rev", 1)
        self.data.setdefault("rooms", [])
        self.data.setdefault("items", [])
        # Um inventário de antes ganha as cores dos cômodos, gravadas já: o arquivo fica igual ao que o app mostra, exporta e põe no backup
        if any(isinstance(r, dict) and r.get("id") is not None and r.get("cor") not in settings.CORES for r in self.data["rooms"]):
            clean.comodos_com_cor(self.data["rooms"])
            try:
                files.write_json_atomic(settings.DATA_FILE, self.data)
            except OSError:
                settings.log.warning("As cores dos cômodos ficam para a próxima vez que o inventário for gravado")
        self._no_disco = json.dumps(self.data, ensure_ascii=False)
        try:
            self.settings = files.read_json(settings.SETTINGS_FILE, {}) or {}
            if not isinstance(self.settings, dict):
                raise ValueError
        except (ValueError, OSError):
            settings.log.warning("As opções não abriram: valem as opções padrão; a cópia delas fica em %s", safe_files.guardar_ruim(BANCO.caminho() if os.path.exists(BANCO.arquivo) else settings.SETTINGS_FILE, log=settings.log.error, marca=".corrompido-") or "(não deu)")
            self.settings = {}
        self._opcoes_no_disco = json.dumps(self.settings, ensure_ascii=False)
        self.prune_history()  # quem vinha de uma versão que guardava mais cópias fica só com as últimas
        snaps = self.history_list()
        if snaps:
            self.last_snapshot = os.path.getmtime(os.path.join(settings.HISTORY_DIR, snaps[0]["name"]))
        settings.log.info("InventarIA: inventário carregado com %d cômodos e %d itens", len(self.data["rooms"]), len(self.data["items"]))

    def recover(self, err, de_novo=False) -> dict:
        """Os dados não abrem (cartão com defeito, desligou no meio): guarda uma cópia do arquivo e volta ao que há de mais novo que abre,
        uma versão anterior ou a cópia do dia do banco. A data dela fica em voltou.json, para o Agora avisar também depois de reiniciar.
        Sem nada bom, ou sem conseguir guardar a cópia, nada é gravado por cima (ruim). de_novo: já estava assim (não enche o registro)."""
        copia = safe_files.guardar_ruim(BANCO.caminho(), log=settings.log.error, marca=".corrompido-")
        if not de_novo:
            settings.log.error("os dados não abriram (%s); a cópia do arquivo fica em %s", err, copia or "(não deu para guardar)")
        motivos = files.read_json_ok(os.path.join(settings.HISTORY_DIR, settings.HISTORY_REASONS), {}) or {}
        versoes = [(s["date"], s["name"], motivos.get(s["name"]) == "ficou-de-fora") for s in self.history_list(details=False)]
        for em, nome in BANCO.ordem_da_volta(versoes) if copia else ():
            try:
                data = files.read_json_ok(os.path.join(settings.HISTORY_DIR, nome)) if nome else BANCO.da_copia("inventario")
            except (OSError, ValueError):
                continue
            if not files.inventory_ok(data):
                continue
            try:
                files.write_json_atomic(settings.VOLTOU_FILE, {"em": em})  # antes dos dados: desligar no meio não tira o aviso
                BANCO.repor("inventario", data)
            except (OSError, ValueError) as e:
                settings.log.error("não deu para voltar à %s: %s", nome or "cópia do dia", e)
                self.entendi()
                break
            settings.log.warning("inventário de volta à %s, %s", nome or "cópia do dia", em)
            self.voltou = em
            return data
        self.ruim = True
        return {}

    def conferir_banco(self):
        """Os dados abriram, mas outro pedaço do banco está estragado: ele é refeito com o que abre, e o resto vem da cópia do dia."""
        try:
            nao = BANCO.conferir()
        except OSError as e:  # não deu para olhar agora
            settings.log.warning("Banco: sem a conferência: %s", e)
            return
        if nao and safe_files.guardar_ruim(BANCO.arquivo, log=settings.log.error, marca=".corrompido-"):
            try:
                BANCO.repor("inventario", self.data)
                settings.log.warning("Banco: refeito (%s)", nao)
            except (OSError, ValueError) as e:
                settings.log.error("Banco: não deu para refazer: %s", e)

    def reabrir(self):
        """Com os dados sem abrir, tenta de novo (o disco voltou, ou alguém pôs um arquivo bom no lugar)."""
        if self.ruim:
            with self.lock:
                if self.ruim:
                    self.load()

    def entendi(self):
        """O Entendi do aviso do Agora (e importar, restaurar ou começar do zero): ele sai para a casa toda."""
        self.voltou = ""
        with contextlib.suppress(OSError):
            os.unlink(settings.VOLTOU_FILE)

    def seed(self):
        src = os.path.join(settings.SEED_DIR, "inventario.json")
        if os.path.exists(src):
            settings.log.info("Primeira execução: copiando inventário inicial")
            for sub in ("photos", "thumbs"):
                sdir = os.path.join(settings.SEED_DIR, sub)
                if os.path.isdir(sdir):
                    for name in os.listdir(sdir):
                        dst = os.path.join(settings.DATA_DIR, sub, name)
                        if not os.path.exists(dst):
                            shutil.copyfile(os.path.join(sdir, name), dst)
            data = files.read_json(src)
        else:
            data = {"format": "inventario-casa", "schema": 1, "rev": 1, "rooms": [], "items": []}
        data["updatedAt"] = dates.now_iso()
        files.write_json_atomic(settings.DATA_FILE, data)
        # Numa instalação nova, as Novidades (a IA na internet) começam desligadas e se ligam em Opções; uma casa que já usava (sem a chave gravada)
        # fica como estava, com elas ligadas
        if not data.get("items") and not BANCO.existe("opcoes"):
            files.write_json_atomic(settings.SETTINGS_FILE, {"news": False, "garantia": False})  # E a Garantia até

    def save(self, novo=False):
        """Grava o inventário. Se não gravar (o disco cheio ou com defeito, os dados que não abriram), a memória volta ao que está no disco e o
        pedido dá erro: um pedido que falhou não muda nada. novo: o inventário inteiro foi trocado (importar, restaurar, começar do zero), o que
        também resolve os dados que não abriram."""
        try:
            if self.ruim:
                if not novo:
                    raise settings.ApiError(409, settings.NAO_ABRIU)
                safe_files.guardar_ruim(BANCO.caminho(), log=settings.log.error, marca=".corrompido-")  # a cópia que não deu para fazer ao abrir
            self.snapshot_if_due()
            self.data["rev"] = int(self.data.get("rev", 0)) + 1
            self.data["updatedAt"] = dates.now_iso()
            novo_texto = json.dumps(self.data, ensure_ascii=False)
            if self.ruim:
                BANCO.repor("inventario", self.data)
            else:
                files.write_json_atomic(settings.DATA_FILE, self.data)
        except Exception as e:
            self.data = json.loads(self._no_disco)
            if isinstance(e, (OSError, database.Estragou)):
                raise settings.nao_gravou(e) from e
            raise
        self._no_disco = novo_texto
        if novo:
            self.ruim = False
            self.entendi()

    def save_settings(self):
        try:
            files.write_json_atomic(settings.SETTINGS_FILE, self.settings)
        except OSError as e:
            self.settings = json.loads(self._opcoes_no_disco)
            raise settings.nao_gravou(e) from e
        self._opcoes_no_disco = json.dumps(self.settings, ensure_ascii=False)


STORE = Store()
