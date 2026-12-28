"""Ferramentas do InventarIA para o CorrerIA (o WhatsApp e qualquer IA com MCP): ler o inventário e gravar (cadastrar, editar, mover e apagar itens;
criar cômodo). O CorrerIA lista (GET /api/integracao/ferramentas) e chama uma (POST {nome, argumentos, pessoa, cliente}); aqui ficam a lista e as
regras, e as gravações passam pelas mesmas funções da tela (o Store do server.py: o número do item no cômodo, a data do valor, as versões
automáticas). A tela vê a mudança pelo /api/rev, como quando outro aparelho muda algo. Nada de fotos, backups, configurações ou chaves. Só
biblioteca padrão.

Cada ferramenta: {nome, titulo, descricao, entrada (JSON Schema), grava, apaga}. chamar recebe o próprio server.py (srv), para não importar o
servidor daqui, e devolve o texto para a IA; um argumento ruim levanta ErroFerramenta (400)."""
from __future__ import annotations


from data import store
from integrations import economia
from services import numbers
import settings
from assistant import values
from assistant import definitions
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

def conferir_argumentos(nome, argumentos) -> dict:
    """Os argumentos de uma ferramenta: um objeto só com os campos dela (a IA lê o erro e tenta de novo)."""
    f = definitions.POR_NOME.get(str(nome or ""))
    if not f:
        raise LookupError(f"Ferramenta desconhecida: {nome}.")
    if argumentos is None:
        argumentos = {}
    if not isinstance(argumentos, dict):
        raise values.ErroFerramenta("argumentos precisa ser um objeto, como {\"id\": \"sal-003\"}.")
    campos = f["entrada"]["properties"]
    sobra = sorted(set(argumentos) - set(campos))
    if sobra:
        raise values.ErroFerramenta(f"Argumento desconhecido: {', '.join(sobra)}. Valem: {', '.join(campos) or 'nenhum'}.")
    falta = [k for k in f["entrada"]["required"] if argumentos.get(k) in (None, "", [])]
    if falta:
        raise values.ErroFerramenta(f"Falta: {', '.join(falta)}.")
    return argumentos


def chamar(nome, argumentos, pessoa=None, cliente=None, anexo=None, anexos=None) -> str:
    """Roda a ferramenta (as de gravar mudam o inventário pelo Store, que grava, sobe a rev e faz a versão automática)."""
    if nome == "como_usar":  # O que o manual diz, com o que está ligado
        pergunta = str((argumentos if isinstance(argumentos, dict) else {}).get("pergunta") or "").strip()[:500]
        if not pergunta:
            raise values.ErroFerramenta("pergunta: o que a pessoa quer saber fazer no app.")
        return definitions.MANUAL.resposta(pergunta, assistant_options._opcoes({}))
    a = conferir_argumentos(nome, argumentos)
    fora = definitions.desligada(nome)  # A que saiu da lista (uma chave desligada) diz por quê
    if fora:
        raise values.ErroFerramenta(fora)
    quem = values._quem(pessoa, cliente)
    if nome == "avaliar":  # A IA pesquisa na web, fora da trava do Store
        try:
            return research._avaliar(a)
        except settings.ApiError as e:
            raise values.ErroFerramenta(e.msg) from None
    if nome in ("pareceres", "apagar_pesquisa", "recursos", "buscar_recursos", "avaliar_varios", "conferir_novidades"):  # Cada arquivo tem a trava dele
        try:
            return {"pareceres": research._pareceres, "apagar_pesquisa": research._apagar_pesquisa, "recursos": research._recursos,
                    "buscar_recursos": research._buscar_recursos, "avaliar_varios": research._avaliar_varios,
                    "conferir_novidades": research._conferir_novidades}[nome](a)
        except settings.ApiError as e:
            raise values.ErroFerramenta(e.msg) from None
    if nome in ("receber_venda", "opcoes", "mudar_opcoes", "apps_novidades", "apps_computador", "fazer_backup"):  # Fora da trava do Store
        try:
            return {"receber_venda": sales._receber_venda, "opcoes": assistant_options._opcoes, "mudar_opcoes": assistant_options._mudar_opcoes, "apps_novidades": research._apps_novidades,
                    "apps_computador": research._apps_computador, "fazer_backup": assistant_options._fazer_backup}[nome](a)
        except settings.ApiError as e:
            raise values.ErroFerramenta(e.msg) from None
    if nome == "agora":  # Quem já está na lista de compras do EconomIA, perguntado fora da trava do Store
        economia.lista_por_tras(economia.consumiveis_acabando(definitions.AGORA_ACABA), espera=2)
    if nome == "indicadores":  # As contas do graficos.py (as da tela Gráficos); lê a taxa do GerencIA, fora da trava do Store
        if a.get("ano") is not None:  # O ano da casa do CorrerIA
            if type(a["ano"]) is not int or not 2000 <= a["ano"] <= 2100:
                raise values.ErroFerramenta("ano: use 4 números, como 2026.")
            return values._json(numbers.ano_da_casa(a["ano"], a.get("dinheiro") is True))
        return values._json(numbers.indicadores(a.get("graficos") is True))
    if nome == "marcar_vendido":  # Pode falar com o GerencIA, fora da trava do Store
        try:
            return sales._marcar_vendido(a, quem)
        except settings.ApiError as e:
            raise values.ErroFerramenta(e.msg) from None
    if nome in ("trazer_de_volta", "juntar_itens"):  # Pode ligar uma opção ou falar com o ResolvIA, fora da trava do Store
        try:
            return assistant_items._trazer_de_volta(a) if nome == "trazer_de_volta" else assistant_items._juntar(a, quem)
        except settings.ApiError as e:
            raise values.ErroFerramenta(e.msg) from None
    if nome == "fipe":  # Consulta a internet, fora da trava do Store
        try:
            return assistant_items._fipe(a)
        except settings.ApiError as e:
            raise values.ErroFerramenta(e.msg) from None
    if nome == "preco_mercado":
        try:
            return research._preco_mercado(a)
        except settings.ApiError as e:
            raise values.ErroFerramenta(e.msg) from None
    if nome == "cotas":
        return research._cotas()
    if nome in ("tarefas_do_item", "criar_tarefa_do_item", "concluir_tarefa_do_item"):  # Falam com o Home Assistant, fora da trava do Store
        try:
            if nome == "concluir_tarefa_do_item":
                return assistant_items._concluir_tarefa_do_item(a, quem)
            return assistant_items._tarefas_do_item(a) if nome == "tarefas_do_item" else assistant_items._criar_tarefa_do_item(a, quem)
        except settings.ApiError as e:
            raise values.ErroFerramenta(e.msg) from None
    if nome == "nota_no_email":  # Fala com o CorrerIA, fora da trava do Store
        try:
            return files._nota_no_email(a, pessoa)
        except settings.ApiError as e:
            raise values.ErroFerramenta(e.msg) from None
    if nome == "o_que_ele_usa":  # Fala com o CorrerIA e com o EconomIA, fora da trava do Store
        try:
            return files._o_que_ele_usa(a, quem)
        except settings.ApiError as e:
            raise values.ErroFerramenta(e.msg) from None
    if nome in ("cadastrar_por_foto", "anexar_foto", "ler_arquivo", "substituir_por_foto"):  # as que recebem a foto (a leitura por IA fica fora da trava do Store)
        try:
            if nome == "substituir_por_foto":
                return consumables._substituir_por_foto(a, quem, anexo, anexos)
            if nome == "cadastrar_por_foto":
                return files._por_foto(a, quem, anexo, anexos)
            return files._anexar_foto(a, quem, anexo, anexos) if nome == "anexar_foto" else files._ler_arquivo(a, anexo, anexos)
        except settings.ApiError as e:
            raise values.ErroFerramenta(e.msg) from None
    try:
        with store.STORE.lock:
            if nome == "resumo":
                return overview._resumo()
            if nome == "agora":
                return overview._agora()
            if nome == "buscar_itens":
                return overview._buscar(a)
            if nome == "ver_item":
                return assistant_items._ver(a)
            if nome == "anexos":
                return files._anexos(a)
            if nome == "novidades":
                return overview._novidades(a)
            if nome == "vendas":
                return sales._vendas()
            if nome == "amados_e_odiados":
                return consumables._amados_e_odiados()
            if nome == "pilhas":
                return consumables._pilhas()
            if nome == "gasto_de_luz":
                return consumables._gasto_de_luz(a)
            if nome == "consertar_ou_trocar":
                return research._consertar_ou_trocar(a)
            if nome == "apagados":
                return assistant_items._apagados(a)
            faz = {"cadastrar_itens": assistant_items._cadastrar, "editar_item": assistant_items._editar, "mover_itens": assistant_items._mover, "apagar_item": assistant_items._apagar,
                   "alterar_itens": assistant_items._alterar_itens, "novo_comodo": rooms._novo_comodo, "comprei": consumables._comprei, "substituir_consumivel": consumables._substituir, "arquivar_consumivel": consumables._arquivar, "gosto_consumivel": consumables._gosto, "odiar_marca": consumables._odiar_marca, "editar_comodo": rooms._editar_comodo, "categoria": rooms._categoria,
                   "por_a_venda": sales._por_a_venda, "desfazer_venda": sales._desfazer_venda, "apagar_vendido": sales._apagar_vendido,
                   "duplicar_item": assistant_items._duplicar_item, "tirar_fotos": assistant_items._tirar_fotos, "ordenar_comodos": rooms._ordenar_comodos, "conferir_comodo": rooms._conferir_comodo}[nome]
            return faz(a, quem)
    except settings.ApiError as e:  # as regras do Store (nome obrigatório, valor, cômodo que não existe…) viram 400 para a IA
        raise values.ErroFerramenta(e.msg) from None
