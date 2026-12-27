import json
from pathlib import Path

import streamlit as st

UI_FOLDER = Path(__file__).parent / "static_ui"


def load_styles():
    st.html(UI_FOLDER / "style.css")


def run_script(page, task_index=0, attempts=0):
    screen = json.dumps({"page": page, "task": task_index, "attempts": attempts})
    code = (UI_FOLDER / "script.js").read_text(encoding="utf-8")
    st.html(
        "<script>(function () { const SCREEN = " + screen + ";\n" + code + "\n})();</script>",
        unsafe_allow_javascript=True,
    )
