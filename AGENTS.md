# kin

A command line tool for family research done with AI agents. Python 3.9 or later and Git, nothing else. Read [README.md](README.md) first.

**No real family ever appears here.** Not in code, comments, help text, tests, docs, pictures, issues, branch names or commit messages, and not when the person died centuries ago. Make people and places up. Never copy an example from a family folder, even to reproduce a bug. Rebuild it with invented people.

- `scripts/kin.py` has the commands. `kin_store.py` has the file types, rules and SQLite database. `tree.py` judges claims together. `lint.py` finds what a page says that no claim deals with. `settings.py` reads `kin.json`.
- `goal.py`, `leverage.py`, `letters.py`, `question.py`, `family_view.py`, `scans.py` and `exports.py` make the reports, tree page and GEDCOM. `app/` is the tree page.
- `sample/` and `scripts/sample.py` are the invented family. `tests/` use invented people in throwaway folders. `trial/` is a second invented family with a known true tree, for testing what an agent concludes. Never show an agent under test `trial/answers.py`.
- Anything that differs between families belongs in `kin.json`, not in the code.
- Run `make setup` once and `make check` before a commit. Never skip the hooks. If the leak check stops you, change the text. Don't weaken the check.
