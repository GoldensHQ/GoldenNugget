Passcode icon from Lucide: https://github.com/lucide-icons/lucide

Original icon: lock-keyhole. The stroke is white for the existing theme tinting pipeline.

The adjacent edit-value.svg icon is Lucide pencil, also tinted from a white stroke.

The six feature PNGs (community-catalog, daemons, icon-themes,
posterboard, status-bar and tweaks) are the home card artwork contributed by
Eazvy in pull request #67. They are bundled unchanged and drawn untinted.

The previews folder contains smaller, alpha-trimmed copies for the Qt interface.
After changing a feature PNG, run `python tools/build_feature_previews.py` from
the repository root. Qt falls back to the original for larger pixel sizes and
when the preview is missing or its source checksum has changed.
