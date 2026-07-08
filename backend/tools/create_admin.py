"""Generate a bcrypt password hash for the bootstrap admin.

Usage:
    python backend/tools/create_admin.py
    # then enter the password at the prompt

The output is a single line that you set as ADMIN_PASSWORD_HASH in the
backend's environment.
"""

import sys
from pathlib import Path

# Allow running as a script from anywhere.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.auth import hash_password  # noqa: E402


def main() -> None:
    if len(sys.argv) > 1:
        password = sys.argv[1]
    else:
        import getpass
        password = getpass.getpass("Admin password: ")
        confirm = getpass.getpass("Confirm: ")
        if password != confirm:
            print("Passwords do not match", file=sys.stderr)
            sys.exit(1)

    if not password or len(password) < 8:
        print("Password must be at least 8 characters", file=sys.stderr)
        sys.exit(1)

    print()
    print("# Set this as ADMIN_PASSWORD_HASH in your environment / .env")
    print(f"ADMIN_PASSWORD_HASH={hash_password(password)}")


if __name__ == "__main__":
    main()
