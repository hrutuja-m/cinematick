"""Basic local smoke checks for CinemaTick.

Run from the project root after installing requirements:
    python tests/smoke_check.py
"""

from pathlib import Path

REQUIRED_FILES = [
    "backend/app.py",
    "backend/config.py",
    "backend/security.py",
    "frontend/app.py",
    "scripts/seed_data.cypher",
    "docs/database_design.md",
    "README.md",
    "docker-compose.yml",
    ".env.example",
]


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    missing = [name for name in REQUIRED_FILES if not (root / name).exists()]
    if missing:
        raise SystemExit(f"Missing required files: {missing}")

    seed = (root / "scripts/seed_data.cypher").read_text(encoding="utf-8")
    if "password: '" in seed:
        raise SystemExit("Seed file still contains plain-text password property.")
    if "password_hash" not in seed:
        raise SystemExit("Seed file should create password_hash values.")

    readme = (root / "README.md").read_text(encoding="utf-8")
    for phrase in ["docker compose up -d", "uvicorn backend.app:app", "streamlit run frontend/app.py"]:
        if phrase not in readme:
            raise SystemExit(f"README is missing command: {phrase}")

    print("CinemaTick smoke check passed ✅")


if __name__ == "__main__":
    main()
