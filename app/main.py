import os, secrets, zipfile, hmac
from pathlib import Path
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Form, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from .database import init_db, connect
from .config import PROJECT_ROOT, STATIC_DIR, TEMPLATES_DIR, UPLOAD_DIR, MAX_UPLOAD_BYTES, LOGO_URL, MUSIC_URL
from .security import encrypt_token, decrypt_token, hash_password, verify_password
from .bot_runner import BotRunner

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
SECRET_KEY = os.getenv("SECRET_KEY", "")
MAX_UPLOAD = MAX_UPLOAD_BYTES
runner = BotRunner()

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with connect() as db:
        rows = db.execute("SELECT id, token_enc, template FROM bots WHERE status='running'").fetchall()
    for row in rows:
        try:
            await runner.start_bot(row["id"], decrypt_token(row["token_enc"]), row["template"])
        except Exception:
            with connect() as db:
                db.execute("UPDATE bots SET status='error' WHERE id=?", (row["id"],))
    yield
    await runner.stop_all()

app = FastAPI(title="SOJIB BOT HOSTING", lifespan=lifespan)
if not SECRET_KEY:
    SECRET_KEY = secrets.token_urlsafe(48)
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY, https_only=os.getenv("RENDER", "") == "true", same_site="lax")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

def current_role(request: Request):
    return request.session.get("role")
def require_login(request: Request):
    role = current_role(request)
    if role not in {"admin", "user"}:
        raise HTTPException(status_code=401, detail="Login required")
    if role == "user":
        with connect() as db:
            active = db.execute("SELECT active FROM users WHERE id=?", (request.session.get("user_id"),)).fetchone()
        if not active or not active["active"]:
            request.session.clear()
            raise HTTPException(status_code=401, detail="Account disabled. Contact the administrator.")
def require_admin(request: Request):
    if current_role(request) != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
def login_page(request, error="", status_code=200):
    return templates.TemplateResponse("login.html", {"request": request, "error": error, "logo_url": LOGO_URL, "music_url": MUSIC_URL}, status_code=status_code)

@app.get("/health")
async def health():
    return {"status": "ok", "service": "SOJIB BOT HOSTING"}

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    if current_role(request):
        return RedirectResponse("/dashboard", status_code=303)
    return login_page(request)

@app.post("/login")
async def login(request: Request, username: str = Form(...), password: str = Form(...)):
    if ADMIN_USERNAME and ADMIN_PASSWORD and hmac.compare_digest(username, ADMIN_USERNAME) and hmac.compare_digest(password, ADMIN_PASSWORD):
        request.session.clear(); request.session.update({"role": "admin", "username": ADMIN_USERNAME})
        return RedirectResponse("/dashboard", status_code=303)
    with connect() as db:
        user = db.execute("SELECT id,username,password_hash,active FROM users WHERE username=? COLLATE NOCASE", (username.strip(),)).fetchone()
    if user and user["active"] and verify_password(password, user["password_hash"]):
        request.session.clear(); request.session.update({"role": "user", "user_id": user["id"], "username": user["username"]})
        return RedirectResponse("/dashboard", status_code=303)
    return login_page(request, "Invalid username or password, or account disabled.", 401)

@app.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/", status_code=303)

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    require_login(request)
    role = current_role(request)
    with connect() as db:
        if role == "admin":
            bots = db.execute("SELECT b.id,b.name,b.username,b.template,b.status,b.created_at,u.username AS owner FROM bots b LEFT JOIN users u ON u.id=b.owner_user_id ORDER BY b.id DESC").fetchall()
            uploads = db.execute("SELECT id,filename,status,created_at FROM uploads ORDER BY id DESC").fetchall()
            users = db.execute("SELECT id,username,active,created_at FROM users ORDER BY id DESC").fetchall()
        else:
            bots = db.execute("SELECT id,name,username,template,status,created_at,NULL AS owner FROM bots WHERE owner_user_id=? ORDER BY id DESC", (request.session["user_id"],)).fetchall()
            uploads, users = [], []
    return templates.TemplateResponse("dashboard.html", {"request": request, "bots": bots, "uploads": uploads, "users": users, "running": len(runner.apps), "role": role, "username": request.session.get("username", ""), "logo_url": LOGO_URL, "music_url": MUSIC_URL})

@app.post("/admin/users/create")
async def create_user(request: Request, username: str = Form(...), password: str = Form(...)):
    require_admin(request)
    username = username.strip()
    if len(username) < 3 or len(username) > 32 or not username.replace("_", "").replace("-", "").isalnum():
        return RedirectResponse("/dashboard?notice=invalid_user", status_code=303)
    if len(password) < 8 or len(password) > 128:
        return RedirectResponse("/dashboard?notice=weak_password", status_code=303)
    try:
        with connect() as db:
            db.execute("INSERT INTO users(username,password_hash) VALUES(?,?)", (username, hash_password(password)))
    except Exception:
        return RedirectResponse("/dashboard?notice=user_exists", status_code=303)
    return RedirectResponse("/dashboard?notice=user_created", status_code=303)

@app.post("/admin/users/{user_id}/toggle")
async def toggle_user(request: Request, user_id: int):
    require_admin(request)
    with connect() as db:
        row = db.execute("SELECT active FROM users WHERE id=?", (user_id,)).fetchone()
        if not row: raise HTTPException(404, "User not found")
        db.execute("UPDATE users SET active=? WHERE id=?", (0 if row["active"] else 1, user_id))
    return RedirectResponse("/dashboard", status_code=303)

async def telegram_get_me(token: str):
    async with httpx.AsyncClient(timeout=12) as client:
        response = await client.get(f"https://api.telegram.org/bot{token}/getMe")
        data = response.json()
    if response.status_code != 200 or not data.get("ok"):
        raise ValueError("Telegram rejected this token.")
    return data["result"]

@app.post("/bots/add")
async def add_bot(request: Request, token: str = Form(...), template: str = Form(...)):
    require_login(request)
    token = token.strip()
    if template not in {"echo", "welcome"}: raise HTTPException(400, "Unknown template")
    try: info = await telegram_get_me(token)
    except Exception: return RedirectResponse("/dashboard?notice=invalid_token", status_code=303)
    owner_id = request.session.get("user_id") if current_role(request) == "user" else None
    with connect() as db:
        cur = db.execute("INSERT INTO bots(name,username,token_enc,template,status,owner_user_id) VALUES(?,?,?,?,?,?)", (info.get("first_name", "Telegram Bot"), info.get("username", "unknown"), encrypt_token(token), template, "starting", owner_id))
        bot_id = cur.lastrowid
    try:
        await runner.start_bot(bot_id, token, template)
        with connect() as db: db.execute("UPDATE bots SET status='running' WHERE id=?", (bot_id,))
    except Exception:
        with connect() as db: db.execute("UPDATE bots SET status='error' WHERE id=?", (bot_id,))
    return RedirectResponse("/dashboard", status_code=303)

def get_bot_for_request(request, bot_id):
    require_login(request)
    with connect() as db:
        row = db.execute("SELECT * FROM bots WHERE id=?", (bot_id,)).fetchone()
    if not row: raise HTTPException(404, "Bot not found")
    if current_role(request) == "user" and row["owner_user_id"] != request.session.get("user_id"):
        raise HTTPException(403, "This bot belongs to another account")
    return row

@app.post("/bots/{bot_id}/stop")
async def stop_bot(request: Request, bot_id: int):
    get_bot_for_request(request, bot_id)
    await runner.stop_bot(bot_id)
    with connect() as db: db.execute("UPDATE bots SET status='stopped' WHERE id=?", (bot_id,))
    return RedirectResponse("/dashboard", status_code=303)

@app.post("/bots/{bot_id}/start")
async def start_bot(request: Request, bot_id: int):
    row = get_bot_for_request(request, bot_id)
    try:
        await runner.start_bot(bot_id, decrypt_token(row["token_enc"]), row["template"])
        with connect() as db: db.execute("UPDATE bots SET status='running' WHERE id=?", (bot_id,))
    except Exception:
        with connect() as db: db.execute("UPDATE bots SET status='error' WHERE id=?", (bot_id,))
    return RedirectResponse("/dashboard", status_code=303)

@app.post("/bots/{bot_id}/delete")
async def delete_bot(request: Request, bot_id: int):
    get_bot_for_request(request, bot_id)
    await runner.stop_bot(bot_id)
    with connect() as db: db.execute("DELETE FROM bots WHERE id=?", (bot_id,))
    return RedirectResponse("/dashboard", status_code=303)

@app.post("/uploads")
async def upload_code(request: Request, file: UploadFile = File(...)):
    require_admin(request)
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".py", ".zip"}: raise HTTPException(400, "Only .py and .zip files are accepted")
    content = await file.read(MAX_UPLOAD + 1)
    if len(content) > MAX_UPLOAD: raise HTTPException(413, "Maximum upload size is 5 MB")
    if suffix == ".zip":
        import io
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                for info in zf.infolist():
                    p = Path(info.filename)
                    if p.is_absolute() or ".." in p.parts: raise HTTPException(400, "Unsafe ZIP path")
                    if info.file_size > MAX_UPLOAD: raise HTTPException(413, "ZIP contains an oversized file")
        except zipfile.BadZipFile: raise HTTPException(400, "Invalid ZIP file")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = f"{secrets.token_hex(8)}_{Path(file.filename).name}"
    dest = UPLOAD_DIR / safe_name; dest.write_bytes(content)
    with connect() as db: db.execute("INSERT INTO uploads(filename,stored_path,status) VALUES(?,?,?)", (Path(file.filename).name, str(dest), "pending_review"))
    return RedirectResponse("/dashboard", status_code=303)

@app.post("/uploads/{upload_id}/review")
async def review_upload(request: Request, upload_id: int, decision: str = Form(...)):
    require_admin(request)
    if decision not in {"approve", "reject"}: raise HTTPException(400, "Invalid decision")
    with connect() as db:
        row = db.execute("SELECT stored_path FROM uploads WHERE id=?", (upload_id,)).fetchone()
        if not row: raise HTTPException(404, "Upload not found")
        db.execute("UPDATE uploads SET status=? WHERE id=?", ("approved_for_sandbox" if decision == "approve" else "rejected", upload_id))
    return RedirectResponse("/dashboard", status_code=303)
