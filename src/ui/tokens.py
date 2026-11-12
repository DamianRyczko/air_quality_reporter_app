"""Design tokens: the single source of truth for the app's look.

Every color, font and size used anywhere in the app comes from here.
Pages and components import C / TAG and never contain hex values.

The app has two themes, so C.* are CSS variables, not colors. theme.py writes
the active palette (LIGHT or DARK) into :root on every run, which is what
makes the switch work without touching the rest of the CSS.

Chart libraries cannot read CSS variables, so they use the plain hex values in CHART.

After changing LIGHT, regenerate the Streamlit base theme with sync_theme.py.
"""

LIGHT = {
    "BG": "#E3F1E1",  # app background (light green, instead of the kit's warm paper)
    "SURFACE": "#F7FBF6",  # cards, panels
    "SURFACE_RAISED": "#FFFFFF",  # selected / emphasised card
    "SIDEBAR": "#D3E8D0",
    "INK": "#2B2B2B",  # text
    "LINE": "#2B2B2B",  # borders
    "SHADOW": "#2B2B2B",  # hard offset shadows
    "MUTED": "#5F5A54",  # secondary text (>= 4.5:1 on BG)
    "SOFT": "#45413C",  # body copy a bit quieter than INK
    "ACCENT": "#6FC2FF",  # selected state, active nav, meters
    "ACCENT_DARK": "#1A6FB0",  # accent for links on the background
    "ON_ACCENT": "#2B2B2B",  # text on ACCENT
    "SELECTED": "#2B2B2B",  # chosen segment
    "ON_SELECTED": "#E3F1E1",
    "HIGHLIGHT": "#FFE14D",  # yellow tags
    "ALERT": "#FF9538",  # meters of the values that need attention
    "OK": "#1F9D55",  # good status dot
    "BAD": "#D64545",  # error dot
    "BAD_TEXT": "#B3261E",  # red text that passes contrast
    "SCRIM": "rgba(43, 43, 43, .38)",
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
    "SIDEBAR": "#0D1638",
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
    "HIGHLIGHT": "#FFE14D",
    "ALERT": "#FF2E88",
    "OK": "#3DF2A0",
    "BAD": "#FF5C7A",
    "BAD_TEXT": "#FF8FA3",
    "SCRIM": "rgba(4, 8, 30, .62)",
    "TAG_INK": "#06102B",
    "TAG_INFO": "#8FF1FA",
    "TAG_NEUTRAL": "#C9D3F2",
    "TAG_HIGHLIGHT": "#FFE14D",
    "TAG_WARN": "#FF8FC0",
    "TAG_BAD": "#FF8FC0",
}

THEMES = {"light": LIGHT, "dark": DARK}
THEME_LABELS = {"light": "Jasny", "dark": "Nocny"}

# Data colors, validated for lightness, contrast against SURFACE and color-blind separation of neighbours.
# Keep the order: a series keeps its color when others are filtered out.
CHART = {
    "light": {
        "series": ("#1A6FB0", "#1F9D55", "#D9660F", "#C2274B", "#6B4FB3", "#9A7400"),
        "sequential": ("#6CB4E8", "#4A98D5", "#2C80C3", "#1A6AA8", "#14568A", "#0F4470"),  # low to high
        "diverging": ("#1A6FB0", "#DDD6CE", "#C2570C"),  # low, neutral, high
        "grid": "rgba(43, 43, 43, 0.15)",
        "band": "rgba(111, 194, 255, 0.45)",
    },
    "dark": {
        "series": ("#00A5C0", "#E0700A", "#FF2E88", "#AD8D00", "#8B6CFF", "#12A86B"),
        "sequential": ("#1B5F86", "#1A809E", "#19A3B8", "#20C4D6", "#22E3F2", "#A8F4FA"),
        "diverging": ("#22E3F2", "#3A4470", "#FF2E88"),
        "grid": "rgba(34, 227, 242, 0.18)",
        "band": "rgba(34, 227, 242, 0.22)",
    },
}

# For an overlay on a photo or map, where a heat look is expected. Same in both themes.
# Use CHART sequential for plain data: this scale is not perceptually ordered.
HEAT_SCALE = ("#1B2A8C", "#1E8CD8", "#22E3C8", "#FFE14D", "#FF9538", "#E5243B")


def css_var(name: str) -> str:
    return "--nb-" + name.lower().replace("_", "-")


def _ref(name: str) -> str:
    return f"var({css_var(name)})"


class C:
    """Colors, resolved in the browser from the active palette."""

    BG = _ref("BG")
    SURFACE = _ref("SURFACE")
    SURFACE_RAISED = _ref("SURFACE_RAISED")
    SIDEBAR = _ref("SIDEBAR")
    INK = _ref("INK")
    LINE = _ref("LINE")
    SHADOW = _ref("SHADOW")
    MUTED = _ref("MUTED")
    SOFT = _ref("SOFT")
    ACCENT = _ref("ACCENT")
    ACCENT_DARK = _ref("ACCENT_DARK")
    ON_ACCENT = _ref("ON_ACCENT")
    SELECTED = _ref("SELECTED")
    ON_SELECTED = _ref("ON_SELECTED")
    HIGHLIGHT = _ref("HIGHLIGHT")
    ALERT = _ref("ALERT")
    OK = _ref("OK")
    BAD = _ref("BAD")
    BAD_TEXT = _ref("BAD_TEXT")
    SCRIM = _ref("SCRIM")


class TAG:
    """Background colors for tags. Tag text is always TAG_INK."""

    INK = _ref("TAG_INK")
    INFO = _ref("TAG_INFO")
    NEUTRAL = _ref("TAG_NEUTRAL")
    HIGHLIGHT = _ref("TAG_HIGHLIGHT")
    WARN = _ref("TAG_WARN")
    BAD = _ref("TAG_BAD")


class F:
    """Fonts. *_URL are Google Fonts css2 links loaded by the Streamlit theme."""

    BODY = "IBM Plex Sans"
    BODY_URL = "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&display=swap"
    MONO = "JetBrains Mono"
    MONO_URL = "https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700&display=swap"
    MONO_STACK = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace"
    BODY_STACK = "'IBM Plex Sans', system-ui, sans-serif"


class S:
    """Sizes and effects."""

    BORDER = "2px"
    BORDER_THIN = "1px"
    SHADOW = f"6px 6px 0 {C.SHADOW}"  # hard offset shadow, only for the selected/emphasised element
    LABEL_SPACING = "0.1em"  # letter-spacing for uppercase mono labels
    MAX_WIDTH = "1280px"  # main content max width
    NARROW = "900px"  # below this the layout stacks and the panel comes from the bottom
