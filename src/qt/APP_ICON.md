# Mobile icon stack (macOS `.icon`)

Vendored copy of the Icon Composer document that ships with the iOS app:

    GoldenNugget-mobile/layout/Applications/GoldenNuggetMobile.app/
        Assets.xcassets/AppIcon.icon/

Here it lives at `src/qt/AppIcon.xcassets/AppIcon.icon` (the catalog wrapper is
only there because actool is given the catalog and the document as sibling
inputs, exactly like the mobile build; it does not discover `.icon` documents
inside a catalog on its own).

The directory is named `AppIcon.icon` on purpose: actool derives the icon
stack's name from the document's folder name, and `--app-icon AppIcon` (and
`CFBundleIconName`) must resolve to it. Renaming the folder makes actool fail
with "None of the input catalogs contained a matching app icon set".

It is the source of the **macOS 26 Tahoe** app icon. `tools/package_macos.py`
compiles it with `actool --platform macosx` into `Contents/Resources/Assets.car`
and sets `CFBundleIconName` in `Info.plist`, which is what lets the Dock render
the Clear / Dark / Tinted icon variants. `mobile_icon.icns` remains the fallback
for macOS 14/15, where the icon stack does not exist.

The only change from the mobile document is in `icon.json`: the
`supported-platforms` squares list names `"macOS"` next to `"iOS"`. The mobile
project only targets iOS, and actool will not emit macOS renditions for a
document that does not declare the platform. Everything else — layer PNGs,
positions, gradients, glass,
translucency, shadows — is byte-identical to the mobile source, so the desktop
and the phone render the same artwork.

When the mobile icon changes, re-copy `AppIcon.icon/` and re-apply that one-line
`squares` addition; do not hand-edit the rest.
