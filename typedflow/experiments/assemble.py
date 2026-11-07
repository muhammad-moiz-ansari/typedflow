"""Prepare disposable dev integration from a local ref without merging branches."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess


def tree_hash(root: Path) -> str:
    """Hash actual package sources/resources independently of absolute paths."""
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix in {".py", ".json", ".md"} and "__pycache__" not in path.parts:
            digest.update(path.relative_to(root).as_posix().encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def assemble(repo: Path, destination: Path, ref: str = "origin/dev-raahim") -> dict:
    """Copy Moiz's current package plus selected exact team source into a fresh path."""
    repo, destination = repo.resolve(), destination.resolve()
    if (destination.exists() or destination == repo or repo.is_relative_to(destination)
            or any(destination.is_relative_to(repo / folder) for folder in ("typedflow", "configs"))):
        raise ValueError("Integration destination must be a fresh directory outside the source package")
    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True).stdout
    sha = git("rev-parse", "--verify", ref).decode().strip()
    head = git("rev-parse", "HEAD").decode().strip()
    paths = git("ls-tree", "-r", "--name-only", ref, "--", "typedflow", "configs/models.yaml").decode().splitlines()
    selected = [path for path in paths if (
        path.startswith("typedflow/catalog/domains/product/")
        or path.startswith("typedflow/tasks/templates/product_")
        or (path.startswith("typedflow/baselines/manual/product_") and path.endswith(".json"))
        or path in {"typedflow/tasks/product_builder.py", "typedflow/tasks/build_tasks.py", "configs/models.yaml",
                    "typedflow/eval/__init__.py", "typedflow/eval/oracle.py", "typedflow/eval/metrics.py",
                    "typedflow/eval/stats.py", "typedflow/eval/tables.py"})]
    # Read all required content before creating the destination.
    contents = {path: git("show", f"{ref}:{path}") for path in selected}
    for needed in ("configs/models.yaml", "typedflow/eval/oracle.py", "typedflow/eval/tables.py", "typedflow/tasks/build_tasks.py"):
        if needed not in contents:
            raise ValueError(f"Missing integration dependency on {ref}: {needed}")
    destination.mkdir(parents=True)
    shutil.copytree(repo / "typedflow", destination / "typedflow", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copytree(repo / "configs", destination / "configs")
    manifest = {"git_sha": head, "source_mode": "isolated_worktree_assembly", "team_ref": ref, "team_sha": sha,
                "team_file_sha256": {}, "sherpa_sha": None}
    integrated = (repo / 'typedflow/eval/run.py').is_file()
    for name, content in contents.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes().replace(b"\r\n", b"\n") != content.replace(b"\r\n", b"\n"):
            if integrated:
                # Integration is already present: the current checkout, not a
                # historical teammate ref, is authoritative for existing files.
                manifest['source_mode'] = 'integrated_checkout_copy'
                manifest.setdefault('integrated_overrides', {})[name] = {
                    'reference_sha256': hashlib.sha256(content).hexdigest(),
                    'copied_sha256': hashlib.sha256(target.read_bytes()).hexdigest()}
                continue
            raise ValueError(f"Ref file conflicts with current local source: {name}")
        target.write_bytes(content)
        manifest["team_file_sha256"][name] = hashlib.sha256(content).hexdigest()
    # The local fork pin is read without editing/querying its Git working tree.
    git_dir = repo.parent / "sherpa/.git"
    if git_dir.is_dir():
        value = (git_dir / "HEAD").read_text().strip()
        if value.startswith("ref: "):
            path = git_dir / value[5:]
            value = path.read_text().strip() if path.exists() else None
        manifest["sherpa_sha"] = value
    manifest["source_sha256"] = tree_hash(destination / "typedflow")
    manifest["sherpa_source_sha256"] = tree_hash(repo.parent / "sherpa/src/sherpa_ai")
    (destination / "integration-provenance.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (destination / "run_pilot.py").write_text(
        "from pathlib import Path\nimport sys\nsys.path.insert(0,str(Path(__file__).resolve().parent))\n"
        "from typedflow.experiments.pilot import main\nraise SystemExit(main())\n", encoding="utf-8")
    return manifest


def main(argv=None):
    """CLI for assembling dev integration only; no fetching, inference or Git writes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--ref", default="origin/dev-raahim")
    args = parser.parse_args(argv)
    manifest = assemble(args.repo, args.out_dir, args.ref)
    print(json.dumps({"out_dir": str(args.out_dir.resolve()), "team_sha": manifest["team_sha"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
