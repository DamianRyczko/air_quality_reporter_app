"""The page's building blocks. app.py calls these and never writes HTML or CSS itself.

Each function builds a small piece of HTML with nb-* classes; how they look is in style.css.
Every text argument is HTML-escaped. A function that returns `Html` returns a ready fragment
that can be passed into another component (for example a tag() as the value of a card line).
"""

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from html import escape

import streamlit as st

from .theme import KEY_PANEL

TAG_KINDS = ("info", "highlight", "neutral", "warn", "bad")


class Html(str):
    """A string that is already safe HTML, so it is not escaped again."""


def _e(value: object) -> str:
    if isinstance(value, Html):
        return str(value)
    return escape("" if value is None else str(value))


def html(fragment: str) -> None:
    """Show an Html fragment built by this module."""
    st.html(str(fragment))


# ---------------------------------------------------------------- inline pieces (return Html)


def tag(text: object, kind: str = "neutral") -> Html:
    """Small bordered uppercase label. kind sets the background: one of TAG_KINDS."""
    kind = kind if kind in TAG_KINDS else "neutral"
    return Html(f'<span class="nb-tag nb-tag-{kind}">{_e(text)}</span>')


def mono(text: object) -> Html:
    """Bold text in the mono font."""
    return Html(f'<b class="nb-mono">{_e(text)}</b>')


def two_line(primary: object, secondary: object) -> Html:
    """A bold first line with a small second line under it, e.g. a pollutant and its concentration."""
    return Html(f'<span class="nb-two-line"><b>{_e(primary)}</b><span>{_e(secondary)}</span></span>')


# ---------------------------------------------------------------- text blocks


def page_header(title: str, eyebrow: str, subtitle: str) -> None:
    """The big page title, with a small line above it and a sentence below."""
    html(f'<div class="nb-header"><div class="nb-eyebrow">{_e(eyebrow)}</div><h1>{_e(title)}</h1><p>{_e(subtitle)}</p></div>')


def section_label(text: str, meta: str) -> None:
    """Section title with a line running to the right: TITLE ───── meta"""
    html(
        f'<div class="nb-label"><span>{_e(text)}</span><span class="nb-label-line"></span>'
        f'<span class="nb-label-meta">{_e(meta)}</span></div>'
    )


def label(text: str) -> None:
    html(f'<span class="nb-lbl">{_e(text)}</span>')


def note(text: str) -> None:
    html(f'<div class="nb-note">{_e(text)}</div>')


def banner(title: str, text: str) -> None:
    """A warning box: something went wrong and the user should know."""
    html(f'<div class="nb-banner"><b>{_e(title)}</b>{_e(text)}</div>')


# ---------------------------------------------------------------- data


def stat(label_text: str, value: object, unit: str = "", delta: str = "", active: bool = False) -> Html:
    """One headline number. active=True gives it the hard shadow; use it on one tile only."""
    unit_html = f'<span class="nb-stat-unit">{_e(unit)}</span>' if unit else ""
    delta_html = f'<span class="nb-stat-delta">{_e(delta)}</span>' if delta else ""
    cls = "nb-stat on" if active else "nb-stat"
    return Html(
        f'<div class="{cls}"><span class="nb-stat-label">{_e(label_text)}</span>'
        f'<span class="nb-stat-value">{_e(value)}{unit_html}</span>{delta_html}</div>'
    )


def stats(*tiles: Html) -> None:
    """A row of stat() tiles that wraps on narrow screens."""
    html('<div class="nb-stats">' + "".join(tiles) + "</div>")


def data_card(title: str, groups: Mapping[str, Sequence[tuple[object, object]]]) -> Html:
    """A titled card. groups: {heading: [(label, value), ...]}; a "" heading draws no heading. Values may be Html."""
    body = ""
    for heading, lines in groups.items():
        if heading:
            body += f'<div class="nb-dcard-group">{_e(heading)}</div>'
        for line_label, value in lines:
            body += f'<div class="nb-dcard-line"><span>{_e(line_label)}</span><span>{_e(value)}</span></div>'
    return Html(
        f'<div class="nb-dcard"><div class="nb-dcard-title">{_e(title)}</div><div class="nb-dcard-body">{body}</div></div>'
    )


def card_row(*cards: Html) -> None:
    """data_card()s side by side; the row scrolls sideways when they do not fit."""
    html('<div class="nb-cards">' + "".join(cards) + "</div>")


# ---------------------------------------------------------------- chart frame


@contextmanager
def panel(key: str) -> Iterator[None]:
    """A bordered frame with no gaps inside: a chart with a status_bar() under it.

    with panel("model"):
        charts.show(chart, key="model")
        status_bar("OSTATNI POMIAR 12:00", end="CZAS POLSKI")
    """
    with st.container(key=KEY_PANEL + key, gap=None):
        yield


def status_bar(text: str, end: str) -> None:
    """The thin bar at the bottom of a panel(): text on the left, `end` on the right."""
    html(f'<div class="nb-bar"><span>{_e(text)}</span><span class="nb-bar-end">{_e(end)}</span></div>')
