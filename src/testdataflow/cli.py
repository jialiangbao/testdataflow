from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from .config import Settings
from .db import Database
from .models import User
from .security import hash_password


def _open_database(settings: Settings) -> Database:
    database = Database(settings.database_url)
    database.create_all()
    return database


def cmd_run(args: argparse.Namespace) -> int:
    import uvicorn

    settings = Settings.from_env()
    host = args.host or settings.host
    port = args.port or settings.port
    uvicorn.run(
        "testdataflow.main:create_app",
        factory=True,
        host=host,
        port=port,
        reload=args.reload,
    )
    return 0


def cmd_create_user(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    database = _open_database(settings)
    with database.SessionLocal() as session:
        if session.scalar(select(User.id).where(User.username == args.username)) is not None:
            print(f"User '{args.username}' already exists", file=sys.stderr)
            return 1
        session.add(
            User(
                username=args.username,
                email=args.email,
                display_name=args.display_name or args.username,
                password_hash=hash_password(args.password),
                role=args.role,
                is_active=True,
            )
        )
        session.commit()
    print(f"Created user '{args.username}' ({args.role})")
    return 0


def cmd_reset_password(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    database = _open_database(settings)
    with database.SessionLocal() as session:
        user = session.scalar(select(User).where(User.username == args.username))
        if user is None:
            print(f"User '{args.username}' not found", file=sys.stderr)
            return 1
        user.password_hash = hash_password(args.password)
        session.commit()
    print(f"Password updated for '{args.username}'")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tdf", description="TestDataFlow CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Start the web/API server")
    run.add_argument("--host")
    run.add_argument("--port", type=int)
    run.add_argument("--reload", action="store_true")
    run.set_defaults(func=cmd_run)

    create = sub.add_parser("create-user", help="Create a user")
    create.add_argument("username")
    create.add_argument("password")
    create.add_argument("--email")
    create.add_argument("--display-name")
    create.add_argument("--role", choices=["admin", "member"], default="member")
    create.set_defaults(func=cmd_create_user)

    reset = sub.add_parser("reset-password", help="Reset a user's password")
    reset.add_argument("username")
    reset.add_argument("password")
    reset.set_defaults(func=cmd_reset_password)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
