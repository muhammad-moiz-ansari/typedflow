"""Offline record loading and safe diagram text; no runtime or UI dependencies."""

from copy import deepcopy
import json
from pathlib import Path


def normalize_record(value):
    """Accept interactive/experiment records and earlier wrapped runtime evidence."""
    if not isinstance(value, dict):
        raise ValueError("A run record must be a JSON object")
    row = deepcopy(value)
    wrapper = "runtime" if "runtime" in row else "result"
    if wrapper in row and not isinstance(row[wrapper], dict):
        raise ValueError(f"{wrapper} must be a runtime object")
    if isinstance(row.get(wrapper), dict):
        result = row.pop(wrapper)
        row.update(result)
    if not any(key in row for key in ("outcome", "terminal", "spec_versions", "trace")):
        raise ValueError("Object contains no recognized run fields")
    for field in ("spec_versions", "trace", "failures", "recovery_decisions", "llm_calls", "recovery_calls"):
        if field not in row:
            row[field] = []
        if not isinstance(row[field], list) or any(not isinstance(item, dict) for item in row[field]):
            raise ValueError(f"{field} must be a list of objects")
    for version in row["spec_versions"]:
        if not isinstance(version.get("spec"), dict):
            raise ValueError("Each workflow version needs a spec object")
        spec = version["spec"]
        for field, key in (("states", "name"), ("transitions", "id"), ("nodes", "id")):
            if field in spec and (not isinstance(spec[field], list) or any(
                    not isinstance(item, dict) or not isinstance(item.get(key), str) for item in spec[field])):
                raise ValueError(f"Recorded {field} need objects with string {key} fields")
    row.setdefault("outcome", {key: row.get(key) for key in
                              ("terminal", "final_output", "end_reason", "runtime_failure")})
    if isinstance(row.get("oracle"), dict) and isinstance(row["outcome"], dict):
        row["outcome"].setdefault("oracle_pass", row["oracle"].get("passed"))
    for field in ("outcome", "cost"):
        row.setdefault(field, {})
        if not isinstance(row[field], dict):
            raise ValueError(f"{field} must be an object")
    return row


def load_records(source):
    """Load a JSON object or JSONL stream, including useful line-specific errors."""
    text = source.read_text(encoding="utf-8-sig") if isinstance(source, Path) else source
    if not isinstance(text, str) or not text.strip():
        raise ValueError("The recording is empty")
    try:
        return [normalize_record(json.loads(text))]
    except json.JSONDecodeError:
        records = []
        for line_number, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                records.append(normalize_record(json.loads(line)))
            except (ValueError, TypeError) as exc:
                raise ValueError(f"Invalid recording at line {line_number}: {exc}") from exc
        return records


def select_record(records, run_id=None):
    """Never silently select an arbitrary run from a multi-run file."""
    if run_id is None:
        if len(records) != 1:
            raise ValueError("Multiple runs found; select one with --run <run_id>")
        return records[0]
    matches = [row for row in records if row.get("run_id") == run_id]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one matching run: {run_id}")
    return matches[0]


def label(value):
    """Keep labels on one line and prevent diagram syntax injection."""
    return str(value).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(
        ">", "&gt;").replace("\n", " ").replace("\r", " ").replace("\\", "/")


def mermaid(spec):
    """Render TFSM or input DAG with generated identifiers, never raw state names."""
    if spec.get("spec_version") == "tfdag/1":
        nodes = spec.get("nodes", [])
        ids = {node["id"]: f"n{i}" for i, node in enumerate(nodes)}
        lines = ["flowchart LR"]
        for node in nodes:
            lines.append(f'    {ids[node["id"]]}["{label(node["id"])}: {label(node.get("tool", ""))}"]')
            for dep in node.get("deps", []):
                if dep in ids:
                    lines.append(f'    {ids[dep]} --> {ids[node["id"]]}')
        return "\n".join(lines)
    states = spec.get("states", [])
    ids = {state["name"]: f"s{i}" for i, state in enumerate(states)}
    lines = ["stateDiagram-v2"]
    for state in states:
        lines.append(f'    state "{label(state["name"])}" as {ids[state["name"]]}')
        if state.get("terminal"):
            lines.append(f'    {ids[state["name"]]} --> [*] : {label(state["terminal"])}')
    if spec.get("initial") in ids:
        lines.append(f'    [*] --> {ids[spec["initial"]]}')
    for transition in spec.get("transitions", []):
        if transition.get("source") in ids and transition.get("dest") in ids:
            caption = label(transition.get("id", "")) + " " + label(transition.get("action", {}).get("tool", ""))
            if transition.get("guard"):
                caption += " [guard]"
            lines.append(f'    {ids[transition["source"]]} --> {ids[transition["dest"]]} : {caption}')
    return "\n".join(lines)


def graphviz(spec):
    """Local Graphviz counterpart for an offline Streamlit diagram preview."""
    quote = lambda value: json.dumps(str(value), ensure_ascii=True)
    lines = ["digraph workflow { rankdir=LR;"]
    if spec.get("spec_version") == "tfdag/1":
        for node in spec.get("nodes", []):
            lines.append(f'{quote(node["id"])} [label={quote(node["id"] + ": " + node.get("tool", ""))}];')
            lines.extend(f'{quote(dep)} -> {quote(node["id"])};' for dep in node.get("deps", []))
    else:
        for state in spec.get("states", []):
            shape = "doublecircle" if state.get("terminal") else "circle"
            lines.append(f'{quote(state["name"])} [shape={shape}];')
        for t in spec.get("transitions", []):
            caption = t.get("id", "") + ": " + t.get("action", {}).get("tool", "")
            if t.get("guard"):
                caption += " [guard]"
            lines.append(f'{quote(t.get("source", ""))} -> {quote(t.get("dest", ""))} [label={quote(caption)}];')
    return "\n".join([*lines, "}"])


def print_record(record, *, show=False, emit=print):
    """Present all required inspection sections without running any tools/model."""
    row = normalize_record(record)
    emit(f"Run: {row.get('run_id', '(unassigned)')} [{row.get('evidence_kind', 'unspecified evidence')}]")
    for index, version in enumerate(row["spec_versions"]):
        emit(f"Workflow version {version.get('version', index)} ({version.get('created_by', 'unknown')})")
        emit("Validation: " + json.dumps(version.get("validation_report"), ensure_ascii=False))
        emit(mermaid(version["spec"]))
        emit("Diff: " + json.dumps(version.get("diff_from_prev", []), ensure_ascii=False))
        if show:
            emit(json.dumps(version["spec"], indent=2, ensure_ascii=False))
    if not row["spec_versions"]:
        emit("No workflow versions recorded")
    for title, field in (("Trace", "trace"), ("Failures", "failures"),
                         ("Recovery decisions", "recovery_decisions"), ("Usage", "cost"), ("Final outcome", "outcome")):
        emit(title + ": " + json.dumps(row[field], ensure_ascii=False))
