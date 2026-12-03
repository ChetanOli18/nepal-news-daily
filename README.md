# Nepal News Daily - Dynamic News Portal & Custom CMS Website

A complete, modern, production-ready **Dynamic News Portal & Custom CMS Website** built with Python, Django, Tailwind CSS, and Vanilla JavaScript.

Features a full public news web application alongside a **Custom Admin Dashboard CMS** (`/dashboard/`) designed for non-technical site administrators.

---

## 🌟 Key Features

### 📰 Public Website
* **Modern Header & Live Navigation:** Displays live date, weather location, social media icons, breaking news badge, search bar, and dynamic category navigation menu.
* **Nepali Date Converter:** Convert dates between Bikram Sambat (BS) and Gregorian (AD) calendars at `/date-converter/` (supported BS years: 1975–2100).
* **Breaking News Ticker:** Animated live ticker for high-priority news alerts managed dynamically from the admin dashboard.
* **Featured News Grid:** Showcase main breaking headlines with a primary featured article card and secondary news items.
* **Category Sections:** Automatically displays top articles categorized by Politics, Business, Technology, Sports, Entertainment, Health, Lifestyle, Education, and World.
* **Trending News:** Displays top-read news articles dynamically ranked by reader view counts.
* **Multimedia Coverage:**
  * **Photo Gallery System:** Dedicated image albums with interactive lightbox viewing (`/gallery/`).
  * **Video News:** YouTube embedded video bulletins and sports highlights (`/videos/`).
* **Article Page & Engagement:**
  * Breadcrumbs navigation and category tags.
  * Reader view counter automatically incrementing on visits.
  * One-click social sharing buttons (Facebook, X/Twitter, WhatsApp, Copy Link).
  * Interactive reader comment submission and moderation system.
  * Related articles and latest news sidebar.
* **Live Search & SEO:**
  * Full-text search across article titles, content, categories, and tags (`/search/?q=keyword`).
  * SEO meta tags, Open Graph card support, friendly slug URLs, and `robots.txt`.
* **Static Pages:** About Us, Contact Us form (submits directly to inbox), and Editorial Team list.

---

### 🛡️ Custom Admin Dashboard (`/dashboard/`)
* **Custom Non-Default Admin CMS:** Completely custom-built administrative dashboard (`/dashboard/`), eliminating reliance on default Django admin for non-technical content management.
* **Dashboard Overview & Analytics:**
  * Real-time counters: Total Articles, Published News, Drafts, Views Count, Categories, Authors, Comments, Photo Galleries, Subscribers, Unread Messages.
  * Seven-day aggregate article page views and top-performing stories without storing visitor IP addresses or cookies.
  * Recent activity feed and quick-action shortcuts.
* **Content Management System (CRUD):**
  * **News Management:** Search, filter by category/status/author, pagination, revisions, draft/review/publish workflows, scheduled publishing, featured & breaking flags, and featured image upload.
  * **Category Management:** Create, edit, set order priority, activate/deactivate navigation categories.
  * **Tag Management:** Manage subjects and indexing tags.
  * **Author Management:** Manage editorial team user profiles, roles, bios, profile photos, password validation, and password reset emails.
  * **Media Library:** Centralized image library with one-click copy URL and file management.
  * **Photo Gallery Management:** Build image albums with cover photos and image lists.
  * **Video News Management:** Add YouTube video URLs with auto-extracted embed IDs.
  * **Comments Moderation:** Approve, mark as spam, reject, or delete reader comments.
  * **Contact Messages Inbox:** View visitor inquiries, toggle read/unread status, and delete messages.
  * **Breaking News Ticker Management:** Add custom text tickers linked to articles and toggle active status.
  * **Site Settings & Social Links:** Update website title, metadata, logo/favicon/header image, maps link, contact details, social links, and optional Search Console/GA4 integrations.
  * **Operations:** Super Admin audit log and basic database/email/debug health status.

---

## 🛠️ Technology Stack

* **Backend:** Python 3.14+, Django 6.1, Django ORM
* **Database:** SQLite (Development)
* **Frontend:** HTML5, Tailwind CSS, Vanilla JavaScript, FontAwesome Icons
* **Security & Environment:** `python-dotenv`, CSRF Protection, Django Password Hashing

---

## 🚀 Quick Start & Installation

### 1. Prerequisites
* Python 3.10 or higher installed on your system.

### 2. Clone / Setup Project Directory
Navigate to the project root directory:
```bash
cd NewsWebsite
```

### 3. Create & Activate Virtual Environment
On Windows:
```bash
python -m venv venv
.\venv\Scripts\activate
```

On Linux/macOS:
```bash
python3 -m venv venv
source venv/bin/activate
```

### 4. Install Dependencies
```bash
pip install -r requirements.txt
```

### 5. Environment Variables Setup
Copy `.env.example` to `.env`, generate a unique Django secret key, and set it locally:
```bash
cp .env.example .env
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```
Configure `.env` (do not commit it):
```env
SECRET_KEY=<the-generated-secret>
DEBUG=False
ALLOWED_HOSTS=localhost,127.0.0.1
CSRF_TRUSTED_ORIGINS=
```
For local development only, set `DEBUG=True`. Never use the development server with DEBUG enabled on a public tunnel or production host. Production requires a unique `SECRET_KEY` and explicit `ALLOWED_HOSTS`.

Password reset and account invitations use Django email settings from environment variables. In development, the console email backend prints reset links in the server terminal. In production, configure `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` (or SSL), and `DEFAULT_FROM_EMAIL` in `.env`; do not share or commit those credentials.

### Using the forgot-password link

The reset form must be given the same email address saved on the editorial user's Django account. With local `DEBUG=True`, Django uses the console email backend by default: submit the form, leave the page open, then copy the reset URL from the terminal window running `manage.py runserver` and open it in your browser. The URL expires after two hours. To deliver a real email, configure SMTP in `.env` (for Gmail, use an App Password, not your normal account password), restart the server, and submit the reset form again. The page intentionally does not reveal whether an email address belongs to an account.

### 6. Database Migration & Seed Data
Run migrations and populate realistic sample news articles, categories, photo galleries, videos, site settings, and editorial accounts:
```bash
python manage.py migrate
python seed_data.py
```

---

## 🔑 Administrative Account

Create your own administrator with `python manage.py createsuperuser`. If you already use a seeded local account, change its password before sharing the site or enabling any public access:

```bash
python manage.py changepassword <username>
```

Do not use or publish sample credentials. Add editorial users from the Super Admin dashboard and send their password-reset link after setting up email delivery.
---

## 💻 Running the Development Server

Start the Django development server:
```bash
python manage.py runserver
```

Open your browser and navigate to:
* **Public Portal:** [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
* **Custom CMS Dashboard:** [http://127.0.0.1:8000/dashboard/](http://127.0.0.1:8000/dashboard

* **Dashboard for SuperAdmin:** **username:** Admin / **Password:** adminpassword123
* **Dashboard for Editor:** **username:** author_sita / **password:** authorpassword123
* **Dashboard for Reporter:** **username:** sagar_editor / **password:** editorpassword123

## 🗓️ Scheduled Article Publishing

Apply migrations before scheduling:

```bash
python manage.py migrate
```

Editors and Super Admins can choose **Scheduled** and enter a future Nepal-local date/time in the article editor. To reschedule, edit the time; to cancel, change the status to Draft or another workflow state. Public pages only show an article after the publishing command marks it published.

Run the command once to publish due articles:

```bash
python manage.py publish_scheduled_articles
```

The command is idempotent and uses the database status transition to prevent duplicate publishing. Configure it to run every minute:

* **Windows Task Scheduler:** Open Task Scheduler and choose **Create Task**. Under **General**, name it `News Portal Scheduled Publishing`; for initial testing select **Run only when user is logged on**. Under **Triggers**, add a daily trigger and set **Repeat task every** `1 minute` for **Indefinitely**. Under **Actions**, choose **Start a program** and enter:
  * Program: `C:\path\to\NewsWebsite\venv\Scripts\python.exe`
  * Arguments: `manage.py publish_scheduled_articles`
  * Start in: `C:\path\to\NewsWebsite`
  Replace `C:\path\to\NewsWebsite` with the actual project folder. Under **Settings**, choose **If the task is already running: Do not start a new instance**. Save, select the task, and click **Run** once to test. The PC must be awake and the task must remain enabled. To run while signed out, choose **Run whether user is logged on or not**; Windows will ask for that account's password.
* **Linux cron:** Add `* * * * * cd /path/to/NewsWebsite && /path/to/NewsWebsite/venv/bin/python manage.py publish_scheduled_articles` to the application user's crontab.

The hosting process must have the same database, environment variables, and project files as the web app. Django uses `Asia/Kathmandu` for local schedule entry and display, and stores timezone-aware timestamps.

---

## 📁 Project Structure

```
NewsWebsite/
├── accounts/            # User authentication & Author Profile app
├── cms_dashboard/       # Custom Admin CMS Dashboard management app
├── contact_us/          # Contact messages & Newsletter subscriber app
├── core/                # Core homepage, search, settings, & context processors
├── media_gallery/       # Photo Gallery, Videos, & Media Library app
├── news/                # Categories, Tags, Articles, & Comments app
├── news_portal/         # Main Django project settings and root URLs
├── media/               # User uploaded images and featured media
├── static/              # Static assets and robots.txt
├── templates/           # Reusable HTML Django templates & UI components
│   ├── accounts/
│   ├── dashboard/
│   ├── gallery/
│   ├── home/
│   ├── includes/        # Reusable components (navbar, footer, ticker, cards)
│   ├── news/
│   ├── pages/
│   └── video/
├── user_comments/       # Reader comments and moderation app
├── .env.example         # Template environment file
├── db.sqlite3           # SQLite database
├── manage.py            # Django management CLI
├── requirements.txt     # Python project dependencies
└── seed_data.py         # Seed script for initial test data
```

---

## 📄 License
This project is licensed under the MIT License.
