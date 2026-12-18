"""Çalıştırma: uv run --env-file .env streamlit run frontend/app.py."""

import sys
from pathlib import Path

import streamlit as st

# `streamlit run` yalnız frontend/ klasörünü sys.path'e ekler; API modelleri repo kökündedir.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

st.set_page_config(page_title="BMU | Matematik Çözüm Laboratuvarı", page_icon="∑", layout="wide")

from frontend import theme  # noqa: E402

theme.apply()
st.navigation(
    [
        st.Page("solve.py", title="Soru Çözümü", icon=":material/calculate:", default=True),
        st.Page("results.py", title="Deney Sonuçları", icon=":material/bar_chart:"),
    ],
    position="top",
).run()
