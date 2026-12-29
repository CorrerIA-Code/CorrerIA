# Navegadores

O que a tela pode usar sem quebrar no celular da casa.

- **Navegadores e WebView do Home Assistant** (padrão web moderno): o piso da família é o **Baseline Widely Available**
  (Chrome/WebView do Android, Safari/WKWebView do iOS e Firefox). Recursos **Newly Available** ou recentes (como
  `content-visibility`, `field-sizing`, `@starting-style`, `closedby`, `popover`, `overscroll-behavior` no backdrop)
  entram só como melhoria progressiva ou protegidos por `@supports` / `CSS.supports` / detecção de recurso, sem quebrar
  a tela onde faltarem. Preferir APIs nativas (`<dialog>`, `replaceChildren()`, `toSorted()`, `structuredClone()`,
  `URLSearchParams`), declarar `<meta name="color-scheme" content="light dark">`, proteger ouvintes de `Enter` contra
  composição de teclado (`!e.isComposing && e.keyCode !== 229`) e usar `loading="lazy"` + `decoding="async"` em miniaturas.
