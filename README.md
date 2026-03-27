# gmail-eml-importer

A [uv single-file script](https://docs.astral.sh/uv/guides/scripts/) to import EML files (or mbox archives) into Gmail via the Gmail API.

Handles Tuta and other email client exports — individual `.eml` files or a single mbox file containing multiple messages.

## Setup

### 1. Google Cloud credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com/) and create a project
2. Enable the **Gmail API**
3. Create **OAuth 2.0 credentials** → Desktop app → download JSON
4. Save the downloaded file as `credentials.json` next to `import_eml.py`

> **Advanced Protection users:** temporarily disable Advanced Protection while running the import, then re-enroll.

### 2. Install uv

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

No other installation needed — `uv run` handles dependencies automatically.

## Usage

```bash
# Single EML file
uv run import_eml.py message.eml

# Multiple files with labels
uv run import_eml.py *.eml --label INBOX --label UNREAD

# mbox file (e.g. Tuta export)
uv run import_eml.py export.mbox --label tuta --label INBOX

# Custom label (created automatically if it doesn't exist)
uv run import_eml.py *.eml --label MyArchive
```

On first run a browser window opens for OAuth consent. The token is cached in `token.json` for subsequent runs.

### Labels

`--label` accepts both system label IDs and user label names:

| Value | Meaning |
|---|---|
| `INBOX` | Deliver to inbox |
| `UNREAD` | Mark as unread |
| `STARRED` | Star the message |
| `tuta` | Custom label (created if missing) |

Labels can be combined and repeated.

## Files

| File | Purpose |
|---|---|
| `import_eml.py` | The script |
| `credentials.json` | OAuth client secret — **do not commit** |
| `token.json` | Cached OAuth token — **do not commit** |
