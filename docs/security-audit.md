# Security audit (task T091)

Run on 2026-12-03 against branch `main` (2 commits) plus the uncommitted working tree.

## Results

| Check | Command / method | Result |
|---|---|---|
| Git history | `gitleaks detect --log-opts=main --redact` (gitleaks via Docker) | 2 commits scanned, **no leaks** |
| Working tree | `gitleaks detect --no-git --redact` with `.gitleaks.toml` | **no leaks** (scanned ~29 MB) |
| Real credential values | Each secret from the local `backend/.env` (Gemini key, Anthropic key, Mongo URI and its password, AWS key id and secret) searched with `git log -S` over all branches and `git grep` over tracked files | **0 history commits, 0 tracked files** for every value |
| Tracked env files | `git ls-files` | only `backend/.env.example` and `frontend/.env.example` (placeholders) |
| Ignore rules | `git check-ignore -v backend/.env frontend/.env` | both ignored by `.gitignore` line 2 |
| Built frontend | `backend/tests/unit/test_security.py::test_built_bundle_contains_no_secret_variable_names` | bundle and source contain none of the secret variable names |
| ACL usage | `test_no_acl_argument_anywhere_in_the_backend_code` | no ACL argument anywhere in `backend/app` |
| Logs | `tests/integration/test_failures*.py`, `tests/unit/test_logging_redaction.py` | injected secrets never appear in responses or logs, including tracebacks |

## Findings and fixes during the audit

1. **Secrets in log tracebacks (fixed).** A MongoDB failure logged a traceback quoting the driver message, which contained the connection URI and password. `RedactingFilter` now redacts tracebacks, including chained causes.
2. **Unfiltered fallback logging (fixed).** With no root log handler, Python used an unfiltered stderr handler. `install_log_redaction` now guarantees a filtered handler.
3. **Gitleaks false positives (allowlisted).** The default rules flag fake strings in `backend/tests/conftest.py` and `backend/scripts/e2e_server.py` (`gem-secret-…`, `dbpass-secret`, `e2e-…-key`). `.gitleaks.toml` allowlists those exact fake patterns, not the files, so a real key pasted into those files would still be reported. It also skips `.venv`, `node_modules`, `dist`, test output and the git-ignored `backend/.env`.

## Notes

- `.git/refs` contains stray `desktop.ini` files (created by the folder-sync tool). Git prints "ignoring broken ref" warnings and `gitleaks --log-opts="--all"` fails on them. Scan with `--log-opts=main` instead, or delete those files.
- No credential was ever committed, so no rotation was required for exposure. Rotate any key that you pasted into chats, tickets or screenshots.
- Re-run the history scan after every future commit batch and before submission.
