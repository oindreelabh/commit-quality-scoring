# commit-quality-scoring

Score Git commits for project-file relevance, commit-message descriptiveness,
and substantive changes. The scorer uses only Python's standard library and
Git.

```sh
python commit_quality.py --repo /path/to/repository HEAD v1.2.0
```

The command prints JSON with each dimension scored from 0 to 100 and an overall
score. Relevance is a file-type heuristic: source code and configuration score
highest, documentation scores lower, and other files score lowest.
Descriptiveness is estimated from the commit subject and body. Comment-only or
empty diffs are flagged as junk; documentation text is treated as substantive.
These scores are indicators, not a semantic assessment of whether a change
belongs in a particular project.

Run the tests with:

```sh
python -m unittest
```