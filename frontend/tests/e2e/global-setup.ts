import { execFileSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));

/** Generates the sample files (valid, over-limit and unsupported) the scenarios upload. */
export default function globalSetup() {
  const backend = path.resolve(here, "../../../backend");
  execFileSync(path.join(backend, ".venv", "Scripts", "python.exe"), [
    path.join(backend, "scripts", "make_e2e_fixtures.py"),
    path.resolve(here, ".fixtures"),
  ]);
}
