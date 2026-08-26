# Plan Implementacji: Prosty i Nowoczesny Issue Tracker

Kompletny plan budowy lekkiego, nowoczesnego i intuicyjnego systemu śledzenia zgłoszeń (Issue Tracker) w architekturze Server-Rendered (FastAPI + Jinja2 + HTMX) z bazą PostgreSQL, Alembic oraz deploymentem Caddy + Docker Compose.

---

## 1. Architektura i Stack Technologiczny

- **Backend**: Python 3.11+ / FastAPI (asynchroniczny, szybki, modułowy).
- **ORM & DB**: SQLAlchemy 2.0 (asynchroniczny `asyncpg` dla PostgreSQL w produkcji, `aiosqlite` w szybkich testach jednostkowych/integracyjnych) + **Alembic** do migracji bazy danych.
- **Frontend**: **Jinja2** (szablony SSR) + **HTMX** (dynamiczne interakcje bez ciężkich frameworków SPA: filtry live, dodawanie/edycja komentarzy w miejscu, szybkie zmiany statusów) + nowoczesny, lekki **CSS** (design system z dark/light mode, font Inter, mikroanimacje, pełna responsywność RWD).
- **Markdown & Bezpieczeństwo**: Bezpieczny parser Markdown z `bleach` / `nh3` (odkażanie HTML, ochrona przed XSS).
- **Bezpieczeństwo sesji**: Szyfrowane/podpisane ciasteczka sesyjne HTTP-Only, ochrona CSRF, haszowanie haseł `bcrypt`/`argon2`, weryfikacja uprawnień RBAC (Admin, User, Reporter, Assignee).
- **Infrastruktura & Deployment**: `Dockerfile`, `docker-compose.yml`, `Caddyfile` (automatyczny HTTPS/TLS, reverse proxy), `deploy.sh`, `backup.sh` (skrypt kopii zapasowych PostgreSQL przez `pg_dump`).

---

## 2. Model Danych (PostgreSQL / SQLAlchemy)

1. **`User`**:
   - `id`: Integer / UUID
   - `email`: String (unikalny, indeksowany)
   - `name`: String
   - `password_hash`: String
   - `role`: Enum (`ADMIN`, `USER`)
   - `is_active`: Boolean (domyślnie `True`)
   - `created_at`, `updated_at`: DateTime
2. **`IssueType`**:
   - `id`: Integer
   - `name`: String (unikalny, np. `Bug`, `Feature`, `Task`)
   - `description`: Optional String
   - `is_active`: Boolean (domyślnie `True`)
   - `created_at`, `updated_at`: DateTime
3. **`Issue`**:
   - `id`: Integer (klucz główny, czytelny numer `#123`)
   - `title`: String (wymagany)
   - `description`: Optional Text (wspiera bezpieczny Markdown)
   - `issue_type_id`: ForeignKey (`IssueType.id`)
   - `status`: Enum (`OPEN`, `IN_PROGRESS`, `CLOSED`, domyślnie `OPEN`)
   - `reporter_id`: ForeignKey (`User.id`)
   - `assignee_id`: Optional ForeignKey (`User.id`)
   - `created_at`, `updated_at`: DateTime
   - `closed_at`: Optional DateTime (ustawiany automatycznie przy przejściu na `CLOSED`)
4. **`Tag`**:
   - `id`: Integer
   - `name`: String (unikalny, indeksowany)
5. **`IssueTag`**:
   - Tabela asocjacyjna Many-to-Many (`issue_id`, `tag_id`)
6. **`Comment`**:
   - `id`: Integer
   - `issue_id`: ForeignKey (`Issue.id`, cascade delete)
   - `author_id`: ForeignKey (`User.id`)
   - `content`: Text (bezpieczny Markdown)
   - `created_at`, `updated_at`: DateTime

---

## 3. Kluczowe Zasady Biznesowe i Uprawnienia

- **Autostart / Seeding**:
  - Przy starcie aplikacji, jeśli baza jest pusta, automatycznie tworzy pierwszego administratora z `ADMIN_EMAIL` i `ADMIN_PASSWORD`.
  - Automatycznie seeduje domyślne typy zgłoszeń: `Bug`, `Feature`, `Task`.
- **Ochrona Administratorów**:
  - Blokada dezaktywacji lub zmiany roli ostatniego aktywnego administratora w systemie.
- **Dezaktywowani Użytkownicy**:
  - Natychmiastowa blokada logowania oraz blokada wykonywania jakichkolwiek akcji przez istniejące sesje.
- **Zarządzanie Issue**:
  - Tworzenie: Dostępne dla każdego aktywnego użytkownika. Wybór tylko spośród **aktywnych** typów issue.
  - Edycja: Dostępna dla **Reportera**, **Assignee** oraz **Administratora**.
  - Zmiana statusu (`OPEN` ↔ `IN_PROGRESS` ↔ `CLOSED`): Dostępna dla uprawnionych użytkowników.
  - Wyświetlanie: Dezaktywowany typ issue nadal wyświetla się poprawnie w istniejących zgłoszeniach.
- **Komentarze**:
  - Edycja i usuwanie własnych komentarzy przez autora.
  - Moderacja (edycja/usuwanie) dowolnego komentarza przez Administratora.
- **Wyszukiwanie i Filtrowanie**:
  - Filtrowanie wielokryterialne (AND): wyszukiwanie tekstowe w tytule/opisie, status, typ, tag, assignee, reporter.
  - Wydajna paginacja po stronie serwera.

---

## 4. Struktura Projektu

```text
simple-issue-tracker/
├── app/
│   ├── core/
│   │   ├── config.py           # Pydantic Settings (.env, DATABASE_URL, etc.)
│   │   ├── database.py         # Async engine, sessionmaker, Base
│   │   ├── security.py         # Hashowanie haseł, weryfikacja, ciasteczka/sesje, CSRF
│   │   ├── markdown.py         # Bezpieczny renderer Markdown + sanitizacja HTML
│   │   └── init_db.py          # Automatyczny seed pierwszego admina i typów
│   ├── models/                 # Modele SQLAlchemy 2.0 (User, Issue, IssueType, Tag, Comment)
│   ├── schemas/                # Schematy Pydantic do walidacji danych
│   ├── services/               # Czysta logika biznesowa (Issues, Users, Types, Comments, Tags)
│   ├── routers/                # Endpointy FastAPI (HTML + HTMX partiale + JSON API)
│   │   ├── auth.py             # Logowanie, wylogowanie
│   │   ├── issues.py           # Lista, filtry, widok szczegółów, tworzenie, edycja, status
│   │   ├── comments.py         # Dodawanie, edycja, usuwanie komentarzy (HTMX)
│   │   ├── tags.py             # Obsługa tagów i autouzupełniania
│   │   ├── admin_users.py      # Zarządzanie użytkownikami (role, aktywacja/dezaktywacja)
│   │   ├── admin_types.py      # Zarządzanie typami zgłoszeń
│   │   └── health.py           # /health endpoint (sprawdzenie DB)
│   ├── templates/              # Szablony Jinja2 (layout, strony, partiale HTMX)
│   │   ├── base.html
│   │   ├── auth/login.html
│   │   ├── issues/
│   │   │   ├── list.html
│   │   │   ├── _table_rows.html
│   │   │   ├── detail.html
│   │   │   ├── form.html
│   │   │   └── _comments.html
│   │   └── admin/
│   │       ├── users.html
│   │       └── issue_types.html
│   ├── static/
│   │   ├── css/style.css       # Nowoczesny, dopracowany CSS (zmienne, dark/light, micro-interactions)
│   │   └── js/htmx.min.js      # HTMX library
│   └── main.py                 # Inicjalizacja FastAPI, middleware, montowanie routerów
├── alembic/                    # Konfiguracja i wersje migracji bazy danych
├── tests/                      # Zestaw testów pytest (auth, issues, comments, permissions, admin)
├── Dockerfile                  # Optymalny kontener produkcyjny
├── docker-compose.yml          # App + PostgreSQL + Caddy
├── Caddyfile                   # Konfiguracja reverse-proxy i HTTPS
├── .env.example                # Wzorzec konfiguracji środowiska
├── deploy.sh                   # Automatyczny skrypt wdrożenia
├── backup.sh                   # Skrypt backupu bazy PostgreSQL
├── README.md                   # Kompletna dokumentacja użytkownika i instalacji
└── ARCHITECTURE.md             # Opis architektury i decyzji technicznych
```

---

## 5. Plan Weryfikacji i Testów

1. **Testy jednostkowe i integracyjne (`pytest`)**:
   - `test_auth.py`: logowanie, błędne hasło, zablokowany użytkownik, wylogowanie, ochrona sesji.
   - `test_issues.py`: tworzenie issue, walidacja pól, autoselekcja reportera, zmiana statusów, edycja (uprawnienia reporter vs assignee vs admin vs obcy user).
   - `test_filters.py`: filtrowanie wielokrotne (status AND type AND tag AND assignee), wyszukiwanie tekstowe, paginacja.
   - `test_comments.py`: dodawanie komentarza, edycja i usunięcie przez autora, moderacja przez admina, blokada edycji przez innego usera.
   - `test_admin.py`: tworzenie usera, dezaktywacja/aktywacja, zmiana roli, ochrona ostatniego admina, zarządzanie typami zgłoszeń.
   - `test_security.py`: ochrona przed XSS w markdownie i polach tekstowych, ochrona CSRF.
2. **Weryfikacja Kontenera & Healthcheck**:
   - Uruchomienie aplikacji w środowisku Docker i test endpointu `/health`.
   - Test migracji Alembic i automatycznego seedowania pierwszego administratora.

Czy zatwierdzasz powyższy plan implementacji? Po akceptacji przystąpię do realizacji krok po kroku.
