# Secret scanning

- Before each commit: `pre-commit install` (uses `.pre-commit-config.yaml`, gitleaks).
- Full-history scan (run before the first push and in the final audit, task T091):
  `gitleaks detect --source . --log-opts="--all" --redact`
- Working-tree scan: `gitleaks detect --source . --no-git --redact`
- `.env` files are ignored by `.gitignore`; only `.env.example` files (placeholders) are tracked.
