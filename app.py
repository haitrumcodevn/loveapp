"""Chuyện của chúng mình - ứng dụng web cho cặp đôi.

Chức năng:
  * Đếm ngày yêu (kèm số năm/tháng/ngày, cột mốc, kỷ niệm sắp tới)
  * Tải ảnh lên album chung
  * Lên lịch hẹn hò: ngày, giờ, địa điểm, địa chỉ, ghi chú, liên kết bản đồ

Chạy:  python app.py   rồi mở http://127.0.0.1:5000
"""

import os
import secrets
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote_plus

from flask import (Flask, abort, flash, g, redirect, render_template,
                   request, send_from_directory, url_for, session)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", str(BASE_DIR / "data"))).expanduser()
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "love.db"
KEY_PATH = DATA_DIR / "secret.key"

ALLOWED_EXT = {"jpg", "jpeg", "png", "gif", "webp"}
VN_TZ = timezone(timedelta(hours=7))  # giờ Việt Nam
WEEKDAYS = ["Thứ hai", "Thứ ba", "Thứ tư", "Thứ năm", "Thứ sáu", "Thứ bảy", "Chủ nhật"]
MILESTONES = [100, 200, 300, 365, 500, 700, 1000, 1500, 2000, 3000, 3650]

DATA_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024  # tối đa 60MB mỗi lần gửi


def _load_secret() -> str:
    if KEY_PATH.exists():
        return KEY_PATH.read_text().strip()
    key = secrets.token_hex(32)
    KEY_PATH.write_text(key)
    return key


app.secret_key = os.environ.get("SECRET_KEY") or _load_secret()
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
                  PERMANENT_SESSION_LIFETIME=timedelta(days=14))

# Mật khẩu truy cập riêng tư. Khi chạy local, mã được tạo một lần và lưu trong data/access_code.txt.
ACCESS_CODE_FILE = DATA_DIR / "access_code.txt"
def get_access_code() -> str:
    configured = os.environ.get("LOVE_PASSWORD", "").strip()
    if configured:
        return configured
    if ACCESS_CODE_FILE.exists():
        return ACCESS_CODE_FILE.read_text(encoding="utf-8").strip()
    code = secrets.token_urlsafe(9)
    ACCESS_CODE_FILE.write_text(code, encoding="utf-8")
    return code

ACCESS_CODE = get_access_code()


# ---------------------------------------------------------------- cơ sở dữ liệu
def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    db = sqlite3.connect(DB_PATH)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            caption TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS dates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            day TEXT NOT NULL,
            time TEXT NOT NULL DEFAULT '',
            place TEXT NOT NULL,
            address TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            done INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS love_notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS wishes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            detail TEXT NOT NULL DEFAULT '',
            done INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS moods (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            person TEXT NOT NULL,
            mood TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        """
    )
    db.commit()
    db.close()


def get_setting(key: str, default: str = "") -> str:
    row = get_db().execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    db = get_db()
    db.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    db.commit()


# ------------------------------------------------------------------ tiện ích
def today_vn() -> date:
    return datetime.now(VN_TZ).date()


def parse_day(text: str):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def parse_time(text: str):
    if not text:
        return ""
    try:
        return datetime.strptime(text, "%H:%M").strftime("%H:%M")
    except ValueError:
        return None


def add_months(d: date, months: int) -> date:
    """Cộng tháng, nếu ngày không tồn tại (31/2) thì lùi về cuối tháng."""
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(year, month, day)
        except ValueError:
            continue
    raise ValueError("ngày không hợp lệ")


def ymd_between(start: date, end: date):
    """Số năm, tháng, ngày đầy đủ giữa hai mốc."""
    months = (end.year - start.year) * 12 + end.month - start.month
    if add_months(start, months) > end:
        months -= 1
    anchor = add_months(start, months)
    return months // 12, months % 12, (end - anchor).days


def love_stats(start: date, today: date) -> dict:
    # Ngày bắt đầu yêu được tính là ngày thứ 1.
    total = (today - start).days + 1
    years, months, days = ymd_between(start, today)
    # Kỷ niệm tròn năm kế tiếp (hôm nay trùng ngày kỷ niệm thì vẫn tính là hôm nay)
    n = 1
    while True:
        try:
            nxt = start.replace(year=start.year + n)
        except ValueError:  # ngày 29/2 ở năm không nhuận
            nxt = date(start.year + n, 2, 28)
        if nxt >= today:
            break
        n += 1
    milestones = []
    for m in MILESTONES:
        when = start + timedelta(days=m - 1)
        milestones.append({
            "n": m,
            "when": when,
            "reached": when <= today,
            "left": (when - today).days,
        })
    upcoming = next((m for m in milestones if not m["reached"]), None)
    return {
        "total": total,
        "years": years,
        "months": months,
        "days": days,
        "next_anniversary": nxt,
        "next_anniversary_years": nxt.year - start.year,
        "next_anniversary_left": (nxt - today).days,
        "milestones": milestones,
        "upcoming_milestone": upcoming,
    }


def map_link(place: str, address: str) -> str:
    query = f"{place} {address}".strip()
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(query)


@app.template_filter("vn_date")
def vn_date(d: date) -> str:
    return d.strftime("%d/%m/%Y")


@app.template_filter("weekday")
def weekday_name(d: date) -> str:
    return WEEKDAYS[d.weekday()]


def looks_like_image(head: bytes, ext: str) -> bool:
    if ext in {"jpg", "jpeg"}:
        return head.startswith(b"\xff\xd8\xff")
    if ext == "png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if ext == "gif":
        return head[:6] in (b"GIF87a", b"GIF89a")
    if ext == "webp":
        return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    return False


# ------------------------------------------------------------------- trang chủ
@app.before_request
def require_private_access():
    allowed = {"login", "static"}
    if request.endpoint not in allowed and not session.get("lover_unlocked"):
        return redirect(url_for("login", next=request.path))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        code = request.form.get("access_code", "")
        attempts = int(session.get("login_attempts", 0))
        if attempts >= 8:
            flash("Bạn đã thử quá nhiều lần. Hãy tải lại phiên sau ít phút.", "error")
        elif secrets.compare_digest(code, ACCESS_CODE):
            session.clear()
            session["lover_unlocked"] = True
            session.permanent = True
            return redirect(url_for("index"))
        else:
            session["login_attempts"] = attempts + 1
            flash("Mật mã chưa đúng. Thử lại nhé, người thương 💗", "error")
    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def index():
    today = today_vn()
    start = parse_day(get_setting("start_date"))
    stats = love_stats(start, today) if start and start <= today else None

    db = get_db()
    photos = db.execute("SELECT * FROM photos ORDER BY id DESC").fetchall()

    plans = []
    for row in db.execute("SELECT * FROM dates ORDER BY day, time"):
        d = parse_day(row["day"])
        if d is None:
            continue
        left = (d - today).days
        plans.append({
            "id": row["id"], "title": row["title"], "day": d, "time": row["time"],
            "place": row["place"], "address": row["address"], "note": row["note"],
            "done": bool(row["done"]), "left": left,
            "map": map_link(row["place"], row["address"]),
        })
    love_notes = db.execute("SELECT * FROM love_notes ORDER BY id DESC").fetchall()
    wishes = db.execute("SELECT * FROM wishes ORDER BY done ASC, id DESC").fetchall()
    moods = db.execute("SELECT * FROM moods ORDER BY id DESC LIMIT 12").fetchall()
    upcoming = [p for p in plans if not p["done"] and p["left"] >= 0]
    past = [p for p in plans if p["done"] or p["left"] < 0]
    past.sort(key=lambda p: p["day"], reverse=True)

    return render_template(
        "index.html",
        name1=get_setting("name1"), name2=get_setting("name2"),
        start=start, start_future=bool(start and start > today),
        stats=stats, today=today,
        photos=photos, upcoming=upcoming, past=past,
        love_notes=love_notes, wishes=wishes, moods=moods,
        gift_message=os.environ.get("GIFT_MESSAGE") or get_setting("gift_message", "Một cái ôm thật lâu và một buổi hẹn chỉ có hai chúng mình!"),
    )


@app.post("/setup")
def setup():
    name1 = request.form.get("name1", "").strip()[:40]
    name2 = request.form.get("name2", "").strip()[:40]
    start = parse_day(request.form.get("start_date", ""))
    if not name1 or not name2:
        flash("Hãy nhập tên của cả hai người.", "error")
    elif start is None:
        flash("Ngày bắt đầu yêu chưa hợp lệ.", "error")
    elif start > today_vn():
        flash("Ngày bắt đầu yêu không thể ở tương lai.", "error")
    else:
        set_setting("name1", name1)
        set_setting("name2", name2)
        set_setting("start_date", start.isoformat())
        flash("Đã lưu thông tin của hai bạn.", "ok")
    return redirect(url_for("index"))


# -------------------------------------------------------------------- ảnh
@app.post("/photos")
def upload_photos():
    files = [f for f in request.files.getlist("photos") if f and f.filename]
    caption = request.form.get("caption", "").strip()[:140]
    if not files:
        flash("Bạn chưa chọn ảnh nào.", "error")
        return redirect(url_for("index") + "#album")

    saved, skipped = 0, 0
    db = get_db()
    for f in files:
        ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
        head = f.stream.read(16)
        f.stream.seek(0)
        if ext not in ALLOWED_EXT or not looks_like_image(head, ext):
            skipped += 1
            continue
        name = f"{secrets.token_hex(8)}.{ext}"
        f.save(UPLOAD_DIR / name)
        db.execute(
            "INSERT INTO photos (filename, caption, created_at) VALUES (?, ?, ?)",
            (name, caption, datetime.now(VN_TZ).isoformat(timespec="seconds")),
        )
        saved += 1
    db.commit()

    if saved:
        flash(f"Đã thêm {saved} ảnh vào album.", "ok")
    if skipped:
        flash(f"Bỏ qua {skipped} tệp không phải ảnh JPG, PNG, GIF hoặc WebP.", "error")
    return redirect(url_for("index") + "#album")


@app.post("/photos/<int:photo_id>/delete")
def delete_photo(photo_id: int):
    db = get_db()
    row = db.execute("SELECT filename FROM photos WHERE id = ?", (photo_id,)).fetchone()
    if row:
        (UPLOAD_DIR / row["filename"]).unlink(missing_ok=True)
        db.execute("DELETE FROM photos WHERE id = ?", (photo_id,))
        db.commit()
        flash("Đã xoá ảnh.", "ok")
    return redirect(url_for("index") + "#album")


@app.route("/uploads/<path:filename>")
def uploads(filename: str):
    return send_from_directory(UPLOAD_DIR, filename)


@app.errorhandler(413)
def too_large(_e):
    flash("Tệp quá lớn, mỗi lần tải lên tối đa 60MB.", "error")
    return redirect(url_for("index") + "#album")


# --------------------------------------------------------------- lịch hẹn
@app.post("/dates")
def add_date():
    title = request.form.get("title", "").strip()[:80]
    day = parse_day(request.form.get("day", ""))
    time_ = parse_time(request.form.get("time", ""))
    place = request.form.get("place", "").strip()[:120]
    address = request.form.get("address", "").strip()[:200]
    note = request.form.get("note", "").strip()[:300]

    if not title or not place:
        flash("Hãy nhập tên buổi hẹn và địa điểm.", "error")
    elif day is None:
        flash("Hãy chọn ngày hẹn.", "error")
    elif time_ is None:
        flash("Giờ hẹn chưa hợp lệ.", "error")
    else:
        db = get_db()
        db.execute(
            "INSERT INTO dates (title, day, time, place, address, note) VALUES (?,?,?,?,?,?)",
            (title, day.isoformat(), time_, place, address, note),
        )
        db.commit()
        flash("Đã thêm buổi hẹn mới.", "ok")
    return redirect(url_for("index") + "#hen-ho")


@app.post("/dates/<int:date_id>/toggle")
def toggle_date(date_id: int):
    db = get_db()
    db.execute("UPDATE dates SET done = 1 - done WHERE id = ?", (date_id,))
    db.commit()
    return redirect(url_for("index") + "#hen-ho")


@app.post("/dates/<int:date_id>/delete")
def delete_date(date_id: int):
    db = get_db()
    db.execute("DELETE FROM dates WHERE id = ?", (date_id,))
    db.commit()
    flash("Đã xoá buổi hẹn.", "ok")
    return redirect(url_for("index") + "#hen-ho")


# ---------------------------------------------------------- trò chơi & cảm xúc
@app.post("/love-notes")
def add_love_note():
    title = request.form.get("title", "").strip()[:100]
    body = request.form.get("body", "").strip()[:2000]
    if not title or not body:
        flash("Hãy nhập tiêu đề và nội dung lá thư nhé.", "error")
    else:
        get_db().execute(
            "INSERT INTO love_notes (title, body, created_at) VALUES (?, ?, ?)",
            (title, body, datetime.now(VN_TZ).isoformat(timespec="seconds")),
        )
        get_db().commit()
        flash("Đã cất lá thư vào hộp thư yêu thương 💌", "ok")
    return redirect(url_for("index") + "#thu-yeu-thuong")


@app.post("/love-notes/<int:note_id>/delete")
def delete_love_note(note_id: int):
    db = get_db()
    db.execute("DELETE FROM love_notes WHERE id = ?", (note_id,))
    db.commit()
    flash("Đã xoá lá thư.", "ok")
    return redirect(url_for("index") + "#thu-yeu-thuong")


@app.post("/wishes")
def add_wish():
    title = request.form.get("title", "").strip()[:120]
    detail = request.form.get("detail", "").strip()[:500]
    if not title:
        flash("Hãy nhập điều hai bạn muốn cùng thực hiện.", "error")
    else:
        db = get_db()
        db.execute("INSERT INTO wishes (title, detail, created_at) VALUES (?, ?, ?)",
                   (title, detail, datetime.now(VN_TZ).isoformat(timespec="seconds")))
        db.commit()
        flash("Đã thêm vào danh sách ước mơ ✨", "ok")
    return redirect(url_for("index") + "#uoc-mo")


@app.post("/wishes/<int:wish_id>/toggle")
def toggle_wish(wish_id: int):
    db = get_db()
    db.execute("UPDATE wishes SET done = 1 - done WHERE id = ?", (wish_id,))
    db.commit()
    return redirect(url_for("index") + "#uoc-mo")


@app.post("/wishes/<int:wish_id>/delete")
def delete_wish(wish_id: int):
    db = get_db()
    db.execute("DELETE FROM wishes WHERE id = ?", (wish_id,))
    db.commit()
    return redirect(url_for("index") + "#uoc-mo")


@app.post("/moods")
def add_mood():
    person = request.form.get("person", "").strip()[:40]
    mood = request.form.get("mood", "").strip()[:30]
    note = request.form.get("note", "").strip()[:300]
    if not person or mood not in {"🥰 Hạnh phúc", "😊 Bình yên", "😴 Hơi mệt", "🥺 Cần được ôm", "😢 Không vui"}:
        flash("Hãy chọn tên và một tâm trạng hợp lệ.", "error")
    else:
        db = get_db()
        db.execute("INSERT INTO moods (person, mood, note, created_at) VALUES (?, ?, ?, ?)",
                   (person, mood, note, datetime.now(VN_TZ).isoformat(timespec="minutes")))
        db.commit()
        flash("Đã gửi tín hiệu cảm xúc cho người thương 💗", "ok")
    return redirect(url_for("index") + "#cam-xuc")


init_db()

if __name__ == "__main__":
    # Chỉ mở trên máy của bạn. Đặt HOST=0.0.0.0 nếu muốn dùng trong mạng nhà.
    app.run(host=os.environ.get("HOST", "127.0.0.1"),
            port=int(os.environ.get("PORT", "5000")), debug=False)
