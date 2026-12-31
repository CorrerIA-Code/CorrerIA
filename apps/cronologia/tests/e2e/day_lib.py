# A day in the grid of Mês (Calendário), as a person finds it. The grid shows the month of the chosen day and the edges of its neighbors: with the 28th
# of February chosen, tomorrow opens March, and a March that starts on a Monday leaves today out of it. Then the arrows bring the other month.

async def day_cell(a, name):
    """The cell of Hoje, Amanhã or Ontem in the grid of Mês, going to the month next to it when it is not in this one."""
    cell = a.locator(f".cells .cell[aria-label^='{name}']")
    for way in ("Próximo", "Anterior", "Anterior") if name == "Amanhã" else ("Anterior", "Próximo", "Próximo"):
        if await cell.count():
            break
        await a.locator(f".cal-nav .icon-btn[aria-label='{way}']").click()
        await a.page.wait_for_timeout(500)
    return cell.first
