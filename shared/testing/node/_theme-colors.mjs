// As cores de um tema dos três apps em Lit, lidas do CSS com as contas dele (var e color-mix), para medir o contraste sem abrir a tela.
const luminance = (color) =>
  color
    .slice(0, 3)
    .map((c) => (c / 255 <= 0.03928 ? c / 255 / 12.92 : ((c / 255 + 0.055) / 1.055) ** 2.4))
    .reduce((sum, c, i) => sum + c * [0.2126, 0.7152, 0.0722][i], 0);

export const contrast = (a, b) => (Math.max(luminance(a), luminance(b)) + 0.05) / (Math.min(luminance(a), luminance(b)) + 0.05);

/** «#fff» ou «#c63d2f» → [r, g, b, 1]. */
export const rgb = (hex) => (hex.length === 4 ? [...hex.slice(1)].map((c) => parseInt(c + c, 16)) : [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16))).concat(1);

/** `share` da primeira cor e o resto da segunda. */
export const mix = (a, b, share) => [0, 1, 2].map((i) => a[i] * share + b[i] * (1 - share)).concat(1);

/** O texto dos estilos e o tema → color(nome), [r, g, b, transparência], e over(nome, fundo), a mesma cor por cima de um fundo. */
export function themeColors(css, dark) {
  const plain = css.replace(/\/\*[\s\S]*?\*\/|\$\{[^}]*\}/g, "");
  const blocks = [...plain.matchAll(/:host(\(\[dark\]\))? \{([^{}]*)\}/g)];
  const values = {};
  for (const inDark of dark ? [false, true] : [false])
    for (const [, host, body] of blocks) if (Boolean(host) === inDark) for (const [, name, value] of body.matchAll(/(--[\w-]+): ([^;]+);/g)) values[name] = value;
  const resolve = (value) => {
    if (value === "transparent") return [0, 0, 0, 0];
    const hex = /^(?:var\(--ha-[^,]+, )?(#[0-9a-f]{6}|#[0-9a-f]{3})/i.exec(value);
    if (hex) return rgb(hex[1]);
    const other = /^var\((--[\w-]+)\)$/.exec(value);
    if (other) return resolve(values[other[1]]);
    const mixed = /^color-mix\(in srgb, (.+?) (\d+)%, (.+)\)$/.exec(value);
    if (!mixed) return value.match(/[\d.]+/g).map(Number);
    const [first, second, share] = [resolve(mixed[1]), resolve(mixed[3]), mixed[2] / 100];
    return second[3] ? mix(first, second, share) : [...first.slice(0, 3), share];
  };
  const color = (name) => resolve(values[name]);
  return { color, over: (name, behind) => mix(color(name), behind, color(name)[3]) };
}
