# Secret scanning

- Before each commit: `pip install pre-commit && pre-commit install` (uses `.pre-commit-config.yaml`, gitleaks).
- Gitleaks config: `.gitleaks.toml` (default rules, a narrow allowlist for the fake test strings).
- Without installing gitleaks, run it through Docker from the repository root:

```bash
# history of the main branch
docker run --rm -v "$PWD:/repo" zricethezav/gitleaks:latest detect --source=/repo --config=/repo/.gitleaks.toml --log-opts=main --redact
# working tree
docker run --rm -v "$PWD:/repo" zricethezav/gitleaks:latest detect --source=/repo --config=/repo/.gitleaks.toml --no-git --redact
```

- `.env` files are ignored by `.gitignore`; only `.env.example` files (placeholders) are tracked.
- Latest results: [security-audit.md](security-audit.md).
