"""Component stylesheet templates with ``{slot}`` placeholders.

Usage::

    from src.gui.theme import t
    widget.setStyleSheet(t("card"))
"""


# Single UI font used on every platform. The bundled variable font
# (src/qt/fonts/InterVariable.ttf + InterVariable-Italic.ttf) is registered at
# startup in main_app.py; the global stylesheet pins it here so any hardcoded
# per-widget family (e.g. .AppleSystemUIFont from the old Designer file) can
# never leak in.
FONT_FAMILY = "Inter Variable"


# ---------------------------------------------------------------------------
# Command buttons
# ---------------------------------------------------------------------------
# ONE look for every command button in the app. A role only swaps colours;
# the geometry below is shared, so a button in a page, in a dialog and in a
# QDialogButtonBox cannot drift apart again. Add a role here instead of
# hand-rolling another ``QPushButton {{ ... }}`` block in a page or dialog.
#
# BUTTON_RULES (``t("buttons")``) is the baseline every dialog template ends
# with: a dialog is a top-level window and does not inherit the main window's
# sheet. It is deliberately NOT installed as a blanket application rule: that
# also repaints hand-drawn controls (IOSSwitch grew a pill background, the
# liquid CTAs lost their painted surface). The only application-wide button
# rule set is the scoped ``message_box`` one below, for the QMessageBox that
# Qt builds internally.
BUTTON_RADIUS = 14
BUTTON_FONT_SIZE = 15
BUTTON_PADDING = "9px 18px"
MINI_BUTTON_RADIUS = 8
MINI_BUTTON_FONT_SIZE = 13
MINI_BUTTON_PADDING = "5px 12px"

# No ``min-height`` in these rules on purpose: a stylesheet min-height is
# enforced by QStyleSheetStyle through QWidget::setMinimumSize, so it would
# silently shrink every button that sets a taller target of its own (the Apply
# page's 44px secondary buttons). Height comes from padding and the layout.
_BUTTON_GEOMETRY = (
    f"border-radius: {BUTTON_RADIUS}px; font-size: {BUTTON_FONT_SIZE}px; "
    f"font-weight: 600; padding: {BUTTON_PADDING};"
)
_MINI_BUTTON_GEOMETRY = (
    f"border-radius: {MINI_BUTTON_RADIUS}px; font-size: {MINI_BUTTON_FONT_SIZE}px; "
    f"font-weight: 600; padding: {MINI_BUTTON_PADDING};"
)
_LINK_BUTTON_GEOMETRY = (
    "border-radius: 8px; font-size: 15px; font-weight: 600; padding: 4px 8px;"
)


def _button_role(selectors, *, background, foreground, geometry=_BUTTON_GEOMETRY,
                 border="transparent", hover=None, hover_text=None,
                 pressed=None, focus="{text_primary}",
                 disabled_background="{border}",
                 disabled_foreground="{text_disabled}"):
    """Render the full rule set of one button role for every selector.

    The rule text is a stylesheet *template*: CSS braces are doubled so the
    result goes through ``format_map`` exactly once, when ``t()`` renders it.
    """
    rules = []
    for selector in selectors:
        rules.append(
            f"{selector} {{{{ background-color: {background}; color: {foreground}; "
            f"border: 1px solid {border}; {geometry} }}}}")
        if hover:
            hover_rule = f"{selector}:hover {{{{ background-color: {hover};"
            if hover_text:
                hover_rule += f" color: {hover_text};"
            rules.append(hover_rule + " }}")
        if pressed:
            rules.append(f"{selector}:pressed {{{{ background-color: {pressed}; }}}}")
        rules.append(f"{selector}:focus {{{{ border-color: {focus}; }}}}")
        rules.append(
            f"{selector}:disabled {{{{ background-color: {disabled_background}; "
            f"color: {disabled_foreground}; }}}}")
    return "\n".join(rules)


_SECONDARY_ROLE = dict(
    background="{bg_secondary}", foreground="{text_primary}", border="{border}",
    hover="{bg_tertiary}", pressed="{border}", focus="{accent}",
    disabled_background="{bg_secondary}")
_PRIMARY_ROLE = dict(
    background="{accent}", foreground="{text_inverse}",
    hover="{accent_hover}", pressed="{accent_pressed}")
_DANGER_ROLE = dict(
    background="{error}", foreground="{text_inverse}",
    hover="{error_hover}", pressed="{error_pressed}")
_QUIET_DANGER_ROLE = dict(
    background="{bg_tertiary}", foreground="{error}", hover="{error}",
    hover_text="{text_inverse}", pressed="{error_pressed}", focus="{error}",
    disabled_background="{bg_tertiary}")
_MINI_ROLE = dict(
    background="{bg_tertiary}", foreground="{text_primary}",
    geometry=_MINI_BUTTON_GEOMETRY, hover="{border}", pressed="{scrollbar_pressed}",
    focus="{accent}", disabled_background="{bg_tertiary}")
_MINI_DANGER_ROLE = dict(
    background="{bg_tertiary}", foreground="{error}",
    geometry=_MINI_BUTTON_GEOMETRY, hover="{error}", hover_text="{text_inverse}",
    pressed="{error_pressed}", focus="{error}", disabled_background="{bg_tertiary}")
_MINI_PRIMARY_ROLE = dict(
    background="{accent}", foreground="{text_inverse}",
    geometry=_MINI_BUTTON_GEOMETRY, hover="{accent_hover}",
    pressed="{accent_pressed}")

# Object names that legacy dialogs already assign keep their meaning, so the
# same role is picked up without renaming half the UI.
_PRIMARY_SELECTORS = (
    "QPushButton#primaryButton",
    "QPushButton#confirmBtn",
    "QPushButton#confirmationAction",
    "QPushButton#logViewerPrimary",
    "QPushButton#mhPrimary",
    "QPushButton#mhAction",
)
# A dialog may deliberately make Cancel the default button (Enter cancels).
# These selectors keep it neutral: an ID rule outranks ``:default``.
_SECONDARY_SELECTORS = (
    "QPushButton#secondaryButton",
    "QPushButton#cancelBtn",
    "QPushButton#confirmationCancel",
    "QPushButton#appListClose",
    "QPushButton#mhClose",
)

BUTTON_SECONDARY = _button_role(("QPushButton",), **_SECONDARY_ROLE)
BUTTON_PRIMARY = _button_role(("QPushButton",), **_PRIMARY_ROLE)
BUTTON_DANGER = _button_role(("QPushButton",), **_DANGER_ROLE)
BUTTON_QUIET_DANGER = _button_role(("QPushButton",), **_QUIET_DANGER_ROLE)
BUTTON_MINI = _button_role(("QPushButton",), **_MINI_ROLE)
BUTTON_MINI_DANGER = _button_role(("QPushButton",), **_MINI_DANGER_ROLE)
BUTTON_MINI_PRIMARY = _button_role(("QPushButton",), **_MINI_PRIMARY_ROLE)
BUTTON_LINK = (
    "QPushButton {{ background: transparent; border: none; color: {accent}; "
    + _LINK_BUTTON_GEOMETRY +
    " }}\n"
    "QPushButton:hover {{ color: {accent_hover}; }}\n"
    "QPushButton:disabled {{ color: {text_disabled}; }}"
)

# A default button (Enter) is the dialog's commit action. A role object name
# still wins over this rule, so a default "Cancel" that a dialog deliberately
# marks with ``#cancelBtn`` stays neutral.
BUTTON_DEFAULT = (
    "QPushButton:default {{ background-color: {accent}; color: {text_inverse}; }}\n"
    "QPushButton:default:hover {{ background-color: {accent_hover}; }}\n"
    "QPushButton:default:pressed {{ background-color: {accent_pressed}; }}"
)

BUTTON_RULES = "\n".join((
    BUTTON_SECONDARY,
    _button_role(_SECONDARY_SELECTORS, **_SECONDARY_ROLE),
    _button_role(_PRIMARY_SELECTORS, **_PRIMARY_ROLE),
    _button_role(("QPushButton#dangerButton",), **_DANGER_ROLE),
    _button_role(("QPushButton#quietDangerButton",), **_QUIET_DANGER_ROLE),
    _button_role(("QPushButton#miniButton",), **_MINI_ROLE),
    _button_role(("QPushButton#miniDangerButton",), **_MINI_DANGER_ROLE),
    _button_role(("QPushButton#miniPrimaryButton",), **_MINI_PRIMARY_ROLE),
    BUTTON_LINK.replace("QPushButton", "QPushButton#linkButton"),
    BUTTON_DEFAULT,
))

# ``QMessageBox.warning(...)`` and friends build the dialog inside Qt, so no
# dialog template can reach their buttons. The application sheet carries only
# these SCOPED rules: every selector below requires a ``QMessageBox`` ancestor,
# so it can never repaint the hand-drawn controls that a blanket
# ``QPushButton`` rule corrupted (IOSSwitch, the liquid CTAs).
MESSAGE_BOX = "\n".join((
    _button_role(("QMessageBox QPushButton",), **_SECONDARY_ROLE),
    "QMessageBox QPushButton:default {{ background-color: {accent}; "
    "color: {text_inverse}; border-color: transparent; }}",
    "QMessageBox QPushButton:default:hover {{ background-color: {accent_hover}; }}",
    "QMessageBox QPushButton:default:pressed {{ background-color: {accent_pressed}; }}",
))



STYLES = {
    "templates_builder_title": "font-size: 16px; font-weight: 600; color: {text_primary}; background-color: transparent;",
    "templates_caption": "font-size: 12px; color: {text_secondary}; background-color: transparent;",
    "templates_builder_icon": "background-color: {accent}; border-radius: 12px; font-size: 24px; color: {text_inverse};",
    "templates_builder_chevron": "font-size: 26px; color: {text_secondary}; background-color: transparent;",
    "tweak_row_description": "color: {text_secondary}; font-size: 13px; background-color: transparent;",
    "tweak_row_label": "color: {text_primary}; font-size: 15px; background-color: transparent;",
    "onboarding_dialog": """
        QDialog {{ background-color: {bg_primary}; }}
        QLabel {{ color: {text_primary}; background-color: transparent; border: none; }}
    """,
    "onboarding_title": "font-size: 24px; font-weight: 700; color: {text_primary}; background-color: transparent;",
    "onboarding_description": "font-size: 13px; color: {text_secondary}; background-color: transparent; border: none;",
    "onboarding_option_title": "font-size: 18px; font-weight: 600; color: {text_primary}; background-color: transparent; border: none;",
    "onboarding_preview": "background-color: transparent; border: none;",
    "onboarding_badge": "color: {accent}; background-color: transparent; border: none; font-size: 11px; font-weight: 700;",
    "onboarding_choice": """
        QPushButton#interfaceChoice {{ background-color: {bg_secondary}; border: 2px solid {border}; border-radius: 16px; text-align: left; }}
        QPushButton#interfaceChoice:hover {{ background-color: {surface_hover}; }}
        QPushButton#interfaceChoice:checked {{ border-color: {accent}; }}
        QPushButton#interfaceChoice:focus {{ border-color: {accent}; }}
    """,
    "onboarding_continue": BUTTON_PRIMARY,
    "accent_swatch": """
        QPushButton {{ background-color: {swatch}; border-radius: 16px;
                       border: 3px solid transparent; }}
        QPushButton:hover, QPushButton:focus {{ border-color: {text_secondary}; }}
        QPushButton:checked {{ border-color: {text_primary}; }}
    """,
    # ---- Components ------------------------------------------------------
    # ---- Buttons (the only button templates) -----------------------------
    "buttons": BUTTON_RULES,
    "message_box": MESSAGE_BOX,
    "secondary_button": BUTTON_SECONDARY,
    "primary_button": BUTTON_PRIMARY,
    "danger_button": BUTTON_DANGER,
    "quiet_danger_button": BUTTON_QUIET_DANGER,
    "mini_button": BUTTON_MINI,
    "mini_button_danger": BUTTON_MINI_DANGER,
    "mini_primary_button": BUTTON_MINI_PRIMARY,
    "link_button": BUTTON_LINK,

    "text_input_dialog": """
        QDialog {{ background-color: {bg_elevated}; }}
        QLabel {{ color: {text_primary}; font-size: 15px; }}
        QLineEdit {{
            background-color: {bg_input};
            border: 1px solid {border};
            border-radius: 10px;
            color: {text_primary};
            font-size: 15px;
            padding: 12px 16px;
            selection-background-color: {accent};
            selection-color: {text_inverse};
        }}
        QLineEdit:focus {{ border-color: {accent}; }}
    """ + BUTTON_RULES,

    "number_input_dialog": """
        QDialog {{ background-color: {bg_elevated}; }}
        QLabel {{ color: {text_primary}; font-size: 15px; }}
        QSpinBox, QDoubleSpinBox {{
            background-color: {bg_input};
            border: 1px solid {border};
            border-radius: 10px;
            color: {text_primary};
            font-size: 15px;
            padding: 10px 14px;
        }}
        QSpinBox:focus, QDoubleSpinBox:focus {{ border-color: {accent}; }}
        QSpinBox QLineEdit, QDoubleSpinBox QLineEdit {{
            background: transparent;
            border: none;
            border-radius: 0;
            color: {text_primary};
            font-size: 15px;
            padding: 0;
            margin: 0;
            min-height: 0;
            selection-background-color: {accent};
            selection-color: {text_inverse};
        }}
        QSpinBox::up-button, QSpinBox::down-button,
        QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0; }}
    """ + BUTTON_RULES,

    "number_input_field": """
        QSpinBox, QDoubleSpinBox {{ background-color: {bg_input}; color: {text_primary};
            border: 1px solid {border}; border-radius: 10px;
            font-size: 15px; padding: 12px 16px; }}
    """,

    "section_header": (
        "font-size: 13px; font-weight: 600; color: {text_secondary}; "
        "text-transform: uppercase; letter-spacing: 0.5px; padding-left: 4px; background-color: transparent;"
    ),

    # Header of an IOSCollapsibleSection: same look as a plain section header,
    # but it is a button and carries a chevron in its text.
    "collapsible_header": """
        QPushButton#iosCollapsibleHeader {{
            background: transparent;
            border: none;
            color: {text_primary};
            font-size: 14px;
            font-weight: 650;
            text-align: left;
            padding: 9px 6px;
        }}
        QPushButton#iosCollapsibleHeader:hover {{ background: transparent; }}
        QPushButton#iosCollapsibleHeader:checked {{ color: {text_primary}; }}
        QPushButton#iosCollapsibleHeader:focus {{ color: {accent}; }}
    """,

    "card": """
        LiquidCard {{
            background-color: {bg_secondary};
            border-radius: 14px;
            border: 1px solid {border};
        }}
        LiquidCard QLabel {{ background-color: transparent; }}
    """,

    "nav_bar": """
        QWidget#iosNavBar {{
            background-color: {bg_secondary};
            border: 1px solid {divider};
            border-radius: 14px;
        }}
    """,

    "nav_back_btn": """
        QPushButton {{
            background: {bg_tertiary};
            color: {text_primary};
            font-size: 28px;
            border: none;
            border-radius: 10px;
            padding: 0px;
        }}
        QPushButton:hover {{ background: {surface_hover}; }}
    """,

    "nav_title": "font-size: 20px; font-weight: 600; color: {text_primary}; background: transparent;",
    "window_title": "font-size: 13px; font-weight: 600; color: {text_primary}; background: transparent;",
    "window_version": "font-size: 12px; font-weight: 500; color: {text_secondary}; background: transparent;",

    "nav_category": """
        QPushButton {{
            background: transparent;
            border: none;
            border-radius: 8px;
            padding: 0px 12px;
            color: {text_secondary};
            font-size: 13px;
            font-weight: 500;
        }}
        QPushButton:hover {{ background: {bg_tertiary}; color: {text_primary}; }}
        QPushButton:checked {{ background: {bg_tertiary}; color: {accent}; }}
    """,

    "nav_right_btn": """
        QPushButton {{
            background: transparent;
            color: {accent};
            font-size: 15px;
            font-weight: 600;
            border: none;
            padding: 8px 0;
        }}
        QPushButton:hover {{ color: {accent_hover}; }}
    """,

    "settings_row": """
        QPushButton {{
            background-color: {bg_secondary};
            border-radius: 14px;
            color: {text_primary};
            font-size: 15px;
            text-align: left;
            padding: 14px 16px;
            border: none;
        }}
        QPushButton:hover {{ background-color: {surface_hover}; }}
    """,

    "value_row": """
        QPushButton#iosValueRow {{ background: transparent; border: none; padding: 0px; }}
        QLabel#valueRowTitle {{ color: {text_primary}; font-size: 15px; background: transparent; }}
        QLabel#valueRowValue {{ color: {text_secondary}; font-size: 13px; background: transparent; }}
        QLabel#valueRowArrow {{ color: {text_secondary}; font-size: 22px; background: transparent; }}
    """,

    "settings_action": """
        QPushButton {{
            background-color: {bg_secondary};
            border: 1px solid {border};
            border-radius: 14px;
            color: {text_primary};
            text-align: left;
            font-size: 15px;
            font-weight: 600;
            padding: 10px 16px;
        }}
        QPushButton:hover {{ background-color: {bg_tertiary}; }}
        QPushButton:focus {{ border-color: {accent}; }}
    """,

    "apply_preview_text": """
        QPlainTextEdit {{
            background-color: {bg_secondary}; color: {text_primary};
            border: 1px solid {border}; border-radius: 10px;
            padding: 12px; font-size: 14px;
            selection-background-color: {accent};
        }}
    """,

    "search_clear_button": """
        QToolButton {{ background: transparent; border: none; border-radius: 8px;
            padding: 0px; margin: 0px; min-width: 0px; min-height: 0px; }}
        QToolButton:hover, QToolButton:focus {{ background: {surface_hover}; }}
        QToolButton:pressed {{ background: {border}; }}
    """,
    "list_search": """
        QLineEdit {{
            background-color: {bg_secondary}; color: {text_primary};
            border: 1px solid {border}; border-radius: 12px;
            padding: 0px 12px; font-size: 14px;
            selection-background-color: {accent};
        }}
        QLineEdit:focus {{ border-color: {text_secondary}; }}
    """,
    "segmented_filter": """
        QWidget#iosSegmentedFilter {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {bg_tertiary}, stop:0.12 {bg_secondary}, stop:1 {bg_secondary});
            border: 1px solid rgba(255, 255, 255, 40); border-radius: 12px;
        }}
        QWidget#iosSegmentedFilter QPushButton {{
            background: transparent; border: none; border-radius: 8px;
            padding: 0px 12px; color: {text_secondary}; font-size: 13px; font-weight: 500;
        }}
        QWidget#iosSegmentedFilter QPushButton:hover {{
            color: {text_primary}; background: rgba(255, 255, 255, 20);
        }}
        QWidget#iosSegmentedFilter QPushButton:checked {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 rgba(255, 255, 255, 45), stop:1 {bg_tertiary});
            border: 1px solid rgba(255, 255, 255, 90);
            color: {text_primary}; font-weight: 600;
        }}
    """,
    "list_search_empty": """
        color: {text_secondary}; background-color: transparent;
        font-size: 14px; padding: 12px;
    """,

    "support_panel": """
            QLabel#supportTitle {{ color: {text_primary}; background: transparent; font-size: 19px; font-weight: 600; }}
            QLabel#supportMuted {{ color: {text_secondary}; background: transparent; font-size: 12px; }}
            QLabel#supportCredit {{ color: {text_primary}; background: transparent; font-size: 13px; }}
            QToolButton#supportLink {{ background: {bg_tertiary}; border: 1px solid {border}; border-radius: 14px; }}
            QToolButton#supportLink:hover {{ border-color: {accent}; background: {surface_hover}; }}
            QWidget#supportProfile {{ background: transparent; border: none; }}
            QToolButton#supportAvatar {{ background: transparent; border: none; padding: 2px; }}
            QPushButton#supportName {{ background: transparent; color: {text_primary}; font-size: 17px; font-weight: 600; border: none; padding: 5px; }}
            QPushButton#supportName:hover {{ color: {accent}; }}
            """,

    "migration_dialog": """
        QDialog#dataMigration {{ background: {bg_primary}; }}
        QLabel#migrationTitle {{ color: {text_primary}; font-size: 20px; font-weight: 700; background: transparent; }}
        QLabel#migrationSubtitle {{ color: {text_secondary}; font-size: 12px; background: transparent; }}
        QLabel#migrationStatus {{ color: {text_secondary}; font-size: 12px; background: transparent; }}
        QLabel#migrationIcon {{ background: transparent; }}
        QProgressBar#migrationProgress {{ background: {bg_input}; border: 1px solid {border}; border-radius: 9px; min-height: 16px; max-height: 16px; text-align: center; color: transparent; }}
        QProgressBar#migrationProgress::chunk {{ background-color: {accent}; border-radius: 8px; }}
    """,

    "migration_button": BUTTON_PRIMARY,

    "restore_progress": """
        QWidget#restoreConnection {{ background: {bg_tertiary}; border: none; border-left: 3px solid {warning}; border-radius: 8px; }}
        QLabel#restoreConnectionIcon {{ background: transparent; }}
        QLabel#restoreConnectionDetail {{ color: {text_secondary}; font-size: 13px; background: transparent; }}
        QLabel#restoreWarning {{ color: {text_primary}; font-size: 15px; font-weight: 600; background: transparent; }}
        QLabel#restorePercent {{ color: {text_primary}; font-size: 18px; font-weight: 600; }}
        QLabel#restoreTime {{ color: {text_primary}; font-size: 16px; font-weight: 600; }}
        QLabel#restorePhase {{ color: {text_primary}; font-size: 18px; font-weight: 600; }}
        QLabel#restoreStatus {{ color: {text_primary}; font-size: 14px; }}
        QLabel#restoreMuted {{ color: {text_secondary}; font-size: 12px; }}
        QWidget#restoreStep {{ background: {bg_tertiary}; border: 1px solid {border}; border-radius: 12px; }}
        QWidget#restoreStep[state="active"] {{ border-color: {accent}; }}
        QLabel#restoreStepTitle {{ color: {text_secondary}; font-size: 12px; background: transparent; }}
    """,

    "device_support_dialog": """
        QDialog {{ background: {bg_primary}; }}
        QScrollArea#compatScroll, QWidget#compatContent {{ background: transparent; border: none; }}
        QLabel#compatTitle {{ color: {text_primary}; font-size: 22px; font-weight: 600; }}
        QLabel#compatDevice {{ color: {text_primary}; font-size: 17px; font-weight: 600; }}
        QLabel#compatBody {{ color: {text_primary}; font-size: 14px; }}
        QLabel#compatMuted {{ color: {text_secondary}; font-size: 13px; }}
        QLabel#compatSection {{ color: {text_primary}; font-size: 15px; font-weight: 600; }}
        QLabel#compatCount {{ color: {text_primary}; font-size: 23px; font-weight: 600; }}
        QLabel#compatWarning {{ color: {warning}; font-size: 13px; }}
        QLabel#compatBadge {{
            background: {bg_tertiary}; color: {success};
            border: 1px solid {border}; border-radius: 10px;
            padding: 6px 10px; font-size: 12px; font-weight: 600;
        }}
        QLabel#compatBadge[supportState="limited"] {{ color: {warning}; }}
        QLabel#compatBadge[supportState="unsupported"] {{ color: {error}; }}
    """,

    "summary_dialog": """
        QLabel#confirmTitle {{ font-size: 22px; }}
        QPushButton {{ background-image: none; }}
        QPushButton:disabled {{ background-color: {bg_tertiary}; color: {text_disabled}; }}
        QCheckBox {{ color: {text_primary}; font-size: 14px; background: transparent; spacing: 10px; }}
        QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px;
            border: 1.5px solid {text_secondary}; background: {bg_input}; }}
        QCheckBox::indicator:checked {{ background: {accent}; border-color: {accent}; }}
    """,
    "reset_dialog": """
        QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
        QPushButton#resetSelection {{
            background: {bg_secondary}; color: {text_primary};
            border: 1px solid {border}; border-radius: 12px;
            text-align: left; padding: 12px 16px;
        }}
        QPushButton#resetSelection:hover {{ background: {bg_tertiary}; }}
        QPushButton#resetSelection:checked {{
            background: {bg_tertiary}; border-color: {accent}; color: {accent};
        }}
    """,

    "app_list_dialog": """
            QDialog {{ background-color: {bg_elevated}; }}
            QLabel {{ color: {text_primary}; font-size: 14px; }}
            QLineEdit {{
                background-color: {bg_input};
                border: none;
                border-radius: 10px;
                color: {text_primary};
                font-size: 14px;
                padding: 10px 12px;
            }}
            QListWidget {{
                background-color: {bg_secondary};
                border: none;
                border-radius: 10px;
                color: {text_primary};
                font-size: 14px;
                padding: 6px;
            }}
            QListWidget::item {{ padding: 8px 12px; border: 1px solid {border}; border-radius: 12px; }}
            QListWidget::item:selected {{ background-color: {bg_tertiary}; border-color: {accent}; color: {text_primary}; }}
            QLabel#appListTitle {{ color: {text_primary}; font-size: 22px; font-weight: 600; }}
    """ + BUTTON_RULES,

    "mobile_helper_dialog": """
        QDialog {{ background-color: {bg_elevated}; }}
        QLabel {{ color: {text_primary}; font-size: 14px; background-color: transparent; }}
        QLabel#mhTitle {{ font-size: 22px; font-weight: 600; }}
        QLabel#mhIntro {{ color: {text_secondary}; }}
        QLabel#mhHint {{ color: {text_secondary}; font-size: 12px; }}
        QLabel#mhStatus {{
            color: {text_primary}; font-size: 14px;
            background-color: {bg_secondary}; border: 1px solid {border};
            border-radius: 10px; padding: 10px 12px;
        }}
    """ + BUTTON_RULES,

    "confirmation_dialog": """
        QDialog#themedConfirmation {{ background-color: {bg_primary}; }}
        QLabel#confirmationTitle {{ color: {text_primary}; font-size: 20px; font-weight: 600; background: transparent; }}
        QLabel#confirmationSubject {{ color: {text_primary}; font-size: 16px; font-weight: 600; background: transparent; }}
        QLabel#confirmationMessage {{ color: {text_secondary}; font-size: 14px; background: transparent; }}
    """ + BUTTON_RULES + """
        QPushButton#confirmationAction[destructive="true"] {{ background-color: {error}; }}
        QPushButton#confirmationAction[destructive="true"]:hover {{ background-color: {error_hover}; }}
        QPushButton#confirmationAction[destructive="true"]:pressed {{ background-color: {error_pressed}; }}
    """,

    "confirm_dialog": """
        QDialog {{ background-color: {bg_elevated}; }}
        QLabel {{ color: {text_primary}; font-size: 15px; background-color: transparent; }}
        QLabel#confirmTitle {{ font-size: 17px; font-weight: 700; color: {text_primary}; }}
        QLabel#confirmMuted {{ color: {text_secondary}; font-size: 13px; }}
        QLabel#confirmRow {{ font-size: 14px; color: {text_primary}; }}
    """ + BUTTON_RULES,

    # LiquidSwitch paints its own track/knob (it animates the knob position and
    # fades the track color), so there is no switch stylesheet here.

    "row_title": "color: {text_primary}; font-size: 15px; background-color: transparent;",
    "muted_caption": "color: {text_secondary}; font-size: 13px; background-color: transparent;",
    "small_hint": "color: {text_secondary}; font-size: 12px; background-color: transparent;",
    "edit_hint": "color: {accent}; font-size: 17px; background-color: transparent;",
    "value_label": "color: {text_secondary}; font-size: 14px; background-color: transparent;",

    "preset_mini_danger": BUTTON_MINI_DANGER,

    # ---- Pages -----------------------------------------------------------
    "page_bg": "background-color: {bg_primary};",
    "scroll_area": "QScrollArea {{ background-color: {bg_primary}; border: none; }}",

    # ---- Settings --------------------------------------------------------
    "settings_list": """
        QListWidget {{
            background-color: {bg_secondary};
            color: {text_primary};
            border: none;
            border-radius: 8px;
            padding: 4px;
        }}
        QListWidget::item:selected {{
            background-color: {scrollbar_pressed};
            color: {text_primary};
            border-radius: 6px;
        }}
    """,

    "apply_preview_table": """
        QTreeWidget {{ background: {bg_input}; color: {text_primary}; border: 1px solid {border}; border-radius: 10px; }}
        QTreeWidget::item {{ padding: 8px 4px; }}
        QTreeWidget::item:selected {{ background: {surface_hover}; color: {text_primary}; }}
        QHeaderView::section {{ background: {bg_tertiary}; color: {text_secondary}; border: none; padding: 10px; }}
    """,

    "tweak_info_scroll": """
        QScrollArea, QWidget#tweakInfoContent {{ background-color: {bg_elevated}; border: none; }}
    """,

    "tweak_favorite_button": """
        QPushButton {{
            background: transparent;
            color: {text_secondary};
            border: none;
            border-radius: 13px;
            padding: 0px;
        }}
        QPushButton:checked {{
            background: {surface_hover};
        }}
        QPushButton:hover {{ background: {surface_hover}; }}
    """,

    "tweak_info_button": """
        QPushButton {{
            background: transparent;
            color: {text_secondary};
            border: none;
            border-radius: 13px;
            padding: 0px;
        }}
        QPushButton:hover {{
            background: {surface_hover};
            color: {text_primary};
        }}
    """,

    "maintenance_button": BUTTON_QUIET_DANGER,

    "combo_dropdown": """
        QComboBox {{
            background-color: {bg_secondary};
            border: none;
            border-radius: 8px;
            color: {text_primary};
            padding: 8px 12px;
            font-size: 10.5pt;
        }}
        QComboBox::drop-down {{
            border: none;
            width: 24px;
        }}
        QComboBox QAbstractItemView {{
            background-color: {bg_secondary};
            border: 1px solid {divider};
            selection-background-color: {accent};
            selection-color: {text_inverse};
            border-radius: 8px;
            padding: 4px;
        }}
    """,

    # ---- PosterBoard -----------------------------------------------------
    "tab_bar": "background-color: {bg_primary}; border-top: 1px solid {border};",

    "tab_button_inactive": "color: {text_secondary}; background: transparent; border: none; font-weight: 600; font-size: 14px;",
    "tab_button_active": "color: {accent}; background: transparent; border: none; font-weight: 600; font-size: 14px;",

    "add_icon": "background-color: {bg_secondary}; border: 2px dashed {divider}; border-radius: 12px; color: {accent}; font-size: 28px; font-weight: 300;",

    "tendie_preview_btn": """
        QToolButton {{
            background-color: {bg_secondary};
            color: {accent};
            border: 1px solid {divider};
            border-radius: 8px;
            padding: 6px 12px;
            font-size: 13px;
        }}
        QToolButton:hover {{ background-color: {surface_hover}; }}
    """,

    "tendie_delete_btn": """
        QToolButton {{
            background-color: {bg_secondary};
            color: {error};
            border: 1px solid {divider};
            border-radius: 8px;
            padding: 6px 12px;
            font-size: 13px;
        }}
        QToolButton:hover {{ background-color: {error}; color: {text_inverse}; }}
    """,

    "template_preview": "background-color: {bg_secondary}; border: 1px solid {divider}; border-radius: 12px;",

    "reset_pb_button": BUTTON_QUIET_DANGER,

    "download_card_icon": "background-color: {accent}; border-radius: 10px; color: {text_inverse}; font-size: 20px;",

    "thumb_button": BUTTON_SECONDARY,

    # ---- Home ------------------------------------------------------------
    "home_title": "font-size: 32px; font-weight: 700; color: {text_primary}; background-color: transparent;",
    "home_subtitle": "color: {text_secondary}; font-size: 13px; font-weight: 500; background: transparent;",

    "home_combo": """
        QComboBox {{
            background-color: {bg_secondary};
            border: none;
            border-radius: 10px;
            color: {text_primary};
            padding: 10px 14px;
            font-size: 10.5pt;
        }}
        QComboBox::drop-down {{ border: none; width: 24px; }}
        QComboBox QAbstractItemView {{
            background-color: {bg_secondary};
            selection-background-color: {accent};
            selection-color: {text_inverse};
            border: none;
        }}
    """,

    "home_icon_button": """
        QPushButton {{
            background-color: {bg_secondary};
            color: {text_primary};
            border-radius: 10px;
            border: none;
            font-size: 16px;
            padding: 10px;
        }}
        QPushButton:hover {{ background-color: {surface_hover}; }}
    """,

    "home_tile": """
        LiquidCard {{
            background-color: {bg_tertiary};
            border-radius: 14px;
            border: 1px solid transparent;
        }}
        LiquidCard QLabel {{ background-color: transparent; }}
    """,

    "home_tile_title": (
        "font-size: 16px; font-weight: 600; color: {text_primary}; "
        # a styled QLabel paints its palette window color by default, which
        # shows as a dark box on the raised tile — keep it transparent
        "background-color: transparent;"
    ),
    "home_tile_subtitle": (
        "color: {text_secondary}; font-size: 12px; "
        "background-color: transparent;"
    ),

    # ---- Session log viewer ----------------------------------------------
    # No font-family here on purpose: the app has ONE font (Inter, pinned by
    # the global template) and styles.py stays the only place that names a
    # family. The log view needs a fixed pitch to keep its pipe-separated
    # columns aligned, so the widget sets the platform fixed font in code
    # (see LogViewerDialog) instead.
    "log_viewer": """
        QDialog {{ background-color: {bg_elevated}; }}
        QLabel {{ color: {text_primary}; font-size: 14px; }}
        QLabel#logViewerTitle {{ font-size: 17px; font-weight: 700; color: {text_primary}; }}
        QLabel#logViewerPath {{
            color: {text_secondary}; font-size: 11px;
            background-color: transparent;
        }}
        QLabel#logViewerStatus {{
            color: {text_secondary}; font-size: 12px;
            background-color: transparent;
        }}
        QPlainTextEdit {{
            background-color: {bg_input};
            border: none;
            border-radius: 10px;
            color: {text_primary};
            font-size: 12px;
            padding: 10px 12px;
            selection-background-color: {accent};
            selection-color: {text_inverse};
        }}
        QLineEdit {{
            background-color: {bg_input};
            border: none;
            border-radius: 10px;
            color: {text_primary};
            font-size: 14px;
            padding: 8px 12px;
        }}
        QComboBox {{
            background-color: {bg_input};
            border: none;
            border-radius: 10px;
            color: {text_primary};
            padding: 8px 12px;
            font-size: 13px;
        }}
        QComboBox::drop-down {{ border: none; width: 20px; }}
        QComboBox QAbstractItemView {{
            background-color: {bg_secondary};
            border: 1px solid {divider};
            selection-background-color: {accent};
            selection-color: {text_inverse};
            border-radius: 8px;
            padding: 4px;
        }}
    """ + BUTTON_RULES,

    "process_status_green": "color: {success}; font-size: 14px; font-weight: 500;",
    "process_status_red": "color: {error}; font-size: 14px; font-weight: 500;",
    "process_status_blue": "color: {accent}; font-size: 14px; font-weight: 500;",

    # ---- Daemons ---------------------------------------------------------
    "safety_note": "color: {danger_text}; font-size: 12px; font-style: italic;",

    # ---- Wallpaper downloader ---------------------------------------------
    "wp_card": """
        QFrame {{
            background-color: {bg_secondary};
            border-radius: 12px;
            border: none;
        }}
        QFrame:hover {{ background-color: {surface_hover}; }}
    """,

    "wp_name": "color: {text_primary}; font-size: 13px; font-weight: 600;",
    "wp_author": "color: {text_secondary}; font-size: 11px;",
    "wp_preview_bg": "background-color: {bg_tertiary};",
    "wp_loading_bg": "background-color: {bg_tertiary};",
    "wp_loading_text": "color: {text_disabled}; font-size: 12px;",

    "dialog_progress_bar": """
        QProgressBar {{
            background-color: {bg_tertiary};
            border: none;
            border-radius: 4px;
            height: 8px;
        }}
        QProgressBar::chunk {{
            background-color: {accent};
            border-radius: 4px;
        }}
    """,

    # ---- About dialog ----------------------------------------------------
    "about_separator": "background-color: {divider};",
    "about_desc": "color: {text_secondary}; font-size: 14px;",
    "about_credit_title": "color: {text_secondary}; font-size: 13px; font-weight: 600;",
    "about_link": "color: {accent}; font-size: 14px; border: none; background: transparent;",
    "about_link_hover": "color: {accent_hover}; font-size: 14px; border: none; background: transparent;",
    "about_dialog": """
        QDialog {{ background-color: {bg_elevated}; }}
        QLabel {{ color: {text_primary}; background-color: transparent; }}
    """ + BUTTON_RULES,
    "about_version": "color: {text_secondary}; font-size: 15px; background: transparent;",
    "about_description": "color: {text_secondary}; font-size: 15px; padding: 0 20px; background: transparent;",
    "about_credit_heading": "font-size: 17px; font-weight: 600; color: {text_primary}; padding-top: 8px; background: transparent;",
    "about_credit_role": "color: {text_secondary}; font-size: 14px; font-weight: 500; min-width: 160px; background: transparent;",
    "about_credit_name": """
        QToolButton {{ color: {accent}; font-size: 14px; background: transparent; border: none; padding: 0; text-align: left; }}
        QToolButton:hover {{ color: {accent_hover}; text-decoration: underline; }}
    """,
    "about_footer_link": """
        QToolButton {{ color: {accent}; font-size: 14px; font-weight: 500; background: transparent; border: none; padding: 4px 8px; }}
        QToolButton:hover {{ color: {accent_hover}; text-decoration: underline; }}
    """,
    "about_credits_scroll": """
        QScrollArea, QWidget {{ background: transparent; border: none; }}
        QScrollBar:vertical {{ width: 6px; background: transparent; }}
        QScrollBar::handle {{ background: {border}; border-radius: 3px; min-height: 30px; }}
    """,

    # ---- Global (main window stylesheet) ---------------------------------
    "global": """
        QWidget {{ color: {text_primary}; background-color: transparent; spacing: 0px; font-family: '{font_family}'; }}
        QWidget:focus {{ outline: none; }}
        QToolTip {{ color: {text_primary}; background-color: {bg_elevated}; border: 1px solid {divider}; border-radius: 6px; padding: 6px 8px; }}
        QWidget[cls=central] {{ background-color: {bg_primary}; border-radius: 0px; border: 1px solid {divider}; }}
        QLabel {{ font-size: 14px; background-color: transparent; }}
        QDialog {{ background-color: {bg_elevated}; }}
        QToolTip {{ background-color: {bg_elevated}; color: {text_primary}; border: 1px solid {border}; }}
        QMenu {{ background-color: {bg_elevated}; color: {text_primary}; border: 1px solid {border}; }}
        QMenu::item:selected {{ background-color: {accent}; color: {text_inverse}; }}
        QToolButton {{ background-color: {scrollbar}; border: none; color: {text_primary}; font-size: 14px; min-height: 35px; icon-size: 16px; padding-left: 10px; padding-right: 10px; border-radius: 8px; }}
        QToolButton:pressed {{ background-color: {scrollbar_pressed}; color: {text_primary}; }}
        QToolButton:checked {{ background-color: {accent}; color: {text_inverse}; }}
        QCheckBox {{ spacing: 8px; font-size: 14px; }}
        QRadioButton {{ spacing: 8px; font-size: 14px; }}
        QLineEdit {{ border: none; background-color: transparent; color: {text_primary}; font-size: 14px; }}
        QScrollBar:vertical {{ background: transparent; width: 8px; }}
        QScrollBar:horizontal {{ background: transparent; height: 8px; }}
        QScrollBar::handle {{ background: {scrollbar}; border-radius: 4px; }}
        QScrollBar::handle:pressed {{ background: {scrollbar_pressed}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ background: none; }}
        QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
        QSlider::groove:horizontal {{ background-color: {scrollbar}; height: 4px; border-radius: 2px; }}
        QSlider::handle:horizontal {{ background-color: {scrollbar_pressed}; width: 8px; border-radius: 4px; }}
        QSlider::handle:horizontal:pressed {{ background-color: {accent}; }}
        QSlider::tick:horizontal {{ background-color: {scrollbar_pressed}; width: 1px; }}
    """,
}
