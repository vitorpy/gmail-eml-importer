# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "google-api-python-client>=2.193.0",
#     "google-auth-oauthlib>=1.3.0",
# ]
# ///

"""Import EML or mbox files into Gmail using the Gmail API.

An mbox file (multiple messages in one file, as exported by Tuta) is detected
automatically and each message is imported individually.

Setup:
  1. Go to https://console.cloud.google.com/
  2. Create a project, enable the Gmail API
  3. Create OAuth 2.0 credentials (Desktop app), download as credentials.json
  4. Place credentials.json next to this script

Usage:
  uv run import_eml.py message.eml
  uv run import_eml.py export.mbox --label INBOX --label UNREAD
  uv run import_eml.py *.eml --label MyCustomLabel
"""

import argparse
import base64
import mailbox
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = [
    "https://www.googleapis.com/auth/gmail.insert",
    "https://www.googleapis.com/auth/gmail.labels",
]
TOKEN_FILE = Path(__file__).parent / "token.json"
CREDENTIALS_FILE = Path(__file__).parent / "credentials.json"


def get_credentials() -> Credentials:
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CREDENTIALS_FILE.exists():
                print(
                    f"Error: {CREDENTIALS_FILE} not found.\n"
                    "Download OAuth 2.0 credentials from Google Cloud Console\n"
                    "and save as credentials.json next to this script.",
                    file=sys.stderr,
                )
                sys.exit(1)
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())

    return creds


def resolve_labels(service, label_names: list[str]) -> list[str]:
    """Return label IDs for the given names, creating any that don't exist."""
    if not label_names:
        return []

    # System labels (e.g. INBOX, UNREAD) are passed through as-is.
    system_labels = {
        "INBOX", "SENT", "DRAFTS", "SPAM", "TRASH", "UNREAD", "STARRED",
        "IMPORTANT", "CATEGORY_PERSONAL", "CATEGORY_SOCIAL", "CATEGORY_PROMOTIONS",
        "CATEGORY_UPDATES", "CATEGORY_FORUMS",
    }

    existing = service.users().labels().list(userId="me").execute().get("labels", [])
    name_to_id = {lbl["name"]: lbl["id"] for lbl in existing}

    ids = []
    for name in label_names:
        if name in system_labels:
            ids.append(name)
            continue
        if name in name_to_id:
            ids.append(name_to_id[name])
        else:
            created = service.users().labels().create(
                userId="me", body={"name": name}
            ).execute()
            print(f"Created label '{name}' (id={created['id']})")
            ids.append(created["id"])

    return ids


def is_mbox(path: Path) -> bool:
    """Return True if the file looks like an mbox (starts with 'From ')."""
    with path.open("rb") as f:
        return f.read(5) == b"From "


def import_raw(service, raw_bytes: bytes, label_ids: list[str]) -> str:
    body: dict = {"raw": base64.urlsafe_b64encode(raw_bytes).decode()}
    if label_ids:
        body["labelIds"] = label_ids
    message = service.users().messages().import_(
        userId="me",
        body=body,
        neverMarkSpam=True,
        processForCalendar=False,
    ).execute()
    return message["id"]


def import_file(service, path: Path, label_ids: list[str]) -> int:
    """Import a single EML or mbox file. Returns count of messages imported."""
    if is_mbox(path):
        mbox = mailbox.mbox(path)
        count = len(mbox)
        print(f"{path.name}: detected mbox with {count} message(s)")
        imported = 0
        for i, msg in enumerate(mbox, 1):
            raw = msg.as_bytes()
            msg_id = import_raw(service, raw, label_ids)
            print(f"  [{i}/{count}] id={msg_id}")
            imported += 1
        return imported
    else:
        msg_id = import_raw(service, path.read_bytes(), label_ids)
        print(f"Imported {path.name} → id={msg_id}")
        return 1


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import EML or mbox files into Gmail."
    )
    parser.add_argument("eml", type=Path, nargs="+", help="One or more .eml/.mbox files")
    parser.add_argument(
        "--label",
        dest="labels",
        action="append",
        default=[],
        metavar="LABEL",
        help=(
            "Label name or system ID to apply (e.g. INBOX, UNREAD, MyLabel). "
            "User labels are created if they don't exist. Repeatable."
        ),
    )
    args = parser.parse_args()

    missing = [p for p in args.eml if not p.exists()]
    if missing:
        for p in missing:
            print(f"Error: file not found: {p}", file=sys.stderr)
        sys.exit(1)

    creds = get_credentials()
    service = build("gmail", "v1", credentials=creds)
    label_ids = resolve_labels(service, args.labels)

    total, errors = 0, 0
    for path in args.eml:
        try:
            total += import_file(service, path, label_ids)
        except HttpError as e:
            print(f"Error importing {path.name}: {e}", file=sys.stderr)
            errors += 1

    print(f"\nDone: {total} message(s) imported, {errors} error(s).")
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
