// Os tons do DESIGN.md nos três apps em Lit, no claro e no escuro. O par, nos outros cinco, é o alto do shared/web/parts/common.css.
import { css } from "../../../vendor/lit-all.min.js";

export const tonesStyles = css`
  :host {
    /* o fundo e os cartões são os do tema do Home Assistant (ha-theme.js); os cinzas saem deles e do texto */
    --rv-bg: var(--ha-bg-light, #fafafa);
    --rv-surface: var(--ha-card-light, #ffffff);
    --rv-surface-2: color-mix(in srgb, var(--rv-surface) 95%, var(--rv-text));
    --rv-line: color-mix(in srgb, var(--rv-surface) 91%, var(--rv-text));
    --rv-line-strong: color-mix(in srgb, var(--rv-surface) 81%, var(--rv-text));
    --rv-field-line: color-mix(in srgb, var(--rv-surface) 51%, var(--rv-text)); /* a borda de um campo: 3 de contraste com o cartão e com o fundo */
    --rv-text: #121820;
    --rv-text-2: #3d4754;
    --rv-muted: #5f6977;
    --rv-sel-arrow: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%235f6977' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E"); /* a seta das caixas de seleção, na cor --rv-muted: a mesma dos outros cinco */
    --rv-header-bg: var(--app-header-background-color, var(--rv-bg));
    --rv-header-fg: var(--app-header-text-color, var(--rv-text));
    --rv-late: #c63d2f;
    --rv-on-late: #fff;
    --rv-late-ink: color-mix(in srgb, var(--rv-late) 86%, var(--rv-text)); /* O vermelho como letra em cima do vermelho clarinho: sozinho dava 4,2 */
    --rv-late-soft: color-mix(in srgb, var(--rv-late) 10%, transparent);
    --rv-ok: #0a6a48;
    --rv-ok-soft: color-mix(in srgb, var(--rv-ok) 13%, transparent);
  }
  :host([dark]) {
    --rv-bg: var(--ha-bg-dark, #111111);
    --rv-surface: var(--ha-card-dark, #1c1c1c);
    --rv-field-line: color-mix(in srgb, var(--rv-surface) 63%, var(--rv-text));
    --rv-text: #eef2f6;
    --rv-text-2: #b6bfcb;
    --rv-muted: #8a94a2;
    --rv-sel-arrow: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%238a94a2' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");
    --rv-late: #ff7a6b;
    --rv-on-late: #1a0806; /* branco sobre o coral claro dá 2,8:1 */
    --rv-late-ink: var(--rv-late);
    --rv-late-soft: color-mix(in srgb, var(--rv-late) 14%, transparent);
    --rv-ok: #4cd3a5;
    --rv-ok-soft: color-mix(in srgb, var(--rv-ok) 15%, transparent);
  }
`;
