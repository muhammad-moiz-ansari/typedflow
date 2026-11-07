"""Optional offline viewer. Start: streamlit run app/inspector.py"""

from pathlib import Path
import sys

# Works from a source checkout as well as an installed editable package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from typedflow.inspection import graphviz, load_records, mermaid, normalize_record


def render_record(st, record):
    """Pure presentation boundary, injectable for headless tests."""
    row = normalize_record(record)
    st.caption(f"{row.get('evidence_kind', 'Unspecified evidence')} · {row.get('run_id', row.get('case', 'No run ID'))}")
    if row.get("offline"):
        st.caption("Offline replay of recorded evidence; no new model observation.")
    if "acceptance_pass" in row:
        st.caption("Acceptance check: " + ("passed" if row["acceptance_pass"] else "not passed"))
    st.subheader("Final outcome")
    st.json(row["outcome"])
    st.subheader("Workflow versions")
    versions = row["spec_versions"]
    if not versions:
        st.info("No workflow versions were recorded.")
    for start in range(0, len(versions), 2):
        for column, version in zip(st.columns(2), versions[start:start+2]):
            column.markdown(f"**Version {version.get('version', start)} · {version.get('created_by', 'unknown')}**")
            column.mermaid_chart(mermaid(version["spec"]))
            with column.expander("Graphviz alternative"):
                st.graphviz_chart(graphviz(version["spec"]))
            column.code(mermaid(version["spec"]), language="mermaid")
            column.write("Validation")
            column.json(version.get("validation_report") or {"status": "not recorded"})
            column.write("Diff from previous version")
            column.json(version.get("diff_from_prev", []))
            with column.expander("Workflow JSON"):
                st.json(version["spec"])
    if row.get("runtime_spec_versions") and versions and versions[0]["spec"].get("spec_version") == "tfdag/1":
        with st.expander("Compiled runtime TFSM versions"):
            st.json(row["runtime_spec_versions"])
    for title, field in (("Trace timeline", "trace"), ("Failures", "failures"),
                         ("Recovery decisions and approvals", "recovery_decisions"),
                         ("Usage and cost", "cost")):
        st.subheader(title)
        if not row[field]:
            st.info(f"No {title.lower()} recorded.")
        else:
            st.json(row[field])
    with st.expander("Call usage and recording metadata"):
        st.json({key: row.get(key) for key in ("llm_calls", "recovery_calls", "model_profile", "provenance",
                                              "faults_realised", "faults_rejected", "generation_error")})


def main():
    import streamlit as st
    st.set_page_config(page_title="TypedFlow inspector", layout="wide")
    st.title("TypedFlow run inspector")
    st.caption("Read saved evidence offline. Loading a recording never executes a workflow or model.")
    path = st.text_input("Recording path", "results/phase7_demo/approved.json")
    upload = st.file_uploader("Or upload a JSON/JSONL recording", type=["json", "jsonl"])
    try:
        records = load_records(upload.getvalue().decode("utf-8-sig") if upload else Path(path))
        selected = st.selectbox("Run", range(len(records)), format_func=lambda i:
                                f"{i+1}: {records[i].get('run_id', records[i].get('case', 'unnamed run'))}")
        render_record(st, records[selected])
    except (OSError, ValueError, TypeError, KeyError, UnicodeError) as exc:
        st.error(f"Cannot load recording: {exc}")


if __name__ == "__main__":
    main()
