"""Administration commands. Run from the backend folder (they use the database in .env):

    uv run python -m app.cli create-user --email ana@example.com --name "Ana Souza" \
        --role Administrator
    uv run python -m app.cli create-demo-users
    uv run python -m app.cli set-api-db-password
    uv run python -m app.cli set-readonly-db-password

create-user asks for the password in the terminal (it is not echoed and never stored in plain
text). create-demo-users creates one account per role, all with DEMO_USERS_PASSWORD from .env.
set-api-db-password lets the database role ooad_api sign in, with POSTGRES_API_PASSWORD from .env.
set-readonly-db-password does the same for ooad_readonly (Power BI), with
POSTGRES_READONLY_PASSWORD.
"""

import argparse
import getpass
import sys

from psycopg import sql
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_engine, get_session_factory
from app.modules.auth import repository
from app.modules.auth.service import UserCreationError, create_user

ROLES = ("Administrator", "Operations Manager", "Maintenance Analyst", "Data Analyst", "Viewer")
DEMO_USERS = [
    ("demo.admin@ooad.example", "Demo Administrator", "Administrator"),
    ("demo.operations@ooad.example", "Demo Operations Manager", "Operations Manager"),
    ("demo.maintenance@ooad.example", "Demo Maintenance Analyst", "Maintenance Analyst"),
    ("demo.analyst@ooad.example", "Demo Data Analyst", "Data Analyst"),
    ("demo.viewer@ooad.example", "Demo Viewer", "Viewer"),
]  # .example is a reserved domain: these addresses can never reach a real mailbox


def create_demo_users(session: Session, password: str) -> list[str]:
    """Create the missing demo accounts and return their e-mails. Existing ones stay as they are."""
    created = []
    for email, name, role in DEMO_USERS:
        if repository.get_user_by_email(session, email) is None:
            create_user(session, email, name, password, role)
            created.append(email)
    session.commit()
    return created


def _create_user(args: argparse.Namespace) -> int:
    password = getpass.getpass("Password (not shown): ")
    if password != getpass.getpass("Repeat password: "):
        print("Passwords do not match.", file=sys.stderr)
        return 1
    with get_session_factory()() as session:
        try:
            user = create_user(session, args.email, args.name, password, args.role)
        except UserCreationError as error:
            print(f"User not created: {error}", file=sys.stderr)
            return 1
        session.commit()
        print(f"Created user {user.email} with role {args.role} (id {user.id}).")
    return 0


def _create_demo_users(_: argparse.Namespace) -> int:
    secret = get_settings().demo_users_password
    password = secret.get_secret_value() if secret else ""
    if not password or "change-me" in password:
        print("Set DEMO_USERS_PASSWORD in .env first (at least 12 characters).", file=sys.stderr)
        return 1
    with get_session_factory()() as session:
        try:
            created = create_demo_users(session, password)
        except UserCreationError as error:
            print(f"Demo users not created: {error}", file=sys.stderr)
            return 1
    for email in created:
        print(f"Created {email}")
    print(f"{len(created)} created, {len(DEMO_USERS) - len(created)} already existed.")
    return 0


API_DB_ROLE = "ooad_api"  # created by migration 0004
READONLY_DB_ROLE = "ooad_readonly"  # created by migration 0006
MIN_DB_PASSWORD_LENGTH = 16


def _enable_db_role(role: str, secret: SecretStr | None, variable: str) -> int:
    """Turn on LOGIN for a database role with a password from .env. Runs as the owner role."""
    password = secret.get_secret_value() if secret else ""
    if len(password) < MIN_DB_PASSWORD_LENGTH or "change-me" in password:
        print(
            f"Set {variable} in .env first ({MIN_DB_PASSWORD_LENGTH}+ characters).",
            file=sys.stderr,
        )
        return 1
    statement = sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD {}").format(
        sql.Identifier(role), sql.Literal(password)
    )
    connection = get_engine().raw_connection()
    try:
        with connection.driver_connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,))
            if cursor.fetchone() is None:
                print(f"Role {role} not found: run the migrations first.", file=sys.stderr)
                return 1
            cursor.execute(statement)
        connection.commit()
    finally:
        connection.close()
    print(f"Database role {role} can now sign in with {variable}.")
    return 0


def _set_api_db_password(_: argparse.Namespace) -> int:
    """Turn on LOGIN for ooad_api with POSTGRES_API_PASSWORD."""
    settings = get_settings()
    return _enable_db_role(API_DB_ROLE, settings.postgres_api_password, "POSTGRES_API_PASSWORD")


def _set_readonly_db_password(_: argparse.Namespace) -> int:
    """Turn on LOGIN for ooad_readonly with POSTGRES_READONLY_PASSWORD."""
    settings = get_settings()
    return _enable_db_role(
        READONLY_DB_ROLE, settings.postgres_readonly_password, "POSTGRES_READONLY_PASSWORD"
    )


CHECK_TOOL = {
    "type": "function",
    "function": {
        "name": "get_fleet_size",
        "description": "Number of vessels in the simulated fleet.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
}


def _check_llm(_: argparse.Namespace) -> int:
    """Two small requests to the configured model: plain text, then a tool call. No database."""
    from app.integrations.llm import LlmError, llm_from_settings

    settings = get_settings()
    client = llm_from_settings(settings)
    if client is None:
        print("LLM_BASE_URL is empty in .env: the assistant is off.", file=sys.stderr)
        return 1
    print(f"Endpoint {client.base_url}, model {client.model}")
    try:
        text = client.chat([{"role": "user", "content": "Reply with one short sentence: hello."}])
        print(f"  text reply in {text.seconds} s: {text.content[:200]!r}")
        tool = client.chat(
            [{"role": "user", "content": "How many vessels are in the fleet? Use the tool."}],
            [CHECK_TOOL],
        )
    except LlmError as error:
        print(f"  failed: {error}", file=sys.stderr)
        return 1
    names = [call.name for call in tool.tool_calls]
    print(f"  tool request in {tool.seconds} s: tool calls {names or 'none'}")
    if "get_fleet_size" not in names:
        print("  the model answered without calling the tool; the assistant needs tool calls")
        return 1
    print("LLM check passed.")
    return 0


def _ask(args: argparse.Namespace) -> int:
    """One assistant question as a given user, printed with its citations (for checks)."""
    from app.integrations.llm import LlmError, llm_from_settings
    from app.modules.assistant import service as assistant

    with get_session_factory()() as session:
        user = repository.get_user_by_email(session, args.email)
        if user is None:
            print(f"No user with e-mail {args.email}", file=sys.stderr)
            return 1
        try:
            answer = assistant.ask(
                session, user, args.question, llm_from_settings(get_settings()), agent="cli"
            )
        except (assistant.AssistantOffError, LlmError) as error:
            print(f"Failed: {error}", file=sys.stderr)
            return 1
    label = "refused" if answer.refused else "template" if answer.fallback else "answered"
    print(f"[{label} in {answer.seconds} s, model {answer.model or 'not called'}]")
    print(answer.answer)
    for tool in answer.tools:
        state = "ok" if tool.ok else f"refused: {tool.refused}"
        print(f"  tool {tool.name} {tool.arguments} -> {state}")
    for citation in answer.citations:
        print(f"  source: {citation.model_dump(mode='json', exclude_none=True)}")
    if answer.unsupported_numbers:
        print(f"  numbers not found in the tools: {answer.unsupported_numbers}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="OOAD administration")
    commands = parser.add_subparsers(dest="command", required=True)
    user = commands.add_parser("create-user", help="create one user (asks for the password)")
    user.add_argument("--email", required=True)
    user.add_argument("--name", required=True)
    user.add_argument("--role", required=True, choices=ROLES)
    user.set_defaults(handler=_create_user)
    demo = commands.add_parser("create-demo-users", help="one demo account per role")
    demo.set_defaults(handler=_create_demo_users)
    api_db = commands.add_parser(
        "set-api-db-password", help="let the API's database role sign in (POSTGRES_API_PASSWORD)"
    )
    api_db.set_defaults(handler=_set_api_db_password)
    readonly_db = commands.add_parser(
        "set-readonly-db-password",
        help="let the read-only database role for Power BI sign in (POSTGRES_READONLY_PASSWORD)",
    )
    readonly_db.set_defaults(handler=_set_readonly_db_password)
    llm = commands.add_parser(
        "check-llm", help="send two small requests to the model in LLM_BASE_URL (no database)"
    )
    llm.set_defaults(handler=_check_llm)
    ask = commands.add_parser("ask", help="ask the assistant one question as a user")
    ask.add_argument("--email", required=True, help="e.g. demo.viewer@ooad.example")
    ask.add_argument("question")
    ask.set_defaults(handler=_ask)
    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())
