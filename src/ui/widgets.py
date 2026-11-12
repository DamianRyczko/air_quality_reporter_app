"""Interactive pieces Streamlit lacks, built on Components v2 (no iframe, so they follow the theme)."""

import json

import streamlit as st

from .components import Html, _e, ranked_row

# Rows are real buttons, so keyboard and touch work and each has a role and name.
_ROWS_JS = """
export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  let rows = parentElement.querySelector('.nb-rows');
  if (!rows) {
    rows = document.createElement('div');
    rows.className = 'nb-rows';
    parentElement.appendChild(rows);
    rows.addEventListener('click', (e) => {
      const button = e.target.closest('button[data-code]');
      if (button) rows.trigger('open', button.dataset.code);
    });
  }
  rows.trigger = setTriggerValue;
  if (rows.dataset.signature !== data.signature) {
    rows.dataset.signature = data.signature;
    rows.innerHTML = data.html;
  }
}
"""

_rows = st.components.v2.component("nb_ranked_rows", js=_ROWS_JS, isolate_styles=False)


def ranked_rows(rows: list[dict], key: str) -> str | None:
    """Clickable ranked bars. rows are ranked_row() arguments. Returns the code clicked in this run, if any."""
    markup = Html("".join(ranked_row(**row) for row in rows))
    signature = json.dumps([[row["code"], row["value"], row.get("top"), row.get("selected")] for row in rows])
    result = _rows(key=key, data={"html": _e(markup), "signature": signature}, on_open_change=lambda: None)
    return result.open
