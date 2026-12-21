# ⚡ Walkthrough: Prosty i Nowoczesny Issue Tracker

Zrealizowano kompletną implementację prostego, wydajnego i nowoczesnego systemu do śledzenia zgłoszeń (**Issue Tracker**) zgodnie ze wszystkimi wytycznymi technicznymi i biznesowymi.

---

## 1. Wykonane Prace

### A. Architektura i Backend
- [x] **FastAPI + SQLAlchemy 2.0 Async + PostgreSQL**: Asynchroniczna warstwa danych, silnik bazy, zarządzanie sesjami i transakcjami.
- [x] **Alembic**: Skonfigurowane środowisko migracji asynchronicznych wraz z pierwszą migracją bazy danych (`alembic/versions/0001_initial_schema.py`).
- [x] **Auto-seeding**: Automatyczne tworzenie pierwszego konta administratora (`ADMIN_EMAIL`, `ADMIN_PASSWORD`) oraz domyślnych typów zgłoszeń (`Błąd`, `Funkcja`, `Zadanie`) przy pierwszym uruchomieniu.
- [x] **Bezpieczeństwo**:
  - Haszowanie haseł `bcrypt`.
  - Podpisane ciasteczka sesyjne `HttpOnly` + `SameSite`.
  - Ochrona przed CSRF (tokeny formularzy i nagłówki HTMX).
  - Bezpieczny parser Markdown z filtracją `bleach` (ochrona przed XSS).
  - Ochrona przed usunięciem / dezaktywacją ostatniego administratora w systemie.
  - Natychmiastowa blokada dostępu dla użytkowników dezaktywowanych.

### B. Funkcjonalności Biznesowe i Logika Zgłoszeń
- [x] **Pełny cykl życia Issue**:
  - Tworzenie (tytuł, opis, typ, tagi, opcjonalny assignee).
  - Statusy: `OPEN` ↔ `IN_PROGRESS` ↔ `CLOSED` wraz z automatyczną rejestracją `closed_at`.
  - Uprawnienia: edycję (tytuł, opis, typ, tagi) ma **Zgłaszający (Reporter)** i **Administrator**; status może zmieniać także **Przypisany (Assignee)**; osobę przypisaną zmienia tylko Administrator.
  - Wielokryterialne filtrowanie (koniunkcja AND): szukanie po tekście, statusie, typie, tagu, assignee, reporterze z paginacją.
- [x] **Komentarze**:
  - Chronologiczny wątek dyskusji pod zgłoszeniem.
  - Live add / edit / delete przez HTMX bez przeładowania całej strony.
  - Uprawnienia dla autora i moderacja dla administratora.
- [x] **Zarządzanie Typami i Tagi**:
  - Tworzenie i dezaktywacja typów zgłoszeń (dezaktywowany typ nie może być wybrany dla nowych zgłoszeń, ale istnieje w starych).
  - Dynamiczne tagi wielokrotnego użytku (`#tag`).
- [x] **Panel Administratora**:
  - Zarządzanie użytkownikami (tworzenie, zmiana ról `admin`/`user`, aktywacja/dezaktywacja).
  - Zarządzanie typami zgłoszeń.

### C. Frontend & UX
- [x] **Jinja2 + HTMX**: Szybki, lekki server-side rendering z dynamicznymi aktualizacjami fragmentów DOM.
- [x] **Nowoczesny CSS**:
  - Czysty design system z paletą barw Slate/Indigo/Emerald/Amber/Rose.
  - Obsługa trybu ciemnego (Dark Mode) z automatyczną detekcją i przełącznikiem 🌙/☀️.
  - Wyraziste badge dla statusów i typów.
  - Pełna responsywność (Mobile / Desktop).

### D. DevOps & Deployment
- [x] **`Dockerfile`**: Zoptymalizowany obraz Pythona dla produkcji.
- [x] **`docker-compose.yml`**: Gotowy stack: Aplikacja + PostgreSQL 16 + Caddy (automatyczny SSL/TLS).
- [x] **`Caddyfile`**: Reverse proxy, automatyczne HTTPS oraz nagłówki bezpieczeństwa.
- [x] **`deploy.sh`**: Automatyczny skrypt wdrożeniowy dla serwerów VPS.
- [x] **`backup.sh`**: Skrypt tworzenia kopii zapasowych bazy danych z kompresją `gzip` i retencją 14 dni.
- [x] **`/health`**: Endpoint monitorujący stan aplikacji i bazy danych.

---

## 2. Weryfikacja i Testy

Uruchomiono pełny zestaw testów automatycznych `pytest`:

```text
============================= test session starts =============================
platform win32 -- Python 3.14.3, pytest-9.1.1, pluggy-1.6.0
rootdir: C:\Users\grzes\Documents\Projects\simple-issue-tracker
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.14.2, asyncio-1.4.0
asyncio: mode=Mode.AUTO, debug=False, asyncio_default_fixture_loop_scope=session, asyncio_default_test_loop_scope=function
collected 19 items

tests\test_admin.py ...                                                  [ 15%]
tests\test_auth.py ....                                                  [ 36%]
tests\test_comments.py .                                                 [ 42%]
tests\test_filters.py .                                                  [ 47%]
tests\test_health.py .                                                   [ 52%]
tests\test_issues.py .....                                               [ 78%]
tests\test_security.py .                                                 [ 84%]
tests\test_security_tokens.py ...                                        [100%]

======================== 19 passed, 1 warning in 9.06s ========================
```

Wszystkie 19 testów zakończyło się wynikiem pozytywnym.

---

## 3. Kompletna Dokumentacja Projektowa
- [README.md](file:///c:/Users/grzes/Documents/Projects/simple-issue-tracker/README.md) — instrukcja instalacji, uruchomienia lokalnego i kontenerowego, konfiguracji zmiennych środowiskowych, migracji i backupów.
- [ARCHITECTURE.md](file:///c:/Users/grzes/Documents/Projects/simple-issue-tracker/ARCHITECTURE.md) — opis architektury warstwowej, bezpieczeństwa oraz zasad bezbolesnej rozbudowy systemu.
