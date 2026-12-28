"""Administration commands.

    python -m core.cli create-user --email you@example.com [--name "Name"]
    python -m core.cli set-password --email you@example.com

The password is read from the terminal (or stdin with --password-stdin).
"""

import argparse
import asyncio
import getpass
import sys

from sqlalchemy import func, select

from core.database import dispose_engine, session_scope
from core.models import User
from core.security import hash_password

MIN_PASSWORD_LENGTH = 10


def _read_password(from_stdin: bool) -> str:
    if from_stdin:
        password = sys.stdin.readline().rstrip("\n")
    else:
        password = getpass.getpass("Password: ")
        if getpass.getpass("Repeat password: ") != password:
            raise SystemExit("Passwords do not match")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise SystemExit(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    return password


async def create_user(email: str, name: str | None, password: str) -> None:
    async with session_scope() as session:
        exists = await session.scalar(select(User.id).where(func.lower(User.email) == email))
        if exists is not None:
            raise SystemExit(f"User {email} already exists (use set-password)")
        session.add(User(email=email, display_name=name, password_hash=hash_password(password)))
    print(f"Created user {email}")


async def set_password(email: str, password: str) -> None:
    async with session_scope() as session:
        user = await session.scalar(select(User).where(func.lower(User.email) == email))
        if user is None:
            raise SystemExit(f"User {email} not found")
        user.password_hash = hash_password(password)
    print(f"Password updated for {email}")


async def _main(args: argparse.Namespace) -> None:
    email = args.email.strip().lower()
    password = _read_password(args.password_stdin)
    try:
        if args.command == "create-user":
            await create_user(email, args.name, password)
        else:
            await set_password(email, password)
    finally:
        await dispose_engine()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m core.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("create-user", "set-password"):
        p = sub.add_parser(name)
        p.add_argument("--email", required=True)
        p.add_argument("--password-stdin", action="store_true")
        if name == "create-user":
            p.add_argument("--name")
    asyncio.run(_main(parser.parse_args(argv)))


if __name__ == "__main__":
    main()
