# Lost & Found Desk — Smart Community Recovery Portal

A Flask web application for reporting, matching, and recovering lost and found items with **image upload & live camera capture**, **keyword-based private matching**, **real-time match notifications**, **post-match chat**, **user profiles**, and an **Admin Desk** for user & dispute management.

## Key Features

- **Photo Upload & Live Camera Capture:** Attach item photos via drag-and-drop upload or take a real-time snapshot using the browser camera (`getUserMedia`), complete with click-to-zoom lightbox previews.
- **Keyword-Only Private Matching:** Found items remain private and are only visible to lost-ticket holders when both **category** and **keywords** match (scored further by location overlap and date proximity).
- **Direct Description Detail Tags:** One-click helper tags (`Colour`, `Brand/Model`, `Contents`, `Material`, `Condition`, `Marks/Stickers`) to improve keyword match accuracy.
- **Live Match Notifications:** Header notification bell and toast alerts notify users when matching found items appear or when a match is confirmed.
- **Post-Match Live Chat:** Built-in one-to-one messaging between the owner and finder activates strictly after a match is confirmed.
- **User Profile Management:** Users can view personal recovery stats and update their contact details or password at `/profile`.
- **Admin Desk:** Administrators can create, edit, suspend/activate, or delete users, resolve complaints/inquiries, and verify item handovers.
- **MySQL + Automatic SQLite Fallback:** Connects to MySQL when configured via `.env`, or automatically runs on a local SQLite database (`lost_found_portal.db`) out of the box.

## Tech Stack

- **Backend:** Python 3, Flask, Werkzeug
- **Database:** MySQL (`PyMySQL`) with automatic local `sqlite3` fallback
- **Frontend:** Jinja2 templates, custom responsive CSS, Vanilla JS (`getUserMedia`, polling for live feed, notifications, and chat)

## Project Structure

```text
lost_found_portal/
├── app.py                  # Flask application, routes, image upload & matching endpoints
├── db.py                   # MySQL connection helper with automatic SQLite fallback
├── config.py               # Environment configuration loader
├── matching.py             # Category + keyword matching & match explanation logic
├── seed.py                 # Admin initializer (ensures default admin account)
├── schema.sql              # MySQL database schema
├── requirements.txt
├── .env.example
├── .gitignore
├── static/
│   ├── css/style.css       # Responsive UI styles (warm parchment & terracotta theme)
│   ├── images/             # Logo and editorial showcase visuals
│   ├── js/
│   │   ├── app.js          # Live camera, photo studio, notifications, filters, lightbox
│   │   └── chat.js         # Live post-match chat polling & quick replies
│   └── uploads/items/      # Runtime directory for user-uploaded / captured item photos
└── templates/
    ├── base.html           # Sticky navbar, notification bell, footer, contact admin modal
    ├── login.html
    ├── register.html
    ├── dashboard.html      # Hero banner, stats, live community feed, category spotlight
    ├── report_form.html    # Lost/Found form with category grid, photo studio & detail tags
    ├── my_items.html       # Filterable ticket list & post-match actions
    ├── matches.html        # Keyword-matched candidates & match reason badges
    ├── chat.html           # Post-match messaging interface
    ├── profile.html        # User profile & settings
    ├── complaint.html
    ├── review.html
    ├── admin.html          # User management, complaints, handover verification
    └── partials/item_card.html
```

## Quick Start

### 1. Clone & install dependencies
```bash
git clone <your-repo-url>
cd lost_found_portal
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
```

### 2. Database setup (choose either option)

- **Option A — Zero-config SQLite (fastest):** No setup required; `db.py` creates `lost_found_portal.db` automatically on first run.
- **Option B — MySQL:**
  ```bash
  mysql -u root -p < schema.sql
  cp .env.example .env
  # Edit .env with your MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DB, and SECRET_KEY
  ```

### 3. Create an Admin account
```bash
python seed.py
```
Or create one interactively via CLI:
```bash
set FLASK_APP=app.py        # macOS/Linux: export FLASK_APP=app.py
flask create-admin
```

### 4. Run the application
```bash
python app.py
```
Open `http://127.0.0.1:5000` in your browser.

## Security Notes for Production

Before deploying publicly, add CSRF protection (e.g., `Flask-WTF`), set a strong `SECRET_KEY` in `.env`, enforce rate limiting on `/login`, serve over HTTPS (required for `getUserMedia` live camera on non-localhost origins), and run behind a production WSGI server such as `gunicorn` or `waitress`.
