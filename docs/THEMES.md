# Desktop themes

Choose Settings → Appearance. A new installation uses GoldenNugget Default in
dark mode. Automatic selects a desktop profile independently from System,
which follows the Qt platform color scheme. Reset restores the default dark
profile and blue accent. A user-selected accent overrides the profile accent.

## Adding a theme

Add a UTF-8 JSON file in `src/gui/theme/profiles/`. The filename without the
extension is the stable key. Use lowercase ASCII letters, digits, hyphens and
underscores, starting with a letter. The keys `default` and `auto` are reserved.
Discovery runs once per process. Restart after adding a file. The packaging
rule in `compile.py` already includes the directory.

A minimal `cinnamon.json` could look like this.

```json
{
  "name": "Cinnamon",
  "order": 50,
  "match": ["x-cinnamon", "cinnamon"],
  "metrics": {
    "surface": "flat",
    "indicator": "frame",
    "button": 5,
    "card": 8,
    "outline": 1
  },
  "light": {"accent": "#376d26"},
  "dark": {"accent": "#97d880"}
}
```

Only the name is required. Omitted colors inherit LIGHT or DARK. Use six-digit
hex values and the field names in `theme/colors.py`. The resolver derives
selection, hover, pressed and foreground colors from the accent and adjusts
contrast against page surfaces. The original dark profile preserves its
existing palette. Invalid profiles are logged and skipped.

The loader matches the runtime platform and Linux desktop identifiers in
`XDG_CURRENT_DESKTOP`, `XDG_SESSION_DESKTOP` and `DESKTOP_SESSION`. Use exact
case-insensitive identifiers. The first match in display order wins. Unknown
desktops fall back to Default. The Qt system scheme falls back to dark when
unspecified.

## Styling a new component

Use `themePalette` and `themePalette.metrics` in a QML view. Use
`ActionSurface` for command backgrounds, `SwitchTrack` for switches and
`SelectionMark` for selection indicators. Keep click handlers and model
updates in the owning row. The picker derives previews from the same
profiles. Use `t()` or `themed_stylesheet()` for Qt Widgets.

Geometry uses logical pixels. The canonical defaults and limits live in
`theme/profiles.py`. The card, button, small, menu and dock tokens control
corner radii. Row padding and gap control density. Toggle width, height,
knob and radius control the switch. Duration is in milliseconds. Supported
surfaces are glass, flat, raised and soft. Indicators are fill, frame, bar
and tint. Extend the shared primitives when adding a new visual behavior.

## Windows integration

On Windows 11 with the windows Qt platform, the Windows 11 profile uses a
system frame, USER32 button windows for connection and expanded navigation,
native popup menus and TaskDialogIndirect for standard confirmations.
The compact dock, pages, switches and custom dialogs remain QML. Native
dialogs and menus may follow OS settings independently of the app palette.
Other platforms can preview the same profile with Qt rendering. Keep native
imports behind the platform guard. Native actions must call the same page
controllers as QML. No Windows App SDK installation is required.

## Verification

Test each profile in both schemes and System. Change the accent, restart,
reset, try automatic detection, and inspect text at minimum window size and
high DPI. Switch with a page already open. On Windows check the title bar,
keyboard navigation, cancellation, dock edges and returning to Default.
Keep temporary tests outside the source tree as described in AGENTS.md.
