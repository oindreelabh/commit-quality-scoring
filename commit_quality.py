#!/usr/bin/env python3
"""Heuristic quality scoring for Git commits."""

import argparse
import json
import subprocess
from pathlib import Path


SOURCE_EXTENSIONS = {
    ".c", ".cc", ".cpp", ".cs", ".css", ".go", ".h", ".hpp", ".html",
    ".java", ".js", ".jsx", ".kt", ".php", ".py", ".rb", ".rs", ".scala",
    ".scss", ".sh", ".sql", ".swift", ".ts", ".tsx", ".vue",
}
CONFIG_EXTENSIONS = {
    ".cfg", ".gradle", ".ini", ".json", ".lock", ".make", ".properties",
    ".toml", ".xml", ".yaml", ".yml",
}
DOCUMENTATION_EXTENSIONS = {".md", ".mdx", ".rst", ".txt"}
CONFIG_FILENAMES = {"dockerfile", "makefile"}
VAGUE_SUBJECTS = {"change", "changes", "fix", "misc", "stuff", "update", "wip"}


def _git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def _is_comment(line, in_block_comment):
    text = line.strip()
    if not text:
        return False, in_block_comment

    if in_block_comment:
        return True, "*/" not in text
    if text.startswith(("//", "#", "--", "<!--", "/*")):
        return True, text.startswith("/*") and "*/" not in text
    if text.startswith("*") and text.endswith("*/"):
        return True, False
    return False, False


def _relevance(paths):
    if not paths:
        return 0

    total = 0
    for path in paths:
        name = Path(path).name.lower()
        extension = Path(path).suffix.lower()
        if extension in SOURCE_EXTENSIONS or extension in CONFIG_EXTENSIONS:
            total += 100
        elif name in CONFIG_FILENAMES:
            total += 100
        elif extension in DOCUMENTATION_EXTENSIONS:
            total += 45
        else:
            total += 20
    return total / len(paths)


def _descriptiveness(subject, body):
    if not subject:
        return 0
    score = min(75, 25 + len(subject) * 1.25)
    if body.strip():
        score += min(25, len(body.strip()) / 4)
    if subject.lower().strip().rstrip(".!") in VAGUE_SUBJECTS:
        score -= 40
    return max(0, min(100, score))


def score_commit(repo, revision):
    """Return heuristic quality scores for a commit in ``repo``."""
    repo = Path(repo).resolve()
    commit = _git(repo, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}").strip()
    message = _git(repo, "show", "-s", "--format=%s%n%b", commit)
    subject, _, body = message.partition("\n")
    paths = [
        path for path in _git(
            repo, "diff-tree", "--root", "--no-commit-id", "-r", "--name-only", "-z", commit
        ).split("\0")
        if path
    ]

    diff = _git(repo, "show", "--format=", "--no-ext-diff", "--unified=0", "--no-renames", commit)
    changed_lines = 0
    meaningful_lines = 0
    current_path = ""
    in_block_comment = False
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            current_path = line[6:]
            in_block_comment = False
        elif line.startswith("--- a/"):
            current_path = line[6:]
            in_block_comment = False
        elif line.startswith(("+++", "---", "@@", "\\ ")):
            continue
        elif line.startswith(("+", "-")):
            content = line[1:]
            if not content.strip():
                continue
            changed_lines += 1
            extension = Path(current_path).suffix.lower()
            if extension not in SOURCE_EXTENSIONS:
                meaningful_lines += 1
                continue
            is_comment, in_block_comment = _is_comment(content, in_block_comment)
            if not is_comment:
                meaningful_lines += 1

    relevance = _relevance(paths)
    descriptiveness = _descriptiveness(subject, body)
    substance = 100 * meaningful_lines / changed_lines if changed_lines else 0
    overall = 0.35 * relevance + 0.30 * descriptiveness + 0.35 * substance
    return {
        "commit": commit,
        "subject": subject,
        "scores": {
            "relevance": round(relevance, 1),
            "descriptiveness": round(descriptiveness, 1),
            "substantive_changes": round(substance, 1),
            "overall": round(overall, 1),
        },
        "junk": substance == 0,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Score the quality of one or more Git commits.")
    parser.add_argument("commits", nargs="+", help="commit hashes, branches, or tags to score")
    parser.add_argument("--repo", default=".", help="Git repository path (default: current directory)")
    args = parser.parse_args(argv)

    try:
        results = [score_commit(args.repo, revision) for revision in args.commits]
    except (OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
