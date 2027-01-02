"""Os Gráficos, o Relatório e a lista no papel: o que cada um mostra a quem pede."""
import re

from data import config, files as data_files
from helpers import dates
from services import charts_economia as charts, list_sheet, numbers, person_view
import settings


def charts_screen(wide, full, who):
    """Os Gráficos e o Relatório da tela, com o SVG pronto na largura do cartão, sem o nome de uma surpresa."""
    cfg = config.load_config()
    return person_view.without_names(charts.to_screen(numbers.charts_data(person_view.hidden(cfg, who)), wide, full), person_view.secrets_for(cfg, who))


def report_pdf(color, ink, items, who):
    """(o PDF do Relatório, o nome do arquivo)."""
    color, ink = (x if re.fullmatch(r"#[0-9a-fA-F]{6}", x) else "" for x in (color.strip(), ink.strip()))
    cfg = person_view.hidden(config.load_config(), who)
    d = numbers.charts_data(cfg)
    return charts.generate_pdf(d, color=color or "#8BD45F", ink=ink, items=items, when=dates.br_date(dates.today_br()), card_list=charts.cards_to_show(cfg, "relatorio")), charts.file_name(d)


def list_pdf(ready, who):
    """(a lista para riscar, o nome do arquivo). ready: só desta lista pronta."""
    cfg = person_view.hidden(config.load_config(), who)
    title = next((x["nome"] for x in cfg.get("listas") or [] if x.get("id") == ready), "Lista de compras")
    return list_sheet.sheet(list_sheet.groups(cfg, data_files.read_json(settings.OFFERS, {}) or {}, ready), title, dates.br_date(dates.today_br())), "lista-de-compras.pdf"
