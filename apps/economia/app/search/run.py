"""Uma busca inteira, do começo ao fim. Cada etapa é gravada quando acaba: a cota da IA que termina no meio, ou o módulo que reinicia, não leva o que já tinha
vindo."""
import contextlib
import time

from ai import requests_economia as requests, search_prompts, usage
from data import config, files as data_files
from flyers import store_site, weekly
from helpers import dates, text_economia as text
from matching import vocabulary
from search import answers, focused, merge, queue, results, silent_stores, without_ai
from services import options, price_drop, shopping_list
import settings
import state
from stores import find, map as map_mod, names, region, site_age, sites as sites_mod, turns

NEEDS_FIXING = ("Falta uma IA", "não tem acesso", "não tem permissão", "assistente de conversa")  # o que não melhora na próxima categoria


def fetch():
    cfg = config.raw_config()
    cats = [c for c in (cfg.get("categorias") or list(settings.CATEGORIES)) if c in settings.CATEGORIES]
    my_own = state.SEARCH.get("vez")  # A vez desta busca (a que passou do tempo não solta a da seguinte)
    state.SEARCH.update({"rodando": True, "erro": None, "avisos": [], "atual": 0, "total": len(cats), "etapa": None, "chamadas_ia": None})
    right = False
    try:
        if not cfg.get("cep"):
            raise settings.SearchError("Salve o CEP em Configurações › Casa antes de buscar.")
        if search_prompts.no_place_to_fetch(cfg):
            raise settings.SearchError(search_prompts.NO_ONLINE_STORE)
        FullSearch(cfg, cats).run()
        right = True
    except settings.SearchError as e:
        state.SEARCH["erro"] = str(e)
        settings.log(f"busca falhou: {e}")
    except Exception as e:  # noqa: BLE001
        state.SEARCH["erro"] = settings.with_reason(settings.SEARCH_FAILED, e)
    finally:
        with merge._blend_lock:
            merge._BLENDS_IN_SEARCH.clear()
        with contextlib.suppress(OSError):
            vocabulary.write_vocab()
        if right:
            _search_sites()
        queue._release(my_own)
        if right:
            try:
                price_drop.notify_what_dropped()
            except Exception as e:  # noqa: BLE001  (o aviso nunca atrapalha a busca)
                settings.log(f"Aviso do que baixou de preço: {e}")


def _without_stopping(what, fn, *args, default=None):
    """Uma etapa que pode falhar sem parar a busca."""
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001
        settings.log(f"{what}: {e}")
        return default


class FullSearch:
    """As etapas de uma busca: primeiro o que não gasta IA; depois, a IA por categoria, os encartes e o que ficou sem preço."""

    def __init__(self, cfg, cats):
        self.cfg, self.cats = cfg, cats
        with merge._blend_lock:  # daqui em diante, o encarte por foto juntado fica anotado para o fim da busca
            merge._BLENDS_IN_SEARCH.clear()
            self.previous = data_files.read_json(settings.OFFERS, {}) or {}
        self.old = {c.get("id"): c for c in (self.previous.get("categorias") or []) if isinstance(c, dict)}
        self.had = any(isinstance(i, dict) and i.get("precos") for i in self.previous.get("lista") or [])
        self.new_list, self.partials, self.failures = [], [], []
        self.report = {"categorias": {}, "sem_preco": [], "falhas": []}
        self.brought = False  # alguma etapa trouxe algo
        self.web_works = None  # O teste rápido da busca na web, uma vez só, quando a IA diz que não buscou
        usage._local_usage.calls = 0
        silent_stores.reset_query()

    def run(self):
        self.map_and_sites()
        if not options.is_ai_enabled(self.cfg):
            self.ends_without_ai()
            return
        if self.sites_brought:
            self.saves(self.scripts, extra=self.report, map_data=self.map_data)
        self.asks_each_category()
        self.joins()
        self.flyers_of_new_stores()
        self.flyers_of_added_stores()
        self.flyers_found_on_the_way()
        self.writes(*self.asks_what_is_missing())

    def saves(self, result, **more):
        """O que esta etapa trouxe já vai para a tela e para o disco; o fim da busca regrava tudo arrumado."""
        if result:
            merge.blend_result(result, self.cfg, **more)

    def map_and_sites(self):
        """O que não gasta IA: os mercados da região, o mapa, o site das lojas, a Shopee e os folhetos guardados."""
        state.SEARCH.update({"etapa": "mercados da região", "total": 0})
        _without_stopping("mercados da região", region.region_groceries, self.cfg)
        state.SEARCH.update({"etapa": "lojas no mapa", "total": 0})  # antes dos sites: na primeira busca, é o mapa que diz de quais lojas
        self.map_data = _without_stopping("mapa", map_mod.map_stores, self.cfg, self.cats, default={})
        self.map_notice = map_mod.silent_notice(self.cfg, self.cats, self.map_data)
        state.SEARCH.update({"etapa": "sites das lojas", "total": 0})
        self.scripts, self.sources, self.already = without_ai.search_scripts(self.cfg, self.cats, read_flyers=options.is_ai_enabled(self.cfg))
        self.sites_brought = any(partial or cat.get("ofertas") for cat, partial in self.scripts)
        self.report.update(self.sources)

    def ends_without_ai(self):
        """Junta o que veio dos sites e o mapa ao resultado anterior."""
        if silent_stores._nobody_replied(self.scripts):  # Nada a trocar, e a data da última busca continua a de antes
            raise settings.SearchError("As lojas não responderam. Os preços de antes continuam." if self.had else queue.DID_NOT_REPLY)
        merge.blend_result(self.scripts, self.cfg, self.report, self.map_data, full=True)
        mapped = bool(self.map_data and not self.map_notice)
        state.SEARCH["chamadas_ia"] = 0
        silent = silent_stores._silent_notice(self.had)
        state.SEARCH["avisos"] = silent + turns.notice() + self.map_notice
        if not self.scripts:
            state.SEARCH["avisos"] = ["Nenhum site trouxe preço agora" + ("; as lojas foram atualizadas pelo mapa." if mapped else "."), *silent, *self.map_notice]
        settings.log("busca sem IA: " + (", ".join(self.sources) or "nenhum site trouxe preço") + (", mapa atualizado" if mapped else ""))

    def asks_each_category(self):
        cfg_ai = dict(self.cfg, _ja_tenho=self.already, _mapa=self.map_data)
        state.SEARCH["total"] = len(self.cats)
        over = None  # a cota que acabou: as outras categorias não perguntam mais
        for i, cat_id in enumerate(self.cats, 1):
            state.SEARCH.update({"atual": i, "etapa": settings.CATEGORIES[cat_id]["nome"].lower()})
            if cat_id == "online" and not search_prompts.online_via_ai(self.cfg):
                continue  # nenhuma loja marcada, ou só as que já vieram pela API
            try:
                if over:
                    raise over
                settings.log(f"buscando {cat_id}")
                found = self.asks_waiting(cat_id, cfg_ai)
            except settings.QuotaError as e:
                if not self.brought and not self.sites_brought:
                    raise
                over = e
                self.keeps_old(cat_id, str(e))
                continue
            except settings.SearchError as e:
                if isinstance(e, WebSearchMissing) or any(t in str(e) for t in NEEDS_FIXING):
                    raise
                self.keeps_old(cat_id, str(e))
                continue
            self.takes(cat_id, *found)

    def takes(self, cat_id, cat, partial):
        self.brought = True
        self.new_list.append(cat)
        self.partials.append(partial)
        self.report["categorias"][cat_id] = {"ok": True, "ofertas": len(cat["ofertas"]), "lojas": len(cat["lojas"]), "precos": sum(len(v["precos"]) for v in partial.values())}
        self.saves([(cat, partial)])

    def keeps_old(self, cat_id, error):
        self.failures.append(f"{settings.CATEGORIES[cat_id]['nome']}: {error}")
        self.report["categorias"][cat_id] = {"ok": False, "erro": error[:200]}
        if cat_id in self.old:
            self.new_list.append(self.old[cat_id])

    def asks(self, cat_id, cfg_ai):
        return results.normalize(cat_id, requests.call_ai_task(usage.task_ai("busca"), search_prompts.instructions_for(cat_id, cfg_ai)), self.cfg)

    def asks_waiting(self, cat_id, cfg_ai):
        """A resposta da IA para uma categoria; a cota espera um minuto e tenta de novo."""
        name = settings.CATEGORIES[cat_id]["nome"].lower()
        try:
            try:
                return self.asks(cat_id, cfg_ai)
            except settings.QuotaError:
                state.SEARCH["etapa"] = name + " (a IA pediu uma pausa, tentando de novo em 1 minuto)"
                settings.log("cota da IA: esperando 60 s")
                time.sleep(settings.QUOTA_WAIT)
                state.SEARCH["etapa"] = name
                return self.asks(cat_id, cfg_ai)
        except settings.SearchError as e:
            if isinstance(e, settings.QuotaError) or "não usou a busca na web" not in str(e):
                raise
            return self.asks_if_the_web_works(cat_id, cfg_ai, e)

    def asks_if_the_web_works(self, cat_id, cfg_ai, error):
        """A IA disse que não tem busca: o teste rápido confirma. Com a busca funcionando, pergunta de novo uma vez; sem a busca, para com o aviso."""
        if self.web_works is None:
            self.web_works = requests.testar_ia("busca").get("ok") is True
        if not self.web_works:
            raise WebSearchMissing(str(error))
        settings.log(f"{cat_id}: a IA respondeu que não buscou, mas o teste da busca na web passou; pergunto de novo")
        try:
            return self.asks(cat_id, cfg_ai)
        except settings.QuotaError:
            raise
        except settings.SearchError as e:
            raise settings.SearchError("a IA não trouxe nada da busca na web desta vez") from e

    def joins(self):
        """O que não deu para conferir agora (a loja que não respondeu, a categoria em que a IA falhou) continua como estava."""
        no_ai = [c for c, r in self.report["categorias"].items() if not r["ok"]]
        stays, stale_items = merge._what_stays(self.previous, self.old, self.cats, no_ai, set(shopping_list.list_names(self.cfg)))
        self.partials.insert(0, stays)
        if self.scripts:  # por último: o preço do site da loja vale mais que o que a busca na web achou
            self.brought = self.brought or not silent_stores._nobody_replied(self.scripts)
            focused.merge_focused(self.new_list, self.partials, self.scripts)
        focused.merge_focused(self.new_list, self.partials, stale_items)
        if self.map_data:
            find.apply_map(self.new_list, self.map_data, self.cfg)

    def flyers_of_new_stores(self):
        """As lojas que a busca acabou de achar (ainda não estavam no resultado anterior): o folheto delas também."""
        seen = {text.norm(x["loja"]) for x in self.report.get("folhetos") or []}
        stores = [l for l in weekly.flyer_stores(self.cfg, self.cats, self.new_list, self.already) if text.norm(l["nome"]) not in seen]
        if not stores:
            return
        found, status = _without_stopping("folhetos", weekly.search_flyers, self.cfg, stores, default=([], {}))
        if found:
            self.brought = True
            focused.merge_focused(self.new_list, self.partials, found)
        weekly.merge_flyer_status(self.report, status)

    def flyers_of_added_stores(self):
        """O encarte do site das lojas que a pessoa pôs à mão."""
        stores_cfg = self.cfg.get("lojas") or {}
        have = {text.norm(x["loja"]) for x in self.report.get("folhetos") or [] if x.get("ofertas")} | {text.norm(n) for v in self.already.values() for n in v}
        ignored = set(stores_cfg.get("ignorar") or [])
        sites = [a for a in stores_cfg.get("adicionar") or []
                 if isinstance(a, dict) and text.url_ok(a.get("site")) and a.get("categoria") in self.cats and text.clipped_text(a.get("nome"), 60)
                 and text.norm(text.clipped_text(a["nome"], 60).split(",")[0]) not in have and not names.ignored_store(a["nome"], a["categoria"], ignored)]
        state.SEARCH["total"] = len(self.cats) + len(sites)
        for j, store in enumerate(sites, 1):
            store = {"nome": text.clipped_text(store["nome"], 60).split(",")[0].strip(), "site": store["site"], "categoria": store["categoria"]}
            state.SEARCH.update({"atual": len(self.cats) + j, "etapa": "encarte de " + store["nome"]})
            try:
                cat, partial = store_site.read_flyer(store, self.cfg)
            except settings.SearchError as e:
                self.failures.append(f"Encarte de {store['nome']}: {e}")
                continue
            target = next((c for c in self.new_list if c.get("id") == cat["id"]), None)
            if target is None:
                self.new_list.append(cat)
            else:
                store_site.merge_category(target, cat)
            self.partials.append(partial)
            self.brought = True
            self.saves([(cat, partial)])
        self.manuals = {text.norm(l["nome"]) for l in sites} | have

    def stores_without_prices(self):
        """[(categoria, loja, nome)] das lojas do raio com site e sem nenhum preço."""
        with_price = {r for partial in self.partials for ent in partial.values() for r in list(ent["precos"]) + [t["rede"] for t in ent["tamanhos"]]}
        ignored, out = set((self.cfg.get("lojas") or {}).get("ignorar") or []), []
        try:
            radius = float(self.cfg.get("raio_km") or 2)
        except (TypeError, ValueError):
            radius = 2.0
        for c in self.new_list:
            if c.get("id") not in self.cats or c.get("id") == "online":
                continue
            name_list, offered = {r["id"]: r["nome"] for r in c.get("redes") or []}, {o["rede"] for o in c.get("ofertas") or []}
            for l in c.get("lojas") or []:
                rid, far = l.get("rede"), l.get("distancia_km")
                if (text.url_ok(l.get("site")) and rid not in offered and rid not in with_price and rid not in ignored
                        and (far is None or far <= radius) and text.norm(name_list.get(rid, "")) not in self.manuals):
                    out.append((c, l, name_list.get(rid, rid)))
        return out

    def flyers_found_on_the_way(self):
        """O encarte do site das lojas que a busca achou com site, mas sem nenhum preço."""
        limit = options.read_limit("encartes_busca", self.cfg) or None if options.option("encartes_auto", self.cfg) else 0
        for c, l, name in self.stores_without_prices()[:limit]:
            state.SEARCH.update({"etapa": "encarte de " + name})
            try:
                cat, partial = store_site.read_flyer({"nome": name, "site": l["site"], "categoria": c["id"]}, self.cfg)
            except answers.DidNotReply as e:
                l["encarte_sem_resposta"] = e.who
                answers.note_unanswered(e.who, answers.FLYERS_WAIT)
                settings.log(f"encarte automático de {name}: {e}")
                continue
            except settings.SearchError as e:
                l["site_sem_encarte"] = True
                settings.log(f"encarte automático de {name}: {e}")
                continue
            if not cat["ofertas"] and not partial:
                l["site_sem_encarte"] = True
                continue
            store_site.merge_category(c, cat)
            self.partials.append(partial)
            l["encarte_auto"] = True
            l["fontes"] = sorted(set(l.get("fontes") or []) | {"Encarte"})

    def who_is_silent(self):
        """A IA que falhou numa categoria já tem a frase dela nos avisos; aqui entra o nome."""
        ai_failed = any(not r["ok"] for r in self.report["categorias"].values())
        return list(dict.fromkeys([*silent_stores.who_is_silent(), *([answers.AI] if ai_failed else [])]))

    def items(self):
        return results.merge_categories(self.partials, results.list_departments(self.cfg))

    def asks_what_is_missing(self):
        """Os itens que ninguém achou: uma pergunta só sobre eles. Devolve (os itens com preço, o aviso dos que ficaram de fora)."""
        item_list, left_out = self.items(), []
        if not self.brought:
            if silent_stores.SILENT_STORES and self.failures:
                raise settings.SearchError("As lojas e a IA não responderam. " + ("Os preços de antes continuam." if self.had else "Tente de novo."))
            raise settings.SearchError(self.failures[0] if self.failures else "A busca não trouxe resultados.")
        still_missing = [n for n in shopping_list.list_names(self.cfg) if n not in item_list]
        if still_missing and options.option("itens_sem_preco", self.cfg):
            state.SEARCH.update({"etapa": "1 item sem preço" if len(still_missing) == 1 else f"{len(still_missing)} itens sem preço"})
            try:
                focused.merge_focused(self.new_list, self.partials, focused.focused_search(self.cfg, still_missing, self.cats))
                item_list = self.items()
                left_out = focused.left_out_notice(self.cfg, still_missing, self.cats)
            except settings.SearchError as e:
                answers.note_unanswered(answers.AI, "Os itens sem preço ficam para a próxima busca.")
                settings.log(f"busca dos itens sem preço: {e}")
        return item_list, left_out

    def writes(self, item_list, left_out):
        report = self.report
        with merge._blend_lock:
            # o encarte por foto lido enquanto a busca rodava (já gravado pelo blend_result) entra também: senão, o resultado dela
            # apagaria o dele
            if merge._BLENDS_IN_SEARCH:
                focused.merge_focused(self.new_list, self.partials, merge._BLENDS_IN_SEARCH)
                merge._BLENDS_IN_SEARCH.clear()
                item_list = self.items()
            report["sem_preco"] = [n for n in shopping_list.list_names(self.cfg) if n not in item_list]
            report["sugestoes"] = vocabulary.suggestions_for(report["sem_preco"])
            report["falhas"] = self.failures
            report["sem_resposta"] = self.who_is_silent()
            report["chamadas_ia"] = state.SEARCH["chamadas_ia"] = usage._local_usage.calls
            sites_mod.mark_sources(self.new_list)
            usual = results.usual_prices()
            offer_items = [results.item_offers(p, v, usual) for p, v in item_list.items()]
            results.save_similar_items(offer_items)
            data_files.write_json(settings.OFFERS, {"versao": 2, "gerado_em": dates.now(), "origem": "ia_home_assistant", "lista": offer_items, "categorias": self.new_list, "relatorio": report})
        failed = ["Algumas buscas falharam e mantive o resultado anterior: " + " | ".join(self.failures)] if self.failures else []
        state.SEARCH["avisos"] = failed + silent_stores._silent_notice(self.had) + turns.notice() + left_out + self.map_notice
        settings.log(f"busca concluída com {usage._local_usage.calls} chamada(s) de IA" + (f"; sem preço: {', '.join(report['sem_preco'])}" if report["sem_preco"] else ""))


class WebSearchMissing(settings.SearchError):
    """A IA escolhida não busca na web: nenhuma categoria vai responder."""


def _search_sites(items=None):
    """No fim da busca, antes de a página ler o resultado e do aviso do que baixou: desde quando existe o site de cada loja
    da internet que apareceu (com `itens`, só os deles)."""
    try:
        site_age.check_sites(items=items)
    except Exception as e:  # noqa: BLE001  (nunca atrapalha a busca)
        settings.log(f"sites das lojas: {e}")
