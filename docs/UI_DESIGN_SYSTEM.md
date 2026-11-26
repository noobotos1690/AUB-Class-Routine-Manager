# UI Design System

Material 3 with an explicit, small token set. The goal is a calm utility: status first, actions
where the status is, no decoration that competes with the task.

## 1. Colour

`ColorScheme.fromSeed(seedColor: #0E6B54)` produces the tonal palette; every surface and text colour
comes from a scheme role, never a hard-coded hex outside the theme file.

| Role | Use |
|---|---|
| `primary` / `onPrimary` | primary actions, active status, connection indicator |
| `primaryContainer` / `onPrimaryContainer` | selected navigation indicator, success badges |
| `secondaryContainer` | icon tiles on device cards |
| `surface` | page background |
| `surfaceContainerLow` | cards and the navigation bar |
| `surfaceContainerHighest` | input fills (at 45% alpha) |
| `outlineVariant` | 1 px card borders and dividers (40–50% alpha) |
| `error` | failures, offline indicator, destructive text |
| `tertiary` (gold, #B98900 derived) | the one explanatory accent, used sparingly |

The desktop app (1.1.0+) is **light-only**: one palette, no dark mode and no theme toggle; every surface, card, chip and toast is designed against the light tokens for WCAG AA contrast. No
gradient, glass or shadow is used anywhere; hierarchy comes from surface tone and spacing.

## 2. Type

The platform's default (Roboto) with tightened tracking on headings. Nothing is loaded over the
network and no font asset is bundled.

| Style | Use |
|---|---|
| `headlineMedium` (w700, -0.6 tracking) | onboarding statement only |
| `headlineSmall` (w700) | onboarding step titles |
| `titleLarge` (w600) | app bar titles |
| `titleMedium` (w700) | section headings |
| `titleSmall` (w600) | card titles, device name |
| `bodyMedium` | primary reading text |
| `bodySmall` | secondary explanation, metadata |
| `labelSmall` / `labelMedium` (w600) | pills, counters, timestamps |

`bodySmall` is never used for an action label, and no text is below 11 sp.

## 3. Spacing, radius, density

Spacing scale: 4 / 8 / 12 / 16 / 24 / 32 / 48 (`Insets`). Card padding is 16, page padding 16, gaps
between sections 24, between list items 8.

Radii: 20 for cards, 18 for action tiles, 16 for buttons and sheets, 14 for inputs, 999 for status
pills. No mixed radii within a component family.

Tap targets: buttons are 48 dp high; icon buttons use the Material default 48 dp.

## 4. Components

| Component | Purpose |
|---|---|
| `PageScaffold` | title + optional subtitle, width-limited body (920), transparent app bar |
| `ConnectionBanner` | state dot, desktop name, one-line reason when offline, connect/disconnect |
| `SurfaceCard` | the only card primitive: `surfaceContainerLow`, 20 radius, hairline border |
| `StatusPill` | short state word plus optional icon; never colour alone |
| `SectionTitle` | 12 pt bottom margin, optional trailing action |
| `EmptyState` | icon, title, one-sentence explanation, optional action |
| Action tile | 2×2 or 1×4 grid of the four everyday actions on the dashboard |

Screens: Onboarding (3 steps), Dashboard, Devices, Clipboard, Alerts, Files, Settings. Every screen
is task-shaped: status, then controls, then history.

## 5. Navigation and adaptation

- Below 840 dp: `NavigationBar` with six destinations, labels shown only for the selected item.
- At or above 840 dp: `NavigationRail` with all labels, a vertical divider and the same content in
  the remaining space. The content column is capped at 920 dp so lines do not run long on tablets.
- Screens use `ListView`, so landscape and large text simply scroll rather than clipping.
- Long text: titles wrap, subtitles use `maxLines` with ellipsis, and no row contains two unbounded
  text children.
- The dashboard's action grid reflows from 2 to 4 columns above 700 dp.

There is no separate tablet-only screen. A list-detail layout was considered and rejected: no
screen has a detail depth that justifies a second pane, and inventing one would be decoration.

## 6. Motion

One intentional transition: the onboarding step change (220 ms `AnimatedSwitcher`). Progress bars
animate through `LinearProgressIndicator`'s defaults. Nothing else animates on scroll, and no
element loops.

## 7. States

Every list has an empty state that explains what will appear and why it is empty. Every network
action has a disabled state when offline. Errors are shown in place (banner or transfer card), not
only as a transient snackbar. Snackbars are reserved for confirmations that need no follow-up.

## 8. Accessibility notes

- Status is always text plus colour, never colour alone.
- Contrast comes from Material 3 tonal roles at the default levels; no custom low-contrast greys.
- The fingerprint is displayed in a monospace style so character comparison is possible.
- Screens are scrollable at 200% text scale in principle; this was not measured on a device.
- The app declares no `contentDescription` shortcuts that would override the visible labels.

## 9. What was deliberately not done

No onboarding carousel beyond three steps, no hero illustrations, no gradient headers, no
glassmorphism, no floating action button on every screen, no dark-mode toggle in the app bar (it
lives in Settings), no animated counters or shimmer placeholders.
