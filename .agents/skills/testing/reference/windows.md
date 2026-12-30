# Numa máquina nova e no Windows

**Numa máquina nova**:

- O Node 24 ou mais novo; o `tools/build.py` instala sozinho o que monta as telas em Lit (`npm ci`, na raiz).
- Para os visuais: `pip install playwright tzdata` e `python -m playwright install chromium`. O `tzdata` traz os fusos
  (o `America/Sao_Paulo`): o Python do Windows não tem, e todo teste que usa o fuso cai com `ZoneInfoNotFoundError`
  (no CronologIA, 10 scripts caíam só por isso).
- No Windows, o `python3` que os `run.sh` chamam (pelo Git Bash) pode ser outro Python, como o da Microsoft Store, diferente do
  `python`: instale nos dois (`python3 -m pip install playwright tzdata` e `python3 -m playwright install chromium`).
- No Windows, o console e o `open()` sem `encoding` são cp1252: rode com `PYTHONIOENCODING=utf-8` e `PYTHONUTF8=1` (o `run.sh` do
  CronologIA já põe).
- Num computador em uso, `ONE_BROWSER=1` faz a régua abrir um navegador de cada vez, e `SCREEN_READER=only` mede só o leitor de tela e o Tab.
- O WebKit do Playwright abre no Windows; o Firefox pode não abrir («configuração lado a lado»): esse, só o GitHub prova.
- **O que só falha no Windows e passa no GitHub (Linux)**: a permissão 600 dos arquivos, o `os.uname`, o `time.tzset`, o `pdftotext`, o
  caminho absoluto sem `file://` num `import` do Node, o microfone de mentira do Chromium, a porta ocupada (aqui, dois programas abrem a mesma) e o que procura o `supervisor`
  (o Windows leva uns 10 segundos para dizer que o nome não existe). Antes de achar que uma mudança quebrou
  um teste, compare com um worktree do HEAD.
- Os visuais de dois apps nunca ao mesmo tempo, nem de duas pessoas ou IAs: o `run.sh` de cada um derruba os servidores dos apps
  entre um script e outro e usa as mesmas portas. Os servidores de teste que sobram são encerrados.
- «Não consegui gravar … EPERM», com os apps ligados: dois mexeram no mesmo arquivo na mesma hora. No Home Assistant não acontece.
