import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from pipeline.bronze.build import build_bronze
from pipeline.bronze.sources import upload_source
from pipeline.bronze.store import BronzeStore
from pipeline.registry import available_models, build_model_schema
from pipeline.silver.approvals import load_approvals
from pipeline.silver.build import build_silver
from pipeline.silver.mapping import map_columns
from pipeline.silver.review import LEAVE, REJECT, apply_review, review_table
import io

def show_upload(filename: str, raw: bytes) -> None:
    source = upload_source(filename, raw)
    store = BronzeStore()
    parquet, meta = build_bronze(source, store)
    df = pd.read_parquet(io.BytesIO(parquet))

    info = store.convert_info(source.name)
    model = st.selectbox("Modell", available_models())
    schema = build_model_schema(model)
    st.caption(f"Källa {source.name}: {info['rows_out']} rader, {len(info['columns'])} kolumner")
    if info["cast_to_str"]:
        st.caption("Blandade typer som lagrades som text: " + ", ".join(info["cast_to_str"]))
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))

    result = map_columns(list(df.columns), schema=schema, approvals=approvals)
    exact, todo = review_table(info["columns"], result, df)

    st.subheader("Mappade säkert")
    st.dataframe(exact, hide_index=True)

    st.subheader("Behöver granskas")
    if todo.empty:
        st.success("Inget att granska.")
    else:
        st.caption("Inget är förifyllt. Välj ett fält för att godkänna, (avvisa) för att avfärda ett förslag, "
                   "eller (lämna) för att vänta.")
        edited = st.data_editor(
            todo, hide_index=True, key=f"review_{source.name}",
            disabled=["column", "example", "status", "suggestion", "score"],
            column_config={"decision": st.column_config.SelectboxColumn(
                "decision", options=[LEAVE, REJECT, *sorted(schema)], required=True)},
        )
        if st.button("Spara beslut"):
            approved, rejected = apply_review(edited, source.name, schema=schema)
            st.session_state["flash"] = f"{approved} godkända, {rejected} avvisade"
            st.rerun()

    if st.button("Bygg Silver"):
        st.session_state["silver_report"] = build_silver(source, store, approvals=load_approvals())
    report = st.session_state.get("silver_report")
    if report and report["source"] == source.name:
        st.subheader("Silver-rapport")
        st.write(f"{report['rows_in']} rader in, {report['rows_out']} ut. "
                 f"Väntar på beslut: {report['pending_suggestions'] or '-'}. Okända: {report['unmapped'] or '-'}.")
        st.dataframe(pd.DataFrame(report["types"]).T)
        st.dataframe(pd.DataFrame(report["quality"]["fields"]).T)
        st.caption(f"Dubblettrader: {report['quality']['duplicate_rows']}")


def main() -> None:
    st.set_page_config(page_title="AutomaticData", layout="wide")
    st.title("Ladda upp en fil")
    uploaded = st.file_uploader("CSV, JSON eller Excel", type=["csv", "json", "xlsx"])
    if uploaded:
        show_upload(uploaded.name, uploaded.getvalue())


if __name__ == "__main__":
    main()