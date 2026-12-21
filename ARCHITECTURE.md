# 🏗️ Architektura Systemu — Issue Tracker

Dokument opisuje architekturę techniczną, przyjęte wzorce projektowe, organizację warstw oraz wytyczne dotyczące przyszłej rozbudowy systemu.

---

## 1. Filozofia Projektowa i Założenia

Główną zasadą przyświecającą projektowi jest **"Prostota przede wszystkim" (KISS + YAGNI)**. Zamiast budować skomplikowaną architekturę SPA (Single Page Application) z redundantnym stanem po stronie klienta (React/Vue) oraz ciężkim API JSON, wybrano podejście **Server-Rendered z dynamicznymi rozszerzeniami HTMX**:

- **Brak zbędnego narzutu kompilacji frontendu**: szablony Jinja2 renderują gotowy, semantyczny kod HTML.
- **Szybkość i responsywność**: HTMX zapewnia dynamiczną wymianę fragmentów DOM (filtry na żywo, komentarze, inline-edit) bez konieczności przeładowywania całej strony.
- **Czysta separacja warstw**: Podział na warstwę tras (`routers`), warstwę logiki biznesowej (`services`), warstwę dostępu do danych (`models` / SQLAlchemy) oraz warstwę szablonów (`templates`).

---

## 2. Diagram Architektury Warstwowej

```text
+---------------------------------------------------------------+
|                      Klient / Przeglądarka                    |
|             (HTML5, CSS Design System, HTMX Engine)           |
+-------------------------------+-------------------------------+
                                | HTTP(S) (Caddy Reverse Proxy)
                                v
+---------------------------------------------------------------+
|                   FastAPI Presentation Layer                  |
|  - Routers: auth, issues, comments, admin_users, admin_types  |
|  - Dependencies: Session Auth, RBAC, CSRF Protection, DB DI   |
+-------------------------------+-------------------------------+
                                |
                                v
+---------------------------------------------------------------+
|                     Business Logic Layer                      |
|  - Services: IssueService, UserService, CommentService, etc.  |
|  - Validations, Permission Checks, Safe Markdown Rendering    |
+-------------------------------+-------------------------------+
                                |
                                v
+---------------------------------------------------------------+
|                   Data Access & Persistence                   |
|  - SQLAlchemy 2.0 Async ORM (Models & Query Builders)        |
|  - Alembic (Database Schema Migrations)                       |
+-------------------------------+-------------------------------+
                                |
                                v
+---------------------------------------------------------------+
|                   Baza Danych: PostgreSQL 16                  |
+---------------------------------------------------------------+
```

---

## 3. Organizacja Kodu w Projekcie

```text
app/
├── core/
│   ├── config.py           # Konfiguracja środowiska (Pydantic BaseSettings)
│   ├── database.py         # Asynchroniczny silnik SQLAlchemy i sesje
│   ├── security.py         # Haszowanie bcrypt, podpisane tokeny sesji i CSRF
│   ├── markdown.py         # Bezpieczny renderer Markdown z filtracją bleach (anty-XSS)
│   └── init_db.py          # Auto-seeding konta administratora i typów przy starcie
├── models/                 # Deklaratywne modele SQLAlchemy (User, Issue, IssueType, Tag, Comment)
├── schemas/                # Schematy walidacji danych (Pydantic)
├── services/               # Czysta logika biznesowa i uprawnienia
├── routers/                # Endpointy FastAPI (HTML, HTMX partials, JSON API)
│   ├── auth.py             # Logowanie, wylogowanie, sesje
│   ├── issues.py           # Zgłoszenia: lista, filtry, szczegóły, statusy, assignee
│   ├── comments.py         # Komentarze z dynamicznym swapem HTMX
│   ├── admin_users.py      # Zarządzanie użytkownikami (RBAC)
│   ├── admin_types.py      # Zarządzanie typami zgłoszeń
│   └── health.py           # Endpoint diagnostyczny /health
├── templates/              # Szablony Jinja2 (układy stron i partiale HTMX)
└── static/                 # Statyczne zasoby (custom CSS, biblioteka HTMX)
```

---

## 4. Bezpieczeństwo i Uprawnienia

### A. Uwierzytelnianie i Sesje
- Hasła użytkowników są haszowane przy użyciu algorytmu `bcrypt` z losową solą (salt).
- Sesje oparte są na kryptograficznie podpisanych ciasteczkach `HttpOnly` z atrybutem `SameSite=Lax`. W środowisku produkcyjnym automatycznie włączana jest flaga `Secure`.
- Każde zapytanie weryfikuje status aktywności użytkownika (`is_active`). Dezaktywowany użytkownik natychmiast traci dostęp do systemu.

### B. Kontrola Dostępu (RBAC & Uprawnienia Kontekstowe)
- **Administrator (`admin`)**: Pełny dostęp do zarządzania użytkownikami, typami zgłoszeń, moderacji komentarzy oraz edycji dowolnych issue.
- **Zwykły użytkownik (`user`)**: Może tworzyć zgłoszenia i komentować.
- **Uprawnienia do issue**: Edycję (tytuł, opis, typ, tagi) ma **Zgłaszający (Reporter)** i **Administrator**; status może zmieniać także **Przypisany (Assignee)**; osobę przypisaną zmienia tylko Administrator.
- **Edycja/usunięcie komentarza**: Dostępna dla **Autora** lub **Administratora**.
- **Ochrona Administratorów**: Blokada dezaktywacji lub degradacji ostatniego aktywnego administratora w systemie na poziomie logiki biznesowej.

### C. Ochrona przed Atakami Webowymi
- **XSS (Cross-Site Scripting)**: Wszystkie opisy i komentarze formatowane w Markdown są parsowane, a wyjściowy kod HTML jest filtrowany przez bibliotekę `bleach` z białą listą dozwolonych tagów i protokołów.
- **CSRF (Cross-Site Request Forgery)**: Operacje modyfikujące (POST, DELETE) wymagają ważnego tokenu CSRF powiązanego z sesją, przekazywanego w formularzu lub nagłówku `X-CSRF-Token` (obsługiwanym automatycznie przez HTMX).
- **SQL Injection**: Wszystkie zapytania są wykonywane z użyciem parametryzowanego ORM SQLAlchemy 2.0.

---

## 5. Wytyczne Dotyczące Rozszerzalności (Extensibility)

Kod został zaprojektowany w taki sposób, aby przyszłe funkcjonalności można było dodać bez konieczności przepisywania istniejącej bazy:

1. **Wiele Projektów (Multi-project)**:
   - Wystarczy dodać model `Project` (`id`, `name`, `key`, `description`) i kolumnę `project_id = ForeignKey('projects.id')` w modelu `Issue`.
2. **Załączniki (Attachments)**:
   - Dodać model `Attachment` (`id`, `issue_id`, `filename`, `file_path`, `uploaded_by`) i dedykowany router do uploadu plików (np. do S3 / lokalnego storage).
3. **Historia Zmian (Audit Log / Activity)**:
   - Dodać model `IssueActivity` (`id`, `issue_id`, `user_id`, `action`, `old_value`, `new_value`, `timestamp`) wywoływany w metodach `IssueService`.
4. **Powiadomienia E-mail / Webhooki**:
   - Wykorzystać FastAPI `BackgroundTasks` do asynchronicznego wysyłania maili lub wywoływania webhooków HTTP po utworzeniu/zamknięciu zgłoszenia.
5. **Klucze API (API Tokens)**:
   - Dodać model `ApiToken` (`id`, `user_id`, `token_hash`, `expires_at`) i rozszerzyć zależność `get_optional_current_user` o weryfikację nagłówka `Authorization: Bearer <token>`.
