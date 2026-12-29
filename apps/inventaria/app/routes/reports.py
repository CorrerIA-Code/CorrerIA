"""Rotas: o relatório, o do seguro e as etiquetas."""
import json
import os
import re
import tempfile
from datetime import datetime

from reports import room_label
from services import charts_inventaria as graficos
from reports import report_inventaria as relatorio
from services import insurance
from data import backup, store
from helpers import dates, text_inventaria as text
from integrations import gerencia, home_assistant, notify, web_pages
from services import attachments as services_attachments, enabled, numbers, photos
import settings
from assistant import definitions_inventaria as definitions
from shared.late_call import depois


def r_relatorio_notas(h, query):
    """As notas anexadas que já têm a cópia menor (o Relatório para o seguro): a tela faz as que faltam."""
    with store.STORE.lock:
        uso = store.STORE.anexos_em_uso()
    h.send_json({"prontas": sorted(f for f in uso if os.path.isfile(services_attachments.nota_menor(f)))})


def r_relatorio_seguro(h, query):
    """Mais > Relatório > Filtros > Para o seguro > Baixar PDF (insurance.py): os itens da casa a partir de min reais
     e as notas anexadas (com os Anexos ligados). O arquivo é feito no tmp e mandado aos poucos."""
    backup.exigir_dados()
    um = lambda k: (query.get(k) or [""])[0]  # noqa: E731
    try:
        minimo = int(um("min") or insurance.MINIMO)
    except ValueError:
        minimo = 0
    if not 1 <= minimo <= insurance.MAXIMO:
        raise settings.ApiError(400, "A partir de: um valor de R$ 1 a R$ 10.000.000.")
    with store.STORE.lock:
        rooms, items = enabled.visible_data(consumiveis=False)
        salas = {r["id"]: r["name"] for r in rooms if not r.get("kind")}
        items = json.loads(json.dumps([i for i in items if i.get("room") in salas]))
        cod = {i["id"]: store.STORE.tag(i) for i in items}
    cheio = None
    if enabled.deprec_enabled():  # o valor de hoje, como na tela
        taxas, cheio = gerencia.gerencia_taxas(), {i["id"]: float(i.get("value") or 0) for i in items}
        for i in items:
            i["value"] = round(enabled.item_hoje(i, taxas), 2)
    d = insurance.dados(items, lambda i: (cod[i["id"]], salas[i["room"]]), minimo, agora=datetime.now(), cheio=cheio, site=web_pages.site_of,
                     notas=(depois(definitions, "notas_de")) if services_attachments.anexos_enabled() else lambda i: [])
    fd, tmp = tempfile.mkstemp(dir=settings.TMP_DIR, prefix="upload-", suffix=".pdf")  # o que sobrar (o app caiu no meio) sai no cleanup_uploads
    try:
        with os.fdopen(fd, "wb") as f:
            insurance.gravar(f, d, um("cor"), um("tinta"), photos.caminho_foto, lambda a: services_attachments.nota_menor(a) if os.path.isfile(services_attachments.nota_menor(a)) else None)
        h.send_disco(tmp, "application/pdf", insurance.nome_arquivo(d))
    finally:
        os.unlink(tmp)


def r_relatorio_pdf(h, query):
    """O relatório do inventário como arquivo (o app do Home Assistant no Android não imprime a página). fotos=0: sem as fotos; itens=0: sem
    as tabelas de cada cômodo; consumiveis=1: com os consumíveis; cor e tinta: a cor do app e a do texto em destaque. Os cartões na Ordem
    dos cartões do Relatório, sem os escondidos."""
    backup.exigir_dados()
    um = lambda k, padrao="": (query.get(k) or [padrao])[0]  # noqa: E731
    fotos, itens = um("fotos", "1") != "0", um("itens", "1") != "0"
    mostrar_cons = um("consumiveis", "0") == "1"
    tem_cons = enabled.consumiveis_enabled()
    with store.STORE.lock:
        rooms, items = enabled.visible_data(consumiveis=False)  # o relatório do patrimônio
        cons_room, cons_items, cons_cats = None, [], {}
        if tem_cons:
            t_rooms, t_items = enabled.visible_data(consumiveis=True)
            cons_room = next((r for r in t_rooms if r.get("kind") == "consumiveis"), None)
            if cons_room:
                cons_items = [i for i in t_items if i.get("room") == cons_room["id"] and not i.get("archived")]
            cons_cats = {c["id"]: c["name"] for c in store.STORE.cons_cats()}
        rooms, items, cats, cores = json.loads(json.dumps(rooms)), json.loads(json.dumps(items)), store.STORE.cat_map(), store.STORE.cat_cores()
        cons_room, cons_items = json.loads(json.dumps(cons_room)), [{**it, "fim": dates.fim_txt(it)} for it in json.loads(json.dumps(cons_items))]
    novos = graficos.para_pdf(numbers.graficos_ctx())  # Os gráficos que levam a uma ação, os da tela
    hoje = enabled.deprec_enabled()
    if hoje:  # o valor de hoje, só no relatório (a cópia): o gravado não muda
        taxas = gerencia.gerencia_taxas()
        for it in items:
            it["value"] = round(enabled.item_hoje(it, taxas), 2)
    d = relatorio.dados(rooms, items, cats, zonas=enabled.zones_enabled(), fotos=fotos, hoje=hoje, cores=cores, itens=itens,
                        consumiveis=cons_items if cons_items else None, cons_room=cons_room, cons_cats=cons_cats, mostrar_cons=mostrar_cons,
                        novos=novos, cartoes=graficos.graficos_a_mostrar(store.STORE.settings, graficos.REL_CARTOES, "relatorio"))

    def ler(nome):
        p = photos.caminho_foto(nome)
        if p:
            with open(p, "rb") as f:
                return f.read()
        return None
    body = relatorio.gerar_pdf(d, cor=um("cor"), tinta=um("tinta"), ler_foto=ler)
    return h.send_bytes(200, body, "application/pdf", {"Content-Disposition": f'attachment; filename="{relatorio.nome_arquivo(d)}"', "Cache-Control": "no-store"})


def r_etiqueta(h, query):
    """A janela Imprimir etiqueta: os endereços para o QR Code; fora do Home Assistant, nenhum."""
    h.send_json({"enderecos": home_assistant.enderecos_do_ha((query.get("aqui") or [""])[0]) if notify.ingress_path() else []})


def r_etiqueta_pdf(h, query):
    """As etiquetas em PDF. comodo: o id; zona: uma ou mais (sem nenhuma, ou com inteiro=1, a do cômodo todo); tamanho: pequena, media ou
    grande; quantas: de cada uma; endereco: o do Home Assistant (um dos da r_etiqueta)."""
    backup.exigir_dados()
    um = lambda k, padrao="": (query.get(k) or [padrao])[0]  # noqa: E731
    tamanho, base = um("tamanho", "media"), room_label.endereco_limpo(um("endereco"))
    if tamanho not in room_label.TAMANHOS:
        raise settings.ApiError(400, "Escolha o tamanho da etiqueta.")
    if not base or not notify.ingress_path():
        raise settings.ApiError(400, "Falta o endereço do Home Assistant para o QR Code. Abra a janela da etiqueta de novo.")
    pedidas = query.get("zona") or []
    with store.STORE.lock:
        room = store.STORE.room(um("comodo"))
        if not room or room.get("kind"):
            raise settings.ApiError(404, "Este cômodo não existe mais.")
        nome, codigo, rid = str(room["name"]), str(room.get("code") or ""), str(room["id"])
        zonas = {str(i["zone"]) for i in store.STORE.data["items"] if i.get("room") == rid and i.get("zone")}
    achadas = [z if z in zonas else next((n for n in sorted(zonas) if text.fold(n) == text.fold(z)), None) for z in pedidas]
    if None in achadas:
        raise settings.ApiError(404, "Esta zona não existe mais neste cômodo.")
    todas = ([{"nome": nome, "codigo": codigo, "url": room_label.link(base, notify.ingress_path(), rid)}] if not pedidas or um("inteiro") == "1" else [])
    for z in dict.fromkeys(achadas):
        todas.append({"nome": z, "comodo": nome, "codigo": codigo, "url": room_label.link(base, notify.ingress_path(), rid, z)})
    quantas = um("quantas", "1")
    if not re.fullmatch(r"[0-9]{1,3}", quantas) or not 1 <= int(quantas) * len(todas) <= room_label.MAX:
        raise settings.ApiError(400, f"Escolha de 1 a {room_label.MAX} etiquetas por vez.")
    body = room_label.gerar_pdf(todas, tamanho, int(quantas))
    arq = re.sub(r"[^a-z0-9]+", "-", text.fold(nome if len(todas) > 1 else todas[0]["nome"])).strip("-") or "comodo"
    return h.send_bytes(200, body, "application/pdf", {"Content-Disposition": f'attachment; filename="etiqueta-{arq}.pdf"', "Cache-Control": "no-store"})
