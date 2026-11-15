# TailorAI — Design Tokens & Visual Identity

> **Visual Reference:** Precision Dark Engineering Console inspired by [example.webp](./example.webp) (surfaces, card geometry, pill controls, sparkline KPIs, and nested operational sub-cards), adapted to TailorAI QuantLab without purple slop.

## 1. Aesthetic Direction & Section Accents

- **Theme:** Ultra-deep dark high-contrast console. Crisp `1px` borders instead of heavy drop shadows.
- **Section Differentiation:** Both sections share the same dark surfaces and geometry, distinguished by their primary interactive accent:
  - **Tailor-Fit (`fit`):** Cyan / Sky — primary `#0EA5E9`, bright `#38BDF8`
  - **Suite (`suite`):** Cobalt Blue — primary `#2563EB`, bright `#60A5FA`

## 2. Color Tokens

### Surfaces & Borders
| Token | Hex | Usage |
|---|---|---|
| `--bg-canvas` | `#0B0D12` | App background & main viewport |
| `--bg-sidebar` | `#0E1118` | Persistent left sidebar & top utility bar |
| `--bg-surface` | `#131722` | Primary dashboard cards & panels |
| `--bg-elevated` | `#181D2A` | Nested sub-cards, pill controls, inputs, tooltips |
| `--border-subtle` | `#1E2433` | Card borders, table dividers, chart gridlines |
| `--border-hover` | `#2D364D` | Interactive hover border |

### Text
| Token | Hex | Usage |
|---|---|---|
| `--text-primary` | `#F8FAFC` | Headings, primary metrics, active labels |
| `--text-secondary` | `#94A3B8` | Descriptions, inactive nav items, table headers |
| `--text-muted` | `#64748B` | Timestamps, axis ticks, secondary metadata |

### Semantic Status
| Token | Hex | Usage |
|---|---|---|
| `--status-success` | `#10B981` | Profit, positive delta, passed checks, healthy GPU |
| `--status-warning` | `#F59E0B` | Near-limit VRAM, elevated latency, warnings |
| `--status-danger` | `#EF4444` | Loss, negative delta, OOM, failed tests |
| `--status-info` | `#38BDF8` | Active SSE stream, running job |

## 3. Typography & Numeric Discipline

- **UI Font:** `IBM Plex Sans` (`400`, `500`, `600`)
- **Data / Code Font:** `JetBrains Mono` (`400`, `500`, `600`)
- **Mandatory `tabular-nums`:** Every price, P&L, percentage, latency, VRAM count, and table numeric cell uses `font-variant-numeric: tabular-nums`.
- **Scale:**
  - Page `h1`: `22px–24px`, `font-semibold`, `tracking-tight`
  - Hero KPI value: `28px–32px`, `font-semibold`, `tabular-nums`
  - Card KPI value: `24px`, `font-semibold`, `tabular-nums`
  - Card title: `14px–15px`, `font-semibold`
  - Body / Table cell: `13px–14px`
  - Metadata / Pills: `11px–12px` (never tracked-out `ALL CAPS` eyebrows)

## 4. Shapes, Radius & Layout Patterns

- **Main Cards & Highlight Panels:** `16px` (`rounded-2xl`), `1px` border `--border-subtle`.
- **Nested Metric Sub-Cards:** `12px` (`rounded-xl`), `--bg-elevated` surface, `1px` border.
- **Inputs & Standard Buttons:** `8px` (`rounded-lg`).
- **Filter Chips, Section Switcher & Status Badges:** `9999px` (`rounded-full` pill).
- **Dashboard Pattern (from `example.webp`):**
  1. **Top Utility Bar:** user badge, primary quick action, notifications, search input, settings.
  2. **Sidebar (`248px`):** brand header, segmented pill switcher (`Tailor-Fit` | `Suite`), primary navigation links, compact active-items list.
  3. **KPI Row:** 3-column sparkline cards (title + icon + large tabular value + green/red delta + Recharts area sparkline) alongside a highlight action card (subtle Cobalt/Sky radial tint, primary + secondary CTA).
  4. **Operational Detail Panel:** full-width card containing header actions + 4-column nested metric sub-cards with `24H`/status pills and progress bars.

## 5. Recharts & ReactFlow Tokens

- **Recharts Series Order:** `['#2563EB', '#38BDF8', '#10B981', '#F59E0B', '#FB7185']`
- **Recharts Grid & Axis:** horizontal dashed grid `#1E2433`, axis ticks `#64748B`, tooltip `--bg-elevated` with `--border-subtle`.
- **ReactFlow Canvas:** background `--bg-canvas`, dot grid `#1E2433`, nodes `--bg-surface` (`rounded-xl`, `1px` border `--border-subtle` or `--status-*`), edges `#475569` idle / `#2563EB` or `#38BDF8` active.
