"""As ferramentas do InventarIA para o CorrerIA: ler o inventário e gravar (cadastrar, editar, mover e apagar itens; criar cômodo). O
CorrerIA lista (GET /api/integracao/ferramentas) e chama uma (POST {nome, argumentos, pessoa, cliente}). As gravações passam pelas mesmas
funções da tela, que vê a mudança pelo /api/rev. Nada de fotos, backups, configurações ou chaves.

Cada uma: {nome, titulo, descricao, entrada (JSON Schema), grava, apaga}. chamar recebe o próprio servidor (srv), para não importá-lo
daqui, e devolve o texto para a IA; um argumento ruim levanta ToolError (400)."""
from __future__ import annotations


from data import store
from integrations import economia
from services import numbers
import settings
from assistant import values_inventaria as values
from assistant import definitions_inventaria as definitions
from assistant import overview
from assistant import items as assistant_items
from assistant import rooms
from assistant import research
from assistant import consumables
from assistant import sales
from assistant import options as assistant_options
from assistant import files


# ---------------------------------------------------------------- a lista


# ---------------------------------------------------------------- ajudantes


# ---------------------------------------------------------------- leitura


# ---------------------------------------------------------------- gravação


# ---------------------------------------------------------------- comprei, cômodos e categorias


# ---------------------------------------------------------------- chamar

def check_arguments(name, arguments) -> dict:
    """Os argumentos de uma ferramenta: um objeto só com os campos dela (a IA lê o erro e tenta de novo)."""
    f = definitions.BY_NAME_MAP.get(str(name or ""))
    if not f:
        raise LookupError(f"Ferramenta desconhecida: {name}.")
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        raise values.ToolError("argumentos precisa ser um objeto, como {\"id\": \"sal-003\"}.")
    fields = f["entrada"]["properties"]
    leftover = sorted(set(arguments) - set(fields))
    if leftover:
        raise values.ToolError(f"Argumento desconhecido: {', '.join(leftover)}. Valem: {', '.join(fields) or 'nenhum'}.")
    missing = [k for k in f["entrada"]["required"] if arguments.get(k) in (None, "", [])]
    if missing:
        raise values.ToolError(f"Falta: {', '.join(missing)}.")
    return arguments


def call_fn(name, arguments, person=None, client=None, attachment=None, attachments=None) -> str:
    """Roda a ferramenta (as de gravar mudam o inventário pelo Store, que grava, sobe a rev e faz a versão automática)."""
    if name == "como_usar":  # O que o manual diz, com o que está ligado
        question = str((arguments if isinstance(arguments, dict) else {}).get("pergunta") or "").strip()[:500]
        if not question:
            raise values.ToolError("pergunta: o que a pessoa quer saber fazer no InventarIA.")
        return definitions.MANUAL.response(question, assistant_options._options({}))
    a = check_arguments(name, arguments)
    outside = definitions.disabled(name)  # A que saiu da lista (uma chave desligada) diz por quê
    if outside:
        raise values.ToolError(outside)
    who = values._who(person, client)
    if name == "avaliar":  # A IA pesquisa na web, fora da trava do Store
        try:
            return research._rate(a)
        except settings.ApiError as e:
            raise values.ToolError(e.msg) from None
    if name in ("pareceres", "apagar_pesquisa", "recursos", "buscar_recursos", "avaliar_varios", "conferir_novidades"):  # Cada arquivo tem a trava dele
        try:
            return {"pareceres": research._opinions, "apagar_pesquisa": research._delete_research, "recursos": research._features,
                    "buscar_recursos": research._fetch_resources, "avaliar_varios": research._rate_many,
                    "conferir_novidades": research._check_news}[name](a)
        except settings.ApiError as e:
            raise values.ToolError(e.msg) from None
    if name in ("receber_venda", "opcoes", "mudar_opcoes", "apps_novidades", "apps_computador", "fazer_backup"):  # Fora da trava do Store
        try:
            return {"receber_venda": sales._receive_sale, "opcoes": assistant_options._options, "mudar_opcoes": assistant_options._change_options, "apps_novidades": research._apps_news,
                    "apps_computador": research._computer_apps, "fazer_backup": assistant_options._make_backup}[name](a)
        except settings.ApiError as e:
            raise values.ToolError(e.msg) from None
    if name == "agora":  # Quem já está na lista de compras do EconomIA, perguntado fora da trava do Store
        economia.list_behind(economia.running_out_consumables(definitions.NOW_RUNS_OUT), waits=2)
    if name == "indicadores":  # As contas do graficos.py (as da tela Gráficos); lê a taxa do GerencIA, fora da trava do Store
        if a.get("ano") is not None:  # O ano da casa do CorrerIA
            if type(a["ano"]) is not int or not 2000 <= a["ano"] <= 2100:
                raise values.ToolError("ano: use 4 números, como 2026.")
            return values._json(numbers.home_year(a["ano"], a.get("dinheiro") is True))
        return values._json(numbers.indicators(a.get("graficos") is True))
    if name == "marcar_vendido":  # Pode falar com o GerencIA, fora da trava do Store
        try:
            return sales._mark_sold(a, who)
        except settings.ApiError as e:
            raise values.ToolError(e.msg) from None
    if name in ("trazer_de_volta", "juntar_itens"):  # Pode ligar uma opção ou falar com o ResolvIA, fora da trava do Store
        try:
            return assistant_items._bring_back(a) if name == "trazer_de_volta" else assistant_items._merge_all(a, who)
        except settings.ApiError as e:
            raise values.ToolError(e.msg) from None
    if name == "fipe":  # Consulta a internet, fora da trava do Store
        try:
            return assistant_items._fipe(a)
        except settings.ApiError as e:
            raise values.ToolError(e.msg) from None
    if name == "preco_mercado":
        try:
            return research._market_price(a)
        except settings.ApiError as e:
            raise values.ToolError(e.msg) from None
    if name == "cotas":
        return research._quotas()
    if name in ("tarefas_do_item", "criar_tarefa_do_item", "concluir_tarefa_do_item"):  # Falam com o Home Assistant, fora da trava do Store
        try:
            if name == "concluir_tarefa_do_item":
                return assistant_items._complete_item_task(a, who)
            return assistant_items._item_tasks(a) if name == "tarefas_do_item" else assistant_items._create_item_task(a, who)
        except settings.ApiError as e:
            raise values.ToolError(e.msg) from None
    if name == "nota_no_email":  # Fala com o CorrerIA, fora da trava do Store
        try:
            return files._invoice_in_email(a, person)
        except settings.ApiError as e:
            raise values.ToolError(e.msg) from None
    if name == "o_que_ele_usa":  # Fala com o CorrerIA e com o EconomIA, fora da trava do Store
        try:
            return files._what_they_use(a, who)
        except settings.ApiError as e:
            raise values.ToolError(e.msg) from None
    if name in ("cadastrar_por_foto", "anexar_foto", "ler_arquivo", "substituir_por_foto"):  # as que recebem a foto (a leitura por IA fica fora da trava do Store)
        try:
            if name == "substituir_por_foto":
                return consumables._replace_with_photo(a, who, attachment, attachments)
            if name == "cadastrar_por_foto":
                return files._by_photo(a, who, attachment, attachments)
            return files._attach_photo(a, who, attachment, attachments) if name == "anexar_foto" else files._read_file(a, attachment, attachments)
        except settings.ApiError as e:
            raise values.ToolError(e.msg) from None
    try:
        with store.STORE.lock:
            if name == "resumo":
                return overview._summary()
            if name == "agora":
                return overview._now()
            if name == "buscar_itens":
                return overview._fetch(a)
            if name == "ver_item":
                return assistant_items._view(a)
            if name == "anexos":
                return files._attachments(a)
            if name == "novidades":
                return overview._news_items(a)
            if name == "vendas":
                return sales._sales(a)
            if name == "amados_e_odiados":
                return consumables._loved_and_disliked()
            if name == "pilhas":
                return consumables._batteries()
            if name == "gasto_de_luz":
                return consumables._electricity_expense(a)
            if name == "consertar_ou_trocar":
                return research._repair_or_replace(a)
            if name == "apagados":
                return assistant_items._deleted(a)
            does = {"cadastrar_itens": assistant_items._register, "editar_item": assistant_items._edit, "mover_itens": assistant_items._move, "apagar_item": assistant_items._delete,
                   "alterar_itens": assistant_items._update_items, "novo_comodo": rooms._new_room, "comprei": consumables._i_bought, "substituir_consumivel": consumables._substitute, "arquivar_consumivel": consumables._archive, "gosto_consumivel": consumables._taste, "odiar_marca": consumables._dislike_brand, "editar_comodo": rooms._edit_room, "categoria": rooms._category,
                   "por_a_venda": sales._put_on_sale, "desfazer_venda": sales._undo_sale, "apagar_vendido": sales._delete_sold,
                   "duplicar_item": assistant_items._duplicate_item, "tirar_fotos": assistant_items._remove_photos, "ordenar_comodos": rooms._sort_rooms, "conferir_comodo": rooms._check_room}[name]
            return does(a, who)
    except settings.ApiError as e:  # as regras do Store (nome obrigatório, valor, cômodo que não existe…) viram 400 para a IA
        raise values.ToolError(e.msg) from None
