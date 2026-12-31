"""Streamlit Community Cloud entrypoint; app.py remains the local entrypoint."""
import runpy
from pathlib import Path

import streamlit as st

from src.cloud_runtime import CloudConfigError, configure, initialize_cloud
from src.cloud_db import CloudStorageError

stage = "CFG_SECRETS_READ"
try:
    configure(st.secrets)
    stage = "DB_STARTUP"
    initialize_cloud()
except Exception as exc:
    # Fixed diagnostic codes only. Do not log the raw exception, DSN, or secrets.
    code = exc.code if isinstance(exc, (CloudConfigError, CloudStorageError)) else stage
    print(f"[JNE CLOUD] Startup diagnostic: {code}", flush=True)
    st.set_page_config(page_title="JNE Assist AI", layout="wide")
    st.error("Konfigurasi layanan belum siap. Hubungi pengelola aplikasi.")
    st.caption(f"Kode diagnostik: {code}")
    st.stop()

runpy.run_path(str(Path(__file__).resolve().parent / "app.py"), run_name="__main__")
