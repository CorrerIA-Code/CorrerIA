"""A nota fiscal lida: guardar, juntar, dispensar e lançar o gasto."""
import json
import os
import re
import secrets
import threading
import time

from services import separada
from data import clean, store
from helpers import text
from integrations import correria_browser, economia, gerencia
from services import enabled, news
import settings
from integrations import codigo_barras


def _nfce_cache_ler(chave):
    ch = re.sub(r"\D", "", str(chave or ""))
    if len(ch) != 44:
        return None
    with settings._NFCE_CACHE_LOCK:
        try:
            with open(settings.NFCE_CACHE_FILE, encoding="utf-8") as f:
                dados = json.load(f)
        except (OSError, ValueError):
            return None
        if not isinstance(dados, dict):
            return None
        reg = dados.get(ch)
        nota = reg.get("nota") if isinstance(reg, dict) else None
        if not isinstance(nota, dict) or not isinstance(nota.get("itens"), list) or not nota["itens"]:
            return None
        out = json.loads(json.dumps(nota, ensure_ascii=False))
        for it in out["itens"]:  # Uma nota lida antes desta versão pode ter o IMEI no nome
            if isinstance(it, dict):
                it.update({k: text.sem_ids(it[k]) or "Item da nota" for k in ("nome", "nome_original") if it.get(k)})
        codigo_barras.aplicar_cache_ean(out.get("itens") or [], settings.EAN_CACHE_FILE)
        return {**out, **_nfce_marcas(reg)}


def _nfce_marcas(reg) -> dict:
    """O que a tela precisa saber de uma nota guardada: já lançada no GerencIA (quando e quanto); Os itens já entraram aqui, mas o gasto não entrou
    lá (falta_gasto; Gasto_duvida, quando ele pode ter entrado); Quando os itens entraram e quais (lancado_inventario)."""
    return {**({"lancado_gerencia": dict(reg["lancado_gerencia"])} if isinstance(reg.get("lancado_gerencia"), dict) else {}),
            **({"lancado_inventario": dict(reg["lancado_inventario"])} if isinstance(reg.get("lancado_inventario"), dict) else {}),
            **({"compra": reg["compra"]} if reg.get("compra") else {}), **_nfce_falta(reg)}


def _nfce_falta(reg) -> dict:
    """Com o número da compra (compra: foi e ficou sem resposta), lançar de novo não repete: não há o que conferir lá."""
    return {k: True for k in ("falta_gasto", "gasto_duvida") if reg.get(k) and not (k == "gasto_duvida" and reg.get("compra"))}


def _nfce_cache_gravar(nota) -> dict:
    """Guarda a nota lida e devolve as marcas de quando ela já tinha passado por aqui."""
    if not isinstance(nota, dict):
        return {}
    ch = re.sub(r"\D", "", str(nota.get("chave") or ""))
    if len(ch) != 44 or not nota.get("itens"):
        return {}
    copia = json.loads(json.dumps({**nota, "ean_achados": 0}, ensure_ascii=False))
    copia.pop("lancado_gerencia", None), copia.pop("lancado_inventario", None)
    eans_novo = sum(1 for i in copia.get("itens") or [] if isinstance(i, dict) and i.get("ean"))
    with settings._NFCE_CACHE_LOCK:
        try:
            with open(settings.NFCE_CACHE_FILE, encoding="utf-8") as f:
                dados = json.load(f)
            if not isinstance(dados, dict):
                dados = {}
        except (OSError, ValueError):
            dados = {}
        reg_ant = dados.get(ch) if isinstance(dados.get(ch), dict) else {}
        ant = reg_ant.get("nota") if isinstance(reg_ant.get("nota"), dict) else None
        lanc_ant = reg_ant.get("lancado_gerencia") if isinstance(reg_ant.get("lancado_gerencia"), dict) else None
        inv_ant = reg_ant.get("lancado_inventario") if isinstance(reg_ant.get("lancado_inventario"), dict) else None
        eans_ant = sum(1 for i in (ant.get("itens") or []) if isinstance(i, dict) and i.get("ean")) if isinstance(ant, dict) else -1
        if eans_ant <= eans_novo:
            novo_reg = {"em": int(time.time()), "nota": copia}
            if lanc_ant:
                novo_reg["lancado_gerencia"] = lanc_ant
            if inv_ant:
                novo_reg["lancado_inventario"] = inv_ant
            novo_reg.update({k: reg_ant[k] for k in ("falta_gasto", "gasto_duvida", "compra") if reg_ant.get(k)})
            dados[ch] = novo_reg
            if len(dados) > 100:
                ord_k = sorted(dados.items(), key=lambda kv: int((kv[1] or {}).get("em") or 0), reverse=True)
                dados = dict(ord_k[:100])
            try:
                os.makedirs(os.path.dirname(settings.NFCE_CACHE_FILE), exist_ok=True)
                tmp = f"{settings.NFCE_CACHE_FILE}.{os.getpid()}.tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(dados, f, ensure_ascii=False)
                os.replace(tmp, settings.NFCE_CACHE_FILE)
            except OSError:
                pass
        return _nfce_marcas(reg_ant)


def _nfce_cache_atualizar(chave, campos):
    ch = re.sub(r"\D", "", str(chave or ""))
    if len(ch) != 44:
        return
    with settings._NFCE_CACHE_LOCK:
        try:
            with open(settings.NFCE_CACHE_FILE, encoding="utf-8") as f:
                dados = json.load(f)
            if not isinstance(dados, dict):
                dados = {}
        except (OSError, ValueError):
            dados = {}
        reg = dados.get(ch) if isinstance(dados.get(ch), dict) else {"em": int(time.time()), "nota": {}}
        reg.update(campos)
        dados[ch] = reg
        try:
            os.makedirs(os.path.dirname(settings.NFCE_CACHE_FILE), exist_ok=True)
            tmp = f"{settings.NFCE_CACHE_FILE}.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(dados, f, ensure_ascii=False)
            os.replace(tmp, settings.NFCE_CACHE_FILE)
        except OSError:
            pass


def _nfce_cache_mesclar_itens(chave, indices, itens_novos):
    """Persiste no backup da nota os nomes, destinos, categorias e flags EAN/IA já identificados."""
    ch = re.sub(r"\D", "", str(chave or ""))
    if len(ch) != 44 or not isinstance(itens_novos, list) or not itens_novos:
        return
    with settings._NFCE_CACHE_LOCK:
        try:
            with open(settings.NFCE_CACHE_FILE, encoding="utf-8") as f:
                dados = json.load(f)
        except (OSError, ValueError):
            return
        if not isinstance(dados, dict) or not isinstance(dados.get(ch), dict):
            return
        nota = dados[ch].get("nota")
        lista = nota.get("itens") if isinstance(nota, dict) and isinstance(nota.get("itens"), list) else None
        if not lista:
            return
        mudou = False
        for pos, it in enumerate(itens_novos):
            if not isinstance(it, dict):
                continue
            orig_idx = indices[pos] if isinstance(indices, list) and pos < len(indices) and isinstance(indices[pos], int) else pos
            if not (0 <= orig_idx < len(lista)) or not isinstance(lista[orig_idx], dict):
                continue
            alvo = lista[orig_idx]
            for k in ("nome", "ean", "ean_achado", "ean_fonte", "ia_achado", "cat", "destino", "marca"):
                if k in it and it[k] not in (None, ""):
                    alvo[k] = it[k]
                    mudou = True
        if not mudou:
            return
        try:
            os.makedirs(os.path.dirname(settings.NFCE_CACHE_FILE), exist_ok=True)
            tmp = f"{settings.NFCE_CACHE_FILE}.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(dados, f, ensure_ascii=False)
            os.replace(tmp, settings.NFCE_CACHE_FILE)
        except OSError:
            pass


def _nfce_cache_marcar_gerencia(chave, resumo, compra=""):
    _nfce_cache_atualizar(chave, {"lancado_gerencia": {"em": int(time.time()), "resumo": str(resumo or "")[:160], **({"compra": compra} if compra else {})},
                                  "falta_gasto": False, "gasto_duvida": False, "compra": ""})


def _nfce_cache_marcar_inventario(chave, n_cons, n_itens, linhas=(), gasto=False):
    """Linhas, os nomes que entraram, como estão na nota: lida de novo, ela diz quando entrou e quais. Somam com os
    da vez de antes (a pessoa volta só para o que faltou). Gasto, quando ele vai ao GerencIA em seguida: se o app parar no
    meio, a nota continua nas Pendentes, para conferir lá."""
    antes = ((_nfce_cache_ler(chave) or {}).get("lancado_inventario") or {}).get("linhas") or []
    _nfce_cache_atualizar(chave, {"lancado_inventario": {
        "em": int(time.time()), "consumiveis": int(n_cons), "itens": int(n_itens),
        "linhas": list(dict.fromkeys([*antes, *(str(x)[:160] for x in linhas if x)]))[:240]}, "dispensada": False,
        **({"falta_gasto": True, "gasto_duvida": True} if gasto else {})})


_NFCE_PEND = [None, []]  # o arquivo lido por último e as pendentes dele: o /api/rev pergunta a cada 30 s


def _nfce_pendentes():
    """As notas guardadas que ainda não foram lançadas no InventarIA nem dispensadas, da lida por último à mais antiga. Também a que já entrou aqui,
    mas cujo gasto não entrou no GerencIA (falta_gasto)."""
    with settings._NFCE_CACHE_LOCK:
        try:
            s = os.stat(settings.NFCE_CACHE_FILE)
            arq = (settings.NFCE_CACHE_FILE, s.st_ino, s.st_mtime_ns, s.st_size)
            if _NFCE_PEND[0] == arq:
                return [dict(x) for x in _NFCE_PEND[1]]
            with open(settings.NFCE_CACHE_FILE, encoding="utf-8") as f:
                dados = json.load(f)
        except (OSError, ValueError):
            return []
        if not isinstance(dados, dict):
            return []
        out = []
        for ch, reg in dados.items():
            if not isinstance(reg, dict) or reg.get("dispensada") or (reg.get("lancado_inventario") and not reg.get("falta_gasto")):
                continue
            nota = reg.get("nota")
            if not isinstance(nota, dict) or not isinstance(nota.get("itens"), list) or not nota["itens"]:
                continue
            out.append({
                "chave": str(ch),
                "emitente": str(nota.get("emitente") or "Estabelecimento"),
                "data": str(nota.get("data") or ""),
                "total": round(float(nota.get("total") or 0), 2),
                "qtd_itens": len(nota["itens"]),
                "modelo": str(nota.get("modelo") or ""),
                "em": int(reg.get("em") or 0),
                "lancado_gerencia": bool(reg.get("lancado_gerencia")),
                **_nfce_falta(reg),
            })
        out.sort(key=lambda x: x["em"], reverse=True)
        _NFCE_PEND[:] = [arq, out[:30]]
        return [dict(x) for x in out[:30]]


def notas_por_lancar() -> list:
    """As da
    janela da Nota fiscal, para o cartão e o número do Agora e a ferramenta agora. Com os itens da casa e os consumíveis
    desligados não há Nota fiscal: nenhuma."""
    return _nfce_pendentes() if enabled.itens_enabled() or enabled.consumiveis_enabled() else []


def _nfce_foto_do_item(raw) -> dict:
    """A foto do produto que a tela já guardou (api/photos), se ela existe aqui."""
    f = raw.get("foto")
    return {"photos": [f]} if isinstance(f, str) and clean.photo_exists(f) else {}


def nota_categorias() -> dict:
    """A categoria do GerencIA que a pessoa escolheu para cada produto (o separada.chaves)."""
    v = store.STORE.settings.get("nota_categorias")
    return v if isinstance(v, dict) else {}


def _nfce_gasto_separado(ger, payload, total, parcelas, antes, chave_n) -> dict:
    """IN-V01: o gasto direto no GerencIA, um lançamento para cada categoria, todos da mesma compra. O número da compra fica
    na nota antes de ir: sem a resposta, o de antes sai (se entrou) e vai de novo, sem repetir. Guarda o que a pessoa escolheu."""
    info = gerencia.gerencia_recebe()
    if not info:
        raise settings.ApiError(409, settings.GERENCIA_NAO_COMPARTILHA)
    linhas = [p for p in (ger.get("partes") if isinstance(ger.get("partes"), list) else [])[:500] if isinstance(p, dict)]
    partes = separada.somar([(str(p.get("categoria") or "")[:80], p.get("valor")) for p in linhas], total) or [{"categoria": payload.get("categoria", ""), "valor": total}]
    compra, tirou = antes or "nf-" + secrets.token_hex(8), not antes
    mudo = correria_browser.GASTO_DE_NOVO if _nfce_cache_ler(chave_n) else correria_browser.GASTO_DUVIDA
    _nfce_cache_atualizar(chave_n, {"compra": compra})
    try:
        if antes:
            gerencia.gerencia_mandar(info, economia.GERENCIA_DESFAZER, {"id": "compra:" + compra}, mudo)
            tirou = True
        gerencia.gerencia_mandar(info, info["recebimentos"], {
            "compra": compra, "descricao": payload["descricao"], "data": payload.get("data") or news.news_today().isoformat(), "valor": total, "conta": payload.get("conta", ""),
            "cartao": payload["cartao"], "parcelas": parcelas, "obs": payload["obs"], "partes": partes}, mudo)
    except settings.ApiError as e:
        if tirou and not e.demorou:  # ele respondeu que não, ou o pedido nem saiu: não há nada desta compra no GerencIA
            _nfce_cache_atualizar(chave_n, {"compra": ""})
        raise
    escolhas = [({"nome_original": text.sem_ids(str(p.get("nome_original") or p.get("nome") or "")[:200]), "ean": p.get("ean")}, str(p.get("categoria") or "")[:80])
                for p in linhas if p.get("escolha") is True]
    if escolhas:
        with store.STORE.lock:
            store.STORE.settings["nota_categorias"] = separada.lembrar(nota_categorias(), escolhas)
            store.STORE.save_settings()
    return {"gerencia_compra": compra, "gerencia_partes": partes}


def _nfce_lancar_gasto(ger, emitente, data_n, modelo, chave_n, duvida=False) -> dict:
    """Lança no GerencIA, pelo CorrerIA, o gasto que a pessoa conferiu (ger). Devolve gerencia_ok com o resumo, ou gerencia_erro com o motivo. O que
    não entrou fica marcado na nota guardada (falta_gasto): ela continua nas Pendentes de lançamento até o gasto entrar ou a pessoa dispensar. Com
    gasto_duvida, quando ele pode ter entrado (agora ou, com duvida, da vez de antes)."""
    try:
        desc_g = " ".join(str(ger.get("descricao") or emitente or "Compra").split())[:120]
        val_tot = round(float(ger.get("valor") or 0), 2)
        if val_tot <= 0:
            raise ValueError("Informe um valor maior que zero para lançar no GerencIA.")
        cartao_g = bool(ger.get("cartao"))
        parc_g = max(1, min(120, int(ger.get("parcelas") or 1))) if cartao_g else 1
        val_env = round(val_tot / parc_g, 2) if parc_g >= 2 else val_tot
        data_iso = ""
        m_dt = re.match(r"^(\d{2})/(\d{2})/(\d{4})", data_n)
        if m_dt:
            data_iso = f"{m_dt.group(3)}-{m_dt.group(2)}-{m_dt.group(1)}"
        elif re.match(r"^\d{4}-\d{2}-\d{2}", data_n):
            data_iso = data_n[:10]
        obs_partes = ["NF-e" if modelo == "55" else "NFC-e"]
        if len(chave_n) == 44:
            obs_partes.append(f"Chave {chave_n}")
        payload_g = {"descricao": desc_g, "valor": val_env, "cartao": cartao_g, "obs": " · ".join(obs_partes)}
        if data_iso:
            payload_g["data"] = data_iso
        if str(ger.get("conta") or "").strip():
            payload_g["conta"] = str(ger.get("conta")).strip()[:80]
        if str(ger.get("categoria") or "").strip():
            payload_g["categoria"] = str(ger.get("categoria")).strip()[:80]
        if parc_g >= 2:
            # O total vai junto, para o GerencIA dividir com a sobra na última parcela (R$ 100,00 em 3 vezes), quando o CorrerIA e ele souberem ler;
            # até lá, vale o valor de cada uma
            payload_g["parcelas"], payload_g["valor_total"] = parc_g, val_tot
        compra = (_nfce_cache_ler(chave_n) or {}).get("compra") or ""
        if (gerencia.separada_on() or compra) and gerencia.gerencia_separa():
            feito = _nfce_gasto_separado(ger, payload_g, val_tot, parc_g, compra, chave_n)
        else:
            # o CorrerIA espera o GerencIA por 15 s: um pouco mais aqui, para ouvir dele o que aconteceu
            r_g = correria_browser.correria_chrome_chamar("POST", "/api/central/gerencia/lancar", payload_g, timeout=20)
            feito = {"gerencia_texto": str((r_g or {}).get("texto") or "")}
        val_fmt = "R$ " + f"{val_tot:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        forma_txt = (f"Cartão de crédito ({parc_g}x)" if parc_g >= 2 else "Cartão de crédito") if cartao_g else "À vista"
        resumo_g = f"{val_fmt} · {forma_txt}"
        _nfce_cache_marcar_gerencia(chave_n, resumo_g, feito.get("gerencia_compra"))
        return {"gerencia_ok": True, "gerencia_resumo": resumo_g, **feito}
    except (settings.ApiError, ValueError, TypeError) as e:
        msg = str(getattr(e, "msg", None) or e)
        demorou = getattr(e, "demorou", False) or "não respondeu a tempo" in msg
        _nfce_cache_atualizar(chave_n, {"falta_gasto": True, "gasto_duvida": demorou or duvida})
        if demorou:  # pode ter entrado lá: a tela não diz que não
            return {"gerencia_ok": False, "gerencia_duvida": True, "gerencia_erro": msg if msg == correria_browser.GASTO_DE_NOVO else correria_browser.GASTO_DUVIDA}
        if getattr(e, "status", 0) == 503:
            msg = correria_browser.GASTO_SEM_CORRERIA
        elif getattr(e, "status", 0) == 409 and not correria_browser.correria_chrome_info():
            msg = "Ligue o CorrerIA em Configurações › Integrações e lance de novo."
        return {"gerencia_ok": False, "gerencia_erro": msg}


_GASTO_TRAVA = threading.Lock()
