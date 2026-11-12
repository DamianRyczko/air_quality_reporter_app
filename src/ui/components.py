"""Reusable UI pieces. Pages build their layout from these and from native
Streamlit widgets; they never write raw HTML or CSS themselves.

Escaping: every text argument is HTML-escaped. Functions that return an
HTML fragment (tag, status, ...) return `Html`, which is passed through
unescaped when used inside another component.

Adding a component: write it here, use only tokens and nb-* classes
(add new classes in theme.py), and add it to ui_demo.py.
"""

from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from html import escape
from typing import Any, Literal

import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from .assets import pixel
from .theme import KEY_CARD, KEY_CARD_ACTIVE, KEY_PANEL, KEY_SPLIT
from .tokens import HEAT_SCALE, TAG, C


class Html(str):
    """A string that is already safe HTML."""


def _e(value: object) -> str:
    if isinstance(value, Html):
        return str(value)
    return escape("" if value is None else str(value))


def _join(parts: Iterable[object]) -> str:
    return "".join(_e(p) for p in parts)


def html(fragment: str) -> None:
    """Render an Html fragment built by this module."""
    st.html(str(fragment))


# ---------------------------------------------------------------- inline pieces

_TAG_BG = {
    "highlight": TAG.HIGHLIGHT,
    "info": TAG.INFO,
    "neutral": TAG.NEUTRAL,
    "warn": TAG.WARN,
    "bad": TAG.BAD,
}


def tag(text: object, kind: str = "highlight") -> Html:
    """Small bordered uppercase label. kind: highlight | info | neutral | warn | bad."""
    bg = _TAG_BG.get(kind, TAG.HIGHLIGHT)
    return Html(f'<span class="nb-tag" style="background:{bg}">{_e(text)}</span>')


def tags(items: Iterable[object], kind: str = "neutral") -> Html:
    return Html('<span class="nb-tags">' + "".join(tag(i, kind) for i in items) + "</span>")


def status(ok: bool, ok_label: str, bad_label: str = "") -> Html:
    """Colored dot + text. Never color alone: the label carries the meaning."""
    color, label = (C.OK, ok_label) if ok else (C.BAD, bad_label)
    return Html(f'<span class="nb-status"><span class="nb-dot" style="background:{color}"></span>{_e(label)}</span>')


def mono(text: object, color: str | None = None, bold: bool = False) -> Html:
    style = ""
    if color:
        style += f"color:{color};"
    if bold:
        style += "font-weight:700;"
    return Html(f'<span class="nb-mono" style="{style}">{_e(text)}</span>')


def bold(text: object) -> Html:
    return Html(f"<b>{_e(text)}</b>")


def two_line(primary: object, secondary: object) -> Html:
    """Bold first line + small mono second line, e.g. a name and its code in a table cell."""
    return Html(
        f'<span style="display:flex;flex-direction:column;gap:2px"><b>{_e(primary)}</b>'
        f'<span class="nb-mono" style="font-size:11px;color:{C.MUTED}">{_e(secondary)}</span></span>'
    )


def join(*parts: object, sep: str = " ") -> Html:
    """Put several Html pieces in one line."""
    return Html(_e(sep).join(_e(p) for p in parts))


def swatch(name: str, color: str) -> Html:
    """Color sample with its name, for the style guide."""
    return Html(
        f'<div style="height:48px;background:{_e(color)};border:2px solid {C.LINE}"></div>'
        f'<span class="nb-mono" style="font-size:11px;color:{C.SOFT}">{_e(name)}</span>'
    )


def steps(labels: Sequence[str], current: int) -> Html:
    items = "".join(f'<li class="{"on" if i == current else ""}">{_e(text)}</li>' for i, text in enumerate(labels))
    return Html(f'<ol class="nb-steps">{items}</ol>')


def meter(share: float, high: bool = False) -> Html:
    """Bordered bar. share in 0..1; high=True uses the ALERT fill, pair it with a tag saying why."""
    fill = "nb-fill high" if high else "nb-fill"
    return Html(f'<span class="nb-meter"><span class="{fill}" style="width:{min(max(share, 0), 1) * 100:.1f}%"></span></span>')


def pct(value: float, comma: bool = False) -> str:
    """Percent for labels: 78%, 1.5%. comma=True for locales that write 1,5%."""
    percent = value * 100
    text = f"{percent:.0f}%" if percent >= 10 else f"{percent:.1f}%"
    return text.replace(".", ",") if comma else text


# ---------------------------------------------------------------- blocks


def page_header(title: str, eyebrow: str | None = None, subtitle: str | None = None, side: Sequence[object] = ()) -> None:
    """Big uppercase mono title. `side`: Html/str items stacked on the right (tags, timestamp)."""
    left = ""
    if eyebrow:
        left += f'<div class="nb-eyebrow">{_e(eyebrow)}</div>'
    left += f"<h1>{_e(title)}</h1>"
    if subtitle:
        left += f"<p>{_e(subtitle)}</p>"
    right = "".join(f"<div>{_e(s)}</div>" for s in side)
    html(f'<div class="nb-header"><div>{left}</div><div class="nb-header-side nb-mono">{right}</div></div>')


def section_label(text: str, meta: str | None = None) -> None:
    """Uppercase mono section title with a rule running to the right: SECTION ─────── meta."""
    meta_html = f'<span class="nb-label-meta">{_e(meta)}</span>' if meta else ""
    html(f'<div class="nb-label"><span>{_e(text)}</span><span class="nb-label-line"></span>{meta_html}</div>')


def status_bar(*parts: object, end: object = None, inside: bool = False) -> None:
    """Thin bar of status items: status_bar(status(True, 'CONNECTED'), tag('EU'), end='UPDATED 14:00').

    inside=True: last element of a panel() -> only a top rule, the panel draws the frame.
    """
    end_html = f'<span class="nb-bar-end">{_e(end)}</span>' if end is not None else ""
    cls = "nb-bar nb-bar-inside" if inside else "nb-bar"
    html(f'<div class="{cls}">' + "".join(f"<span>{_e(p)}</span>" for p in parts) + end_html + "</div>")


def label(text: str) -> None:
    html(f'<span class="nb-lbl">{_e(text)}</span>')


def note(text: object) -> None:
    html(f'<div class="nb-note">{_e(text)}</div>')


def hint(text: str) -> None:
    html(f'<p class="nb-hint">{_e(text)}</p>')


def tips(items: Iterable[str]) -> None:
    """Bulleted list with the motif's glyph as the bullet."""
    html('<ul class="nb-tips">' + "".join(f"<li>{_e(i)}</li>" for i in items) + "</ul>")


def notice(title: str, text: str) -> None:
    """Dashed bar with a warning tag. Standing information, e.g. at the foot of a page."""
    html(f'<div class="nb-disc">{tag(title, "warn")}<span>{_e(text)}</span></div>')


def banner(title: str, text: str, warn: bool = False) -> None:
    cls = "nb-banner warn" if warn else "nb-banner"
    html(f'<div class="{cls}"><b>{_e(title)}</b>{_e(text)}</div>')


def text_card(title: str, text: str) -> None:
    html(f'<div class="nb-card-text"><span class="nb-lbl">{_e(title)}</span><p>{_e(text)}</p></div>')


def figure(src: str, caption: str) -> None:
    html(f'<figure class="nb-fig"><img src="{_e(src)}" alt="{_e(caption)}"><figcaption>{_e(caption)}</figcaption></figure>')


def empty_state(theme: str, text: str) -> None:
    """Nothing to show yet: the mascot and one line saying what to do."""
    html(f'<div class="nb-empty"><img class="nb-px" src="{pixel(f"mascot-{theme}")}" alt=""><span>{_e(text)}</span></div>')


# ---------------------------------------------------------------- data


def stat(label_text: str, value: object, unit: str = "", delta: str = "", active: bool = False) -> Html:
    """One headline number. delta carries its own direction in words or an arrow, never by color alone."""
    unit_html = f'<span class="nb-stat-unit">{_e(unit)}</span>' if unit else ""
    delta_html = f'<span class="nb-stat-delta">{_e(delta)}</span>' if delta else ""
    cls = "nb-stat on" if active else "nb-stat"
    return Html(
        f'<div class="{cls}"><span class="nb-stat-label">{_e(label_text)}</span>'
        f'<span class="nb-stat-value">{_e(value)}{unit_html}</span>{delta_html}</div>'
    )


def stats(*tiles: Html) -> None:
    """A row of stat() tiles that wraps on narrow screens. Mark at most one active."""
    html('<div class="nb-stats">' + "".join(tiles) + "</div>")


def data_card(title: str, groups: Mapping[str, Sequence[tuple[object, object]]]) -> Html:
    """A titled card. groups: {heading: [(label, value), ...]}; a "" heading draws no heading. Values may be Html."""
    body = ""
    for heading, lines in groups.items():
        if heading:
            body += f'<div class="nb-dcard-group">{_e(heading)}</div>'
        body += "".join(f'<div class="nb-dcard-line"><span>{_e(label)}</span><span>{_e(value)}</span></div>' for label, value in lines)
    return Html(f'<div class="nb-dcard"><div class="nb-dcard-title">{_e(title)}</div><div class="nb-dcard-body">{body}</div></div>')


def card_row(*cards: Html) -> None:
    """data_card()s side by side; the row scrolls sideways when they do not fit."""
    html('<div class="nb-cards">' + "".join(cards) + "</div>")


def table(rows: Any, columns: Sequence[str] | None = None, numeric: Sequence[str] = ()) -> None:
    """Small HTML table, styled in both themes. rows: a DataFrame or a list of dicts. Cells may be Html.

    Use it for what people read. st.dataframe draws on a canvas that this CSS cannot reach,
    so it keeps the light base theme; keep it for large grids that need sorting and scrolling.
    """
    records: list[Mapping[str, object]] = rows.to_dict("records") if hasattr(rows, "to_dict") else list(rows)
    names = list(columns) if columns else list(records[0]) if records else []
    head = "".join(f'<th class="{"num" if n in numeric else ""}">{_e(n)}</th>' for n in names)
    body = "".join(
        "<tr>" + "".join(f'<td class="{"num" if n in numeric else ""}">{_e(row.get(n))}</td>' for n in names) + "</tr>" for row in records
    )
    html(f'<div class="nb-table-wrap"><table class="nb-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def ranked_row(
    code: str, name: str, value: str, share: float, high: bool = False, top: bool = False, selected: bool = False, flag: str = "", button: bool = True
) -> Html:
    """One bar of a ranked list. Shown alone through html(), or clickable through widgets.ranked_rows."""
    cls = "nb-row" + (" top" if top else "") + (" sel" if selected else "")
    flag_html = tag(flag, "warn") if flag else ""
    inner = (
        f'<span class="nb-rtop"><span class="nb-rname">{_e(name)}</span>{flag_html}<span class="nb-rpct">{_e(value)}</span></span>{meter(share, high)}'
    )
    if button:
        return Html(f'<button class="{cls}" type="button" data-code="{_e(code)}" aria-label="{_e(name)} {_e(value)}">{inner}</button>')
    return Html(f'<div class="{cls}">{inner}</div>')


def scale_legend(low: str, high: str, colors: Sequence[str] = HEAT_SCALE) -> None:
    """A stepped color scale with its two end labels."""
    scale = "".join(f'<span style="background:{color}"></span>' for color in colors)
    html(f'<div class="nb-legend"><span>{_e(low)}</span><span class="nb-scale" aria-hidden="true">{scale}</span><span>{_e(high)}</span></div>')


def score(value: str, tag_text: str, warn: bool = False) -> None:
    """A large value with a tag beside it, for detail panels."""
    html(f'<div class="nb-score"><span class="nb-score-num">{_e(value)}</span>{tag(tag_text, "warn" if warn else "info")}</div>')


# ---------------------------------------------------------------- containers


def _key(prefix: str, key: str) -> str:
    return prefix + "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in str(key))


@contextmanager
def card(key: str, active: bool = False) -> Iterator[None]:
    """Bordered card container. `active=True` adds the hard offset shadow.

    with card("totals", active=True):
        st.write(...)
    """
    prefix = KEY_CARD_ACTIVE if active else KEY_CARD
    with st.container(key=_key(prefix, key)):
        yield


@contextmanager
def panel(key: str) -> Iterator[None]:
    """Bordered frame with no padding or gaps: a chart plus status_bar(inside=True) under it.

    with panel("forecast"):
        charts.show(chart)
        status_bar(status(True, "CONNECTED"), end="UPDATED 14:00", inside=True)
    """
    with st.container(key=_key(KEY_PANEL, key), gap=None):
        yield


@contextmanager
def split(key: str, spec: Sequence[float], gap: Literal["small", "medium", "large"] = "large") -> Iterator[list[DeltaGenerator]]:
    """st.columns that stack below the S.NARROW breakpoint instead of Streamlit's 640px.

    with split("result", [5, 6]) as (left, right):
        ...
    """
    with st.container(key=_key(KEY_SPLIT, key)):
        yield st.columns(spec, gap=gap)


# ---------------------------------------------------------------- app chrome


def scene(theme: str) -> None:
    """The motif's skyline above the top bar. Decorative, twice over so wide screens stay covered."""
    src = pixel(f"scene-{theme}")
    html(f'<div class="nb-sky" aria-hidden="true"><img class="nb-px" src="{src}" alt=""><img class="nb-px" src="{src}" alt=""></div>')


def brand(name: str, theme: str) -> None:
    html(f'<div class="nb-brand"><img class="nb-px" src="{pixel(f"mark-{theme}")}" alt=""><span>{_e(name)}</span></div>')


# ---------------------------------------------------------------- loading


_LOADER_BLOCKS = 16  # columns of .nb-blocks


class Loader:
    """Loading panel: the walker plus progress in separate placeholders, so updates don't restart its animation."""

    def __init__(self, name: str = "main") -> None:
        self._box = st.container(key=f"nbload_{name}")
        with self._box:
            html('<div class="nb-track" aria-hidden="true"><div class="nb-walk"></div></div>')
            self._title = st.empty()
            self._blocks = st.empty()
            self._stage = st.empty()

    def update(self, title: str, stage: str, done: int, total: int) -> None:
        filled = round(done / total * _LOADER_BLOCKS)
        blocks = "".join(f'<span class="{"on" if i < filled else ""}"></span>' for i in range(_LOADER_BLOCKS))
        self._title.html(f'<div class="nb-big" role="status">{_e(title)}</div>')
        self._blocks.html(f'<div class="nb-blocks" aria-hidden="true">{blocks}</div>')
        self._stage.html(f'<div class="nb-stage">{_e(stage)}</div>')
