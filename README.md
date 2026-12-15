# SOJIB BOT HOSTING

Compact folder layout: only **two folders** are needed in GitHub: `app` and `assets`.

## Project structure

```text
SOJIB_BOT_HOSTING/
├── main.py
├── requirements.txt
├── render.yaml
├── .env.example
├── .gitignore
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── security.py
│   └── bot_runner.py
└── assets/
    ├── login.html
    ├── dashboard.html
    ├── style.css
    ├── main.js
    ├── sojib.png
    └── 158_music.mp3
```

## How files are connected

- Root `main.py` imports `app.main:app`.
- `app/main.py` imports database, security, bot runner and central paths from the other Python files in `app/`.
- `app/config.py` points both the HTML templates and static website files to the single `assets/` folder.
- `assets/login.html` and `assets/dashboard.html` are rendered by the FastAPI app.
- Both pages load `/static/style.css`, `/static/main.js`, `/static/sojib.png` and `/static/158_music.mp3`.
- The actual image and music filenames must remain exactly `sojib.png` and `158_music.mp3`.
- `sojib.db` and `uploads_pending/` are created automatically when the app runs. You do not need to create these folders manually.

## Login and accounts

There is no public registration. Set `ADMIN_USERNAME` and `ADMIN_PASSWORD` privately in Render. The admin creates user accounts from the dashboard; users can manage only their own bots.

## Render environment variables

Set these in Render → Environment:

- `ADMIN_USERNAME`: `sojib`
- `ADMIN_PASSWORD`: choose a strong private password; do not commit it to GitHub.
- `SECRET_KEY`: long random secret.
- `TOKEN_ENCRYPTION_KEY`: Fernet key generated with:
  ```bash
  python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
  ```
- `DATABASE_PATH`: `/var/data/sojib.db` (already configured in `render.yaml`).

The Render disk is mounted at `/var/data` so the database persists between deploys.

## Deploy

1. Extract this ZIP.
2. Upload the **contents** of `SOJIB_BOT_HOSTING` to a GitHub repository (do not upload the ZIP as a ZIP).
3. Connect the repository to Render.
4. Add the environment variables above.
5. Deploy.

## Features and safety

- Dark theme, admin and user login, admin-created accounts.
- Admin can enable/disable users and review uploaded `.py`/`.zip` files.
- Telegram tokens are encrypted at rest.
- Built-in Echo/Auto Reply and Group Welcome bot templates.
- Users can start, stop and delete their own bots.
- Music does not autoplay; visitors press Play because browsers commonly block autoplay.
- Uploaded custom Python code is stored for review only and is **not executed**. Running arbitrary uploads safely requires a separate isolated worker/container system.

## Local run

```bash
pip install -r requirements.txt
export ADMIN_USERNAME=sojib
export ADMIN_PASSWORD='YOUR_PRIVATE_PASSWORD'
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export TOKEN_ENCRYPTION_KEY="$(python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')"
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
