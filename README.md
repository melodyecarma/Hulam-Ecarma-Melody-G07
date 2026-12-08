# Hulam: Looking for something?

Hulam is a web application that lets students within the same school lend and borrow small everyday items such as chargers, calculators, umbrellas, and rulers. It replaces scattered confession-page posts with an organized, trackable system for borrowing and returning items.

**Tech stack:** Python, Django, PostgreSQL (Supabase)

## Features

### Standard features (Project Development 1)
- Account registration (name, email, password, school/department)
- Login / Logout
- Role-based dashboards (Student and Administrator)
- User profile (view and edit)

### Core feature (Project Development 2): Item Posting and Borrowing
A full vertical slice (database, backend, frontend) for posting items and tracking borrows through to return.

- **Post items:** students list items they are willing to lend (name, category, condition, description, status).
- **Item directory:** all logged-in users can browse, search by keyword, and filter by category.
- **Edit / delete:** owners can edit or delete their own items. Administrators can remove inappropriate posts.
- **Borrow requests:** a student can request an available item (not their own) with an optional message.
- **Approval workflow:** the lender approves a request and sets the return date and time, or declines it. Approving marks the item as Borrowed and declines other pending requests for it.
- **Return tracking:** the lender marks the item as returned, which makes it Available again. Borrowers can cancel a pending request.
- **Dashboard reminders:** the student dashboard shows overdue returns, returns due within 24 hours, active borrows, pending requests, and items overdue from borrowers.

### Validation and business rules
- Item name must be at least 3 characters; category is required.
- You cannot borrow your own item or an unavailable item.
- You cannot send a second pending request for the same item.
- The return date must be in the future.
- Only the lender can approve, decline, or mark returned. Only the borrower can cancel.

### Roles
| Role | Access |
|------|--------|
| Student | Post items, browse, request to borrow, manage own items and requests, see reminders |
| Administrator | Everything above plus the admin dashboard, user list, and removal of any item |

## Database design (ERD)

```mermaid
erDiagram
    CUSTOM_USER {
        int id PK
        string username
        string email
        string role "STUDENT or ADMIN"
        string department
        string contact_number
        image profile_photo
    }
    CATEGORY {
        int id PK
        string name
    }
    ITEM {
        int id PK
        int owner_id FK "lender"
        int category_id FK
        string name
        text description
        string condition "NEW, GOOD, FAIR"
        string status "AVAILABLE, BORROWED, UNAVAILABLE"
        datetime created_at
        datetime updated_at
    }
    BORROW_REQUEST {
        int id PK
        int item_id FK
        int borrower_id FK
        string status "PENDING, APPROVED, DECLINED, RETURNED, CANCELLED"
        text note
        datetime return_due "set by lender"
        datetime requested_at
        datetime returned_at
    }

    CUSTOM_USER ||--o{ ITEM : "lends"
    CATEGORY ||--o{ ITEM : "groups"
    ITEM ||--o{ BORROW_REQUEST : "receives"
    CUSTOM_USER ||--o{ BORROW_REQUEST : "borrows"
```

## Setup

### 1. Clone the repository
```
git clone https://github.com/melodyecarma/Hulam-Ecarma-Melody-G07.git
cd Hulam-Ecarma-Melody-G07
```

### 2. Create and activate a virtual environment
```
python -m venv .venv
```
- Windows (PowerShell): `.venv\Scripts\Activate.ps1`
- Windows (cmd): `.venv\Scripts\activate.bat`
- Mac/Linux: `source .venv/bin/activate`

### 3. Install dependencies
```
pip install -r requirements.txt
```

### 4. Create a `.env` file in the project root
```
SECRET_KEY=your-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

DB_NAME=postgres
DB_USER=your-supabase-db-user
DB_PASSWORD=your-supabase-db-password
DB_HOST=your-supabase-pooler-host
DB_PORT=5432
DB_SSLMODE=require
```
Get the database values from your Supabase project under **Connect → Session pooler**. The `.env` file is listed in `.gitignore` and must never be committed.

### 5. Apply migrations
```
python manage.py migrate
```

### 6. Create an administrator account
```
python manage.py createsuperuser
```

### 7. Add item categories
Run the server, open `/admin/`, and add categories under **Items → Categories** (for example: Charger, Calculator, Umbrella, Stationery, Other).

### 8. Run the server
```
python manage.py runserver
```
Open http://127.0.0.1:8000/

## Project structure
```
accounts/    custom user model, registration, login/logout, profile
dashboard/   role-based dashboards and return reminders
items/       Category, Item and BorrowRequest models, views, forms and URLs
templates/   HTML templates (base, accounts, dashboard, items)
hulam/       project settings and root URL configuration
docs/        PD2 completion report
```

## Git workflow
- `main`: stable code only
- `develop`: integration branch
- `feature/<name>`: one branch per feature, merged into `develop` through a Pull Request


## Running the tests

The automated tests cover the core feature (items and borrowing) and the access-control rules.

```
python manage.py test
```

To run only the core feature tests:

```
python manage.py test items
```

Tests run against a temporary in-memory SQLite database (configured in `hulam/settings.py` when `test` is in the command), so they never touch your Supabase data. All tests should finish with `OK`.

What the tests check: login is required, valid and invalid item input, a user cannot edit, delete, approve, or cancel another user's records, the return date cannot be in the past, duplicate pending requests are blocked, and items with borrow history cannot be deleted.

## Deployment
Live site: https://hulam.onrender.com

### Test accounts
| Role | Username | Password |
|------|----------|----------|
| Student | Nemumero | HulamBorrow#2026 |
| Student | asteleda | HulamLend#2026 |
| Administrator | hulam_admin | hulampass123 |

### Deployment steps
1. Created a PostgreSQL database on Supabase.
2. Created a Web Service on Render connected to the `main` branch.
3. Set environment variables: `SECRET_KEY`, `DEBUG=False`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_SSLMODE=require`.
4. Build command: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate`
5. Start command: `gunicorn hulam.wsgi:application`

## Author
Ecarma, Melody: Section G07