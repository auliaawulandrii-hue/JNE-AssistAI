"""Streamlit Community Cloud entrypoint; app.py remains the local entrypoint."""
import runpy
from pathlib import Path

import streamlit as st

from src.cloud_runtime import configure, initialize_cloud

try:
    configure(st.secrets)
    initialize_cloud()
except Exception:
    # Never display secret values, DB connection strings, or traceback to visitors.
    st.set_page_config(page_title="JNE Assist AI", layout="wide")
    st.error("Konfigurasi layanan belum siap. Hubungi pengelola aplikasi.")
    st.stop()

runpy.run_path(str(Path(__file__).resolve().parent / "app.py"), run_name="__main__")
