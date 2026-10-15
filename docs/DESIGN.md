# Design spec

The visual language is **GitHub Primer** (primer.style), not an invented look. Primer is
documented, accessible (contrast-checked light/dark palettes), and fits a technical
"diagnostics dashboard" well. The score ring and audit list follow the pattern of
**Chrome Lighthouse** reports: one score, then a list of audits that expand into
explanation + docs link.

## Colour tokens (`web/app.css`)

| Token | Light | Dark | Primer source |
|---|---|---|---|
| `--bg` | `#ffffff` | `#0d1117` | canvas.default |
| `--bg-subtle` | `#f6f8fa` | `#161b22` | canvas.subtle |
| `--border` | `#d0d7de` | `#30363d` | border.default |
| `--fg` | `#1f2328` | `#e6edf3` | fg.default |
| `--fg-muted` | `#656d76` | `#8b949e` | fg.muted |
| `--accent` (brand) | `#8250df` | `#a371f7` | done.fg (purple) |
| `--link` / `--info` | `#0969da` | `#2f81f7` | accent.fg |
| `--success` | `#1a7f37` | `#3fb950` | success.fg |
| `--attention` | `#9a6700` | `#d29922` | attention.fg |
| `--danger` | `#d1242f` | `#f85149` | danger.fg |

Subtle backgrounds use the matching Primer `*.subtle` values. Purple is the brand accent
(Primer's "done" scale), a nod to the purple accent the setup guides recommend for the Thor UI.
Status colours keep their usual meaning: green = passed, yellow = to improve, red = problem,
blue = note.

## Type & shape

- Font: Primer system stack: `-apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial`.
  Mono: `ui-monospace, SFMono-Regular, … "Liberation Mono"`. No web fonts, so it works offline.
- Sizes: 14px body, 12px meta, 16/20/24px headings, weight 600.
- Radius: 6px controls (Primer), 12px cards. Buttons 32px high (28px small, 40px large).
- Spacing: 4 / 8 / 12 / 16 / 24 / 32.

## Component rules

- **Finding row**: status dot (icon, not colour alone) · title phrased as the goal · severity
  badge only on warn/fail · "inferred" badge when based on an unverified vendor key ·
  click to expand Current/Recommended, Why, How-to, Source link, optional Fix button.
- **Fixes**: always a confirm dialog, then a toast with **Undo**.
- **Coverage card**: left border colour = state; red only when games exist with no emulator.
- **Theme**: follows the OS; the toggle persists the choice (`localStorage thor.theme`).
- **Responsive**: under 900px the sidebar becomes a horizontal tab strip and tiles drop to 2 columns, then 1 under 420px.
- **Accessibility**: focus-visible rings, `aria-current` nav, `aria-expanded` rows, live toast region, Esc closes dialogs, ←/→ move through the tutorial.
