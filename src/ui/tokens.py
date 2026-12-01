"""Design tokens: the single source of truth for the app's look.

Every colour on the page comes from here; style.css and app.py contain no hex values.

The app has two themes. theme.py writes the active palette (LIGHT or DARK) to the page as CSS
variables: "SURFACE_RAISED" becomes --nb-surface-raised, and style.css uses var(--nb-surface-raised).

Chart libraries cannot read CSS variables, so charts.py uses these hex values directly, plus CHART.

Streamlit's own widgets use the base theme in .streamlit/config.toml, which is kept by hand:
after changing LIGHT, change the matching colours there too.
"""

LIGHT = {
    "BG": "#E3F1E1",  # app background (light green, instead of the kit's warm paper)
    "SURFACE": "#F7FBF6",  # cards, panels
    "SURFACE_RAISED": "#FFFFFF",  # selected / emphasised card
    "INK": "#2B2B2B",  # text
    "LINE": "#2B2B2B",  # borders
    "SHADOW": "#2B2B2B",  # hard offset shadows
    "MUTED": "#5F5A54",  # secondary text (>= 4.5:1 on BG)
    "SOFT": "#45413C",  # body copy a bit quieter than INK
    "ACCENT": "#6FC2FF",  # keyboard focus outline, hovered option in the multiselect
    "ACCENT_DARK": "#1A6FB0",  # accent for links on the background
    "ON_ACCENT": "#2B2B2B",  # text on ACCENT
    "SELECTED": "#2B2B2B",  # chosen segment
    "ON_SELECTED": "#E3F1E1",
    "TAG_INK": "#2B2B2B",  # text on any tag
    "TAG_INFO": "#CDEBFF",
    "TAG_NEUTRAL": "#E3F1E1",
    "TAG_HIGHLIGHT": "#FFE14D",
    "TAG_WARN": "#FFC48F",
    "TAG_BAD": "#F8C9C9",
}

DARK = {
    "BG": "#0A1230",  # dark blue
    "SURFACE": "#101B45",
    "SURFACE_RAISED": "#16245A",
    "INK": "#E8EEFF",
    "LINE": "#22E3F2",  # neon cyan frames
    "SHADOW": "#FF2E88",  # hard magenta shadows, no glow
    "MUTED": "#A9B6E2",
    "SOFT": "#C9D3F2",
    "ACCENT": "#22E3F2",
    "ACCENT_DARK": "#8FF1FA",
    "ON_ACCENT": "#06102B",
    "SELECTED": "#22E3F2",
    "ON_SELECTED": "#06102B",
    "TAG_INK": "#06102B",
    "TAG_INFO": "#8FF1FA",
    "TAG_NEUTRAL": "#C9D3F2",
    "TAG_HIGHLIGHT": "#FFE14D",
    "TAG_WARN": "#FF9F43",  # orange, like TAG_WARN in the light theme
    "TAG_BAD": "#FF8FC0",
}

THEMES = {"light": LIGHT, "dark": DARK}
THEME_LABELS = {"light": "Jasny", "dark": "Nocny"}


CHART = {
    "light": {
        "series": ("#1A6FB0", "#1F9D55", "#D9660F", "#C2274B", "#6B4FB3", "#9A7400"),
        "grid": "rgba(43, 43, 43, 0.15)",
    },
    "dark": {
        "series": ("#00A5C0", "#E0700A", "#FF2E88", "#AD8D00", "#8B6CFF", "#12A86B"),
        "grid": "rgba(34, 227, 242, 0.18)",
    },
}

MONO_STACK = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace"  # the same stack as --nb-mono in style.css


def css_var(name: str) -> str:
    return "--nb-" + name.lower().replace("_", "-")
