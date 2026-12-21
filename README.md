# ⚡ Simple & Modern Issue Tracker

> **Prosty, nowoczesny i wydajny system śledzenia zgłoszeń (Issue Tracker) dla zwinnych zespołów.**  
> Zbudowany z myślą o prostocie (KISS/YAGNI), czytelności i łatwej rozbudowie bez konieczności przepisywania kodu.

---

## 📋 Spis Treści

1. [O Projekcie](#-o-projekcie)
2. [Stack Technologiczny](#-stack-technologiczny)
3. [Główne Funkcjonalności](#-główne-funkcjonalności)
4. [Architektura Systemu](#-architektura-systemu)
5. [Wymagania Wstępne](#-wymagania-wstępne)
6. [Instalacja i Uruchomienie Lokalne (Development)](#-instalacja-i-uruchomienie-lokalne-development)
   - [Opcja A: Szybki start z bazą SQLite](#opcja-a-szybki-start-z-bazą-sqlite)
   - [Opcja B: Start z lokalną bazą PostgreSQL](#opcja-b-start-z-lokalną-bazą-postgresql)
7. [Wdrożenie Produkcyjne na VPS (Production Deployment)](#-wdrożenie-produkcyjne-na-vps-production-deployment)
   - [Architektura Produkcyjna](#architektura-produkcyjna)
   - [Krok 1: Wymagania serwera i konfiguracja DNS](#krok-1-wymagania-serwera-i-konfiguracja-dns)
   - [Krok 2: Klonowanie repozytorium na serwer](#krok-2-klonowanie-repozytorium-na-serwer)
   - [Krok 3: Konfiguracja zmiennych środowiskowych (.env)](#krok-3-konfiguracja-zmiennych-środowiskowych-env)
   - [Krok 4: Uruchomienie wdrożenia (deploy.sh)](#krok-4-uruchomienie-wdrożenia-deploysh)
   - [Krok 5: Weryfikacja działania i certyfikatu SSL](#krok-5-weryfikacja-działania-i-certyfikatu-ssl)
8. [Automatyczny Seed Pierwszego Administratora](#-automatyczny-seed-pierwszego-administratora)
9. [Migracje Bazy Danych (Alembic)](#-migracje-bazy-danych-alembic)
10. [Kopie Zapasowe i Przywracanie Bazy (Backup & Restore)](#-kopie-zapasowe-i-przywracanie-bazy-backup--restore)
    - [Wykonywanie backupu](#wykonywanie-backupu)
    - [Harmonogram Cron](#harmonogram-cron)
    - [Przywracanie bazy z backupu](#przywracanie-bazy-z-backupu)
11. [Monitoring i Healthcheck](#-monitoring-i-healthcheck)
12. [Konfiguracja Środowiska (.env Reference)](#-konfiguracja-środowiska-env-reference)
13. [Testy Automatyczne](#-testy-automatyczne)
14. [Struktura Katalogów](#-struktura-katalogów)
15. [Rozwiązywanie Problemów (FAQ & Troubleshooting)](#-rozwiązywanie-problemów-faq--troubleshooting)

---

## 💡 O Projekcie

Simple Issue Tracker to lekka aplikacja webowa typu **Server-Rendered**, która eliminuje złożoność enterprise'owych platform (takich jak Jira czy Redmine), dostarczając zespołowi dokładnie to, co jest potrzebne do efektywnej pracy:
- Błyskawiczne działanie i brak przeładowań stron dzięki technologii **HTMX**.
- Czytelny, elegancki interfejs z obsługą **Dark / Light Mode**.
- Bezpieczną obsługę formatowania **Markdown** w opisach i komentarzach.
- Pełną kontrolę nad danymi, użytkownikami i typami zadań.

---

## 🛠️ Stack Technologiczny

- **Backend**: Python 3.11+ / [FastAPI](https://fastapi.tiangolo.com/) (asynchroniczny, modułowy, wysoka wydajność)
- **Baza danych & ORM**: PostgreSQL 16 / [SQLAlchemy 2.0 Async](https://www.sqlalchemy.org/) (`asyncpg` w produkcji, `aiosqlite` w testach)
- **Migracje schematu**: [Alembic](https://alembic.sqlalchemy.org/)
- **Frontend / Templating**: [Jinja2](https://jinja.palletsprojects.com/) + [HTMX](https://htmx.org/) (interaktywność SPA bez ciężkich frameworków JS)
- **Styling**: Nowoczesny, dedykowany CSS z systemem tokenów projektowych, responsywnością i natywnym motywem ciemnym/jasnym
- **Bezpieczeństwo**: Haszowanie `bcrypt`, podpisane sesje `HttpOnly` unieważniane po zmianie hasła, limit nieudanych logowań, ochrona CSRF, sanitizacja HTML/Markdown przez `bleach` (ochrona przed XSS), bezpieczne serwowanie załączników (`nosniff`, CSP sandbox)
- **Infrastruktura & Proxy**: [Docker Compose](https://docs.docker.com/compose/) + [Caddy 2](https://caddyserver.com/) (automatyczny HTTPS/TLS z Let's Encrypt)

---

## ✨ Główne Funkcjonalności

### 1. Zgłoszenia (Issues)
- Identyfikator w formacie `#123`, tytuł, opis Markdown, typ, status, reporter, opcjonalny assignee, zestaw tagów oraz znaczniki czasu (`created_at`, `updated_at`, `closed_at`).
- Domyślny status nowego zgłoszenia: `OPEN`.
- Proste i czytelne przejścia statusów:
  ```text
  OPEN ↔ IN_PROGRESS ↔ CLOSED
  ```
- Automatyczne rejestrowanie i czyszczenie daty zamknięcia (`closed_at`).
- Opcjonalny **projekt**: można go wybrać przy tworzeniu albo raz później w edycji; po przypisaniu nie da się go zmienić.
- Uprawnienia: edycję (tytuł, opis, typ, tagi) ma **Zgłaszający (Reporter)** i **Administrator**; status może zmieniać także **Przypisany (Assignee)**; osobę przypisaną zmienia tylko Administrator.

### 2. Wielokryterialne Filtrowanie i Wyszukiwanie
- Dynamiczna wyszukiwarka pełnotekstowa (przeszukuje tytuł i opis z debouncingiem w czasie rzeczywistym).
- Domyślnie lista pokazuje tylko zgłoszenia **aktywne** (`OPEN` i `IN_PROGRESS`); zamknięte widać po wybraniu statusu „Wszystkie” lub `CLOSED`.
- Skróty „Przypisane do mnie” i „Zgłoszone przeze mnie”.
- Sortowanie: najnowsze lub ostatnio zmienione.
- Filtrowanie wielowymiarowe:
  - Status (Aktywne, Wszystkie, `OPEN`, `IN_PROGRESS`, `CLOSED`)
  - Projekt (w tym filtr "Bez projektu")
  - Typ zgłoszenia
  - Tag (etykieta)
  - Osoba przypisana (w tym filtr "Nieprzypisany")
  - Zgłaszający
- Wszystkie aktywne filtry działają w oparciu o koniunkcję logiczną (**AND**).
- Szybka paginacja po stronie serwera. Znaki `%` i `_` w wyszukiwarce są traktowane dosłownie.

### 3. Komentarze i Dyskusje
- Chronologiczny wątek komentarzy pod każdym zgłoszeniem.
- Wsparcie dla formatowania tekstu w **Markdown** (nagłówki, listy, pogrubienia, cytaty, fragmenty kodu `pre`/`code`, tabele, linki).
- Dodawanie, edycja i usuwanie komentarzy na żywo (HTMX inline swap) bez przeładowywania całej strony.
- Uprawnienia: Autor może edytować i usuwać własne wypowiedzi; Administrator ma uprawnienia moderacyjne.

### 4. Tagi i Typy Zgłoszeń
- Elastyczne tagi wielokrotnego użytku (`frontend`, `auth`, `backend`, `bug` itd.).
- Konfigurowalne typy zgłoszeń (domyślnie: `Błąd`, `Funkcja`, `Zadanie`).
- Możliwość dezaktywacji typu przez administratora (dezaktywowany typ nie jest dostępny przy tworzeniu nowych zgłoszeń, ale istniejące zadania zachowują swój typ).

### 5. Projekty
- Administrator zarządza projektami w panelu „Projekty”: nazwa (unikalna), opis i lista dozwolonych tagów.
- Zgłoszenie należy do najwyżej jednego projektu. Po przypisaniu projektu nie można go zmienić.
- Zgłoszenie w projekcie może mieć tylko tagi z listy dozwolonych dla projektu (sprawdzane po stronie serwera, formularz podpowiada dozwolone tagi). Zgłoszenia bez projektu przyjmują dowolne tagi.
- Z projektu nie można usunąć tagu, którego używa któreś z jego zgłoszeń.

### 6. Załączniki do Zgłoszeń i Komentarzy (Attachments)
- Dodawanie wielu plików jednocześnie zarówno do nowego zgłoszenia, edytowanego zgłoszenia, jak i do komentarzy.
- Obsługa plików graficznych (PNG, JPEG, GIF, WebP) oraz dokumentów i archiwów (PDF, TXT, LOG, CSV, XLSX, ZIP, TAR, GZ).
- **Automatyczne generowanie miniatur obrazów** z zachowaniem proporcji (Pillow) dla szybkiego ładowania list i dyskusji.
- **Wbudowany lekki modal/lightbox** do powiększania obrazów na pełny ekran bez zewnętrznych bibliotek JS (zamykanie przez kliknięcie w tło, przycisk ✕ lub klawisz `Escape`).
- **Bezpieczeństwo storage'u**:
  - Dostęp do plików wyłącznie przez kontrolowany endpoint `/attachments/{id}/download` oraz `/attachments/{id}/view` z weryfikacją uprawnień w backendzie (brak wystawiania uploadów jako publiczny katalog statyczny).
  - Pliki zapisywane pod bezpiecznymi, losowymi ścieżkami haszowanymi z podziałem na podkatalogi 2-poziomowe (ochrona przed path traversal i ograniczeniami systemów plików).
  - Konfigurowalny limit rozmiaru: `MAX_UPLOAD_SIZE` (domyślnie 10 MB).
  - Blokada niebezpiecznych rozszerzeń wykonywalnych (`.exe`, `.sh`, `.bat`, `.cmd`, `.php`, `.py`, `.js` itd.).
  - Typ pliku jest ustalany po rozszerzeniu (typ podany przez przeglądarkę jest ignorowany). W przeglądarce otwierają się tylko bezpieczne formaty (PNG, JPEG, GIF, WebP, BMP, PDF, tekst); pozostałe, np. SVG i HTML, są zawsze pobierane jako plik.
- **Zarządzanie uprawnieniami**: Autor może usunąć własny załącznik; Administrator ma uprawnienia moderacyjne do wszystkich załączników. Usunięcie rekordu bezpiecznie usuwa plik oryginalny i miniaturę z dysku.

### 7. Panel Administratora i Role
- Role w systemie: `admin` oraz `user`.
- Zarządzanie projektami i typami zgłoszeń.
- Zarządzanie użytkownikami (tworzenie kont, aktywacja/dezaktywacja kont, zmiana uprawnień).
- Reset hasła użytkownika przez administratora (przycisk „Hasło” w panelu użytkowników); hasła mają minimum 12 znaków.
- Użytkownik zmienia własne hasło w profilu; zmiana hasła wylogowuje wszystkie inne sesje.
- Czytelne strony błędów (404, 403, 500) zamiast surowych odpowiedzi JSON.
- **Twarde zabezpieczenie przed przypadkową dezaktywacją lub degradacją ostatniego aktywnego administratora w systemie**.
- Natychmiastowe odcięcie dostępu dla użytkowników oznaczonych jako nieaktywni.

---

## 🏛️ Architektura Systemu

```text
[ Przeglądarka / Klient (HTML5 + CSS + HTMX) ]
                     │  HTTP / HTTPS (Port 80 / 443)
                     ▼
       ┌───────────────────────────┐
       │   Caddy 2 Reverse Proxy   │ ─── Automatyczny HTTPS (Let's Encrypt),
       │ (TLS, Gzip/Zstd, Headers) │     kompresja i ochrona nagłówków
       └─────────────┬─────────────┘
                     │  HTTP (Port 8000 w sieci Docker)
                     ▼
       ┌───────────────────────────┐
       │   FastAPI Application     │ ─── Routing, Jinja2 SSR, HTMX partials,
       │ (Python 3.13 + Uvicorn)   │     RBAC, CSRF, Bleach Markdown Sanitizer
       └─────────────┬─────────────┘
                     │  Asynchroniczny driver SQL (asyncpg)
                     ▼
       ┌───────────────────────────┐
       │   PostgreSQL 16 Database  │ ─── Trwałe przechowywanie danych
       │ (Wolumen: postgres_data)  │     (Tabele: users, issues, comments...)
       └───────────────────────────┘
```

---

## 📦 Wymagania Wstępne

| Środowisko | Wymagane narzędzia |
| :--- | :--- |
| **Lokalne (Development)** | Python 3.11 lub nowszy, `git` (opcjonalnie Docker) |
| **Produkcyjne (VPS)** | Serwer Linux (np. Ubuntu 24.04+, Debian 12), Docker Engine 24+, Docker Compose v2, zarejestrowana domena z rekordem DNS A, wolne porty 80 i 443 **albo** istniejący reverse proxy (patrz [Wdrożenie za istniejącym Caddy](#wdrożenie-za-istniejącym-caddy)) |

---

## 💻 Instalacja i Uruchomienie Lokalne (Development)

### Krok 1: Klonowanie repozytorium

```bash
git clone <URL_REPOZYTORIUM> simple-issue-tracker
cd simple-issue-tracker
```

### Krok 2: Przygotowanie środowiska wirtualnego Python

```bash
# Utworzenie wirtualnego środowiska
python -m venv .venv

# Aktywacja środowiska:
# Na Linux / macOS:
source .venv/bin/activate
# Na Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Na Windows (CMD):
.venv\Scripts\activate.bat
```

### Krok 3: Instalacja zależności

```bash
pip install --upgrade pip
pip install -r requirements-dev.txt   # zależności aplikacji + narzędzia testowe
```

---

### Opcja A: Szybki start z bazą SQLite

Dla natychmiastowego testowania i lokalnego developmentu bez konieczności stawiania serwera PostgreSQL:

1. Utwórz plik `.env`:
   ```bash
   cp .env.example .env
   ```
2. Ustaw w `.env` połączenie na bazę SQLite:
   ```env
   DATABASE_URL=sqlite+aiosqlite:///./issue_tracker.db
   SECRET_KEY=dev-secret-key-super-bezpieczny-klucz-min-32-znaki
   ADMIN_EMAIL=admin@example.com
   ADMIN_PASSWORD=AdminPass123!
   ADMIN_NAME=Administrator
   DOMAIN=localhost
   PORT=8000
   ENVIRONMENT=development
   ```
3. Utwórz schemat bazy (schematem zarządza wyłącznie Alembic):
   ```bash
   alembic upgrade head
   ```
4. Uruchom aplikację:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
5. Otwórz w przeglądarce: [http://localhost:8000](http://localhost:8000).

---

### Opcja B: Start z lokalną bazą PostgreSQL

1. Uruchom PostgreSQL w tle (np. przez Docker):
   ```bash
   docker run -d --name issue-tracker-pg \
     -e POSTGRES_USER=postgres \
     -e POSTGRES_PASSWORD=postgres \
     -e POSTGRES_DB=issue_tracker \
     -p 5432:5432 \
     postgres:16-alpine
   ```
2. Skonfiguruj `.env`:
   ```env
   DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/issue_tracker
   SECRET_KEY=dev-secret-key-super-bezpieczny-klucz-min-32-znaki
   ADMIN_EMAIL=admin@example.com
   ADMIN_PASSWORD=AdminPass123!
   ADMIN_NAME=Administrator
   DOMAIN=localhost
   PORT=8000
   ENVIRONMENT=development
   ```
3. Wykonaj migracje schematu bazy:
   ```bash
   alembic upgrade head
   ```
4. Uruchom serwer developerski:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```

---

## 🚀 Wdrożenie Produkcyjne na VPS (Production Deployment)

Wdrożenie produkcyjne jest w pełni skonteneryzowane i gotowe do uruchomienia na pojedynczym serwerze VPS (np. Hetzner, DigitalOcean, OVH, AWS EC2, Linode).

### Krok 1: Wymagania serwera i konfiguracja DNS

1. Upewnij się, że na Twoim VPS zainstalowany jest Docker i Docker Compose:
   ```bash
   # Sprawdzenie wersji
   docker --version
   docker compose version
   ```
2. W panelu zarządzania Twoją domeną utwórz **Rekord A**:
   - **Nazwa/Host**: `tracker` (lub `@` dla domeny głównej)
   - **Wartość (IP)**: Publiczny adres IPv4 Twojego serwera VPS
   - **Przykład domeny**: `tracker.twojadomena.pl`
3. Upewnij się, że firewall serwera (np. `ufw`) zezwala na ruch na portach 80 (HTTP) i 443 (HTTPS):
   ```bash
   sudo ufw allow 80/tcp
   sudo ufw allow 443/tcp
   sudo ufw reload
   ```

---

### Krok 2: Klonowanie repozytorium na serwer

Zaloguj się na serwer VPS przez SSH:

```bash
ssh user@twoj-vps-ip
git clone <URL_REPOZYTORIUM> /opt/simple-issue-tracker
cd /opt/simple-issue-tracker
```

---

### Krok 3: Konfiguracja zmiennych środowiskowych (.env)

Skopiuj plik przykładowy:

```bash
cp .env.example .env
```

Wyedytuj plik `.env` za pomocą edytora (np. `nano .env`) i uzupełnij go wartościami produkcyjnymi:

```env
# ==============================================================================
# Simple Issue Tracker - Konfiguracja Produkcyjna
# ==============================================================================

# Domena z rekordem A wskazującym na ten serwer (Caddy automatycznie uzyska certyfikat SSL)
DOMAIN=tracker.twojadomena.pl

# Baza Danych PostgreSQL wewnątrz Dockera
POSTGRES_USER=issue_admin
# Tylko litery i cyfry (hasło trafia do adresu URL bazy), np.: openssl rand -hex 24
POSTGRES_PASSWORD=WygenerujWlasneLosoweHaslo0123456789
POSTGRES_DB=issue_tracker_prod
# DATABASE_URL nie jest potrzebny: docker-compose buduje go z powyższych zmiennych.

# Długi, losowy klucz szyfrowania (możesz wygenerować np. poleceniem: openssl rand -hex 32)
SECRET_KEY=<wynik: openssl rand -hex 32>

# Dane pierwszego konta administratora (zostanie założone automatycznie przy 1. starcie)
ADMIN_EMAIL=admin@twojadomena.pl
ADMIN_PASSWORD=BezpieczneHasloAdministratora2026!
ADMIN_NAME=Główny Administrator

# Środowisko: "production" włącza ciasteczka Secure i blokuje start
# z domyślnymi wartościami SECRET_KEY / ADMIN_PASSWORD
ENVIRONMENT=production
PORT=8000

# Opcjonalnie: zdalna kopia backupów przez rclone (np. OVH Object Storage)
# BACKUP_RCLONE_REMOTE=ovh-s3:issue-tracker-backups
```

---

### Krok 4: Uruchomienie wdrożenia (deploy.sh)

W repozytorium znajduje się zautomatyzowany skrypt `deploy.sh`, który:
1. Weryfikuje plik `.env` (musi zawierać `ENVIRONMENT=production` i publiczną `DOMAIN`).
2. Buduje obraz aplikacji (`Dockerfile`).
3. Uruchamia PostgreSQL i czeka, aż będzie gotowy.
4. Robi backup istniejącej bazy (`backup.sh`), a następnie migracje `alembic upgrade head`.
5. Uruchamia aplikację i Caddy, po czym wyświetla wynik `/health`.

Nadaj uprawnienia do wykonania i uruchom skrypt:

```bash
chmod +x deploy.sh
./deploy.sh
```

Alternatywnie możesz wykonać te kroki ręcznie:
```bash
docker compose build app
docker compose up -d --wait postgres
docker compose run --rm app alembic upgrade head
docker compose up -d --wait
```

> [!NOTE]
> Jeśli Twój użytkownik nie należy do grupy `docker`, uruchamiaj skrypty i polecenia `docker` przez `sudo` (np. `sudo ./deploy.sh`).

---

### Krok 5: Weryfikacja działania i certyfikatu SSL

1. Sprawdź status kontenerów:
   ```bash
   docker compose ps
   ```
   Wszystkie usługi (`postgres`, `app` i, jeśli używasz wbudowanego proxy, `caddy`) powinny mieć status `healthy` lub `running`.

2. Sprawdź logi Caddy w celu upewnienia się, że certyfikat Let's Encrypt został poprawnie wystawiony:
   ```bash
   docker compose logs caddy
   ```

3. Otwórz w przeglądarce adres: `https://tracker.twojadomena.pl`.
4. Zaloguj się danymi podanymi w `ADMIN_EMAIL` i `ADMIN_PASSWORD`, a następnie zmień hasło w profilu.

---

### Wdrożenie za istniejącym Caddy

Jeśli na serwerze działa już inny Caddy (np. obsługujący kilka stron) i zajmuje porty 80/443, wbudowany serwis `caddy` trzeba wyłączyć, a aplikację podłączyć do sieci istniejącego proxy. Służy do tego plik `docker-compose.override.yml` poza repozytorium (dopisz go do `.git/info/exclude`, żeby `git pull` działał normalnie):

```yaml
# docker-compose.override.yml (przykład; nazwa sieci zależy od Twojego stacka Caddy)
services:
  caddy:
    profiles: ["disabled"]   # wbudowany Caddy nie jest uruchamiany
  app:
    networks:
      - tracker_net
      - caddy_default
networks:
  caddy_default:
    external: true
```

W Caddyfile istniejącego proxy dodaj blok domeny (najpierw zrób kopię pliku), przenosząc limit i nagłówki z `Caddyfile` w repozytorium:

```caddyfile
tracker.twojadomena.pl {
    request_body {
        max_size 25MB
    }
    reverse_proxy issue_tracker_app:8000
    header {
        # te same nagłówki co w Caddyfile z repozytorium (HSTS, CSP, X-Frame-Options...)
    }
}
```

Następnie przeładuj Caddy bez restartu (pozostałe strony nie mają przerwy), np. `docker exec caddy caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile`. Skrypt `deploy.sh` działa bez zmian: z override nie uruchamia wbudowanego Caddy.

---

## 👑 Automatyczny Seed Pierwszego Administratora

Podczas pierwszego startu aplikacji (zarówno lokalnie, jak i w kontenerze Docker), moduł `app/core/init_db.py` automatycznie:
1. Sprawdza, czy w tabeli `users` istnieje chociaż jeden użytkownik.
2. Jeśli baza jest pusta, zakłada konto administratora na podstawie zmiennych `ADMIN_EMAIL`, `ADMIN_PASSWORD` oraz `ADMIN_NAME` z pliku `.env`.
3. Sprawdza i tworzy domyślne typy zgłoszeń:
   - 🐛 **Błąd**: *Błąd lub nieprawidłowe działanie systemu*
   - ✨ **Funkcja**: *Nowa funkcjonalność lub ulepszenie*
   - 📌 **Zadanie**: *Zadanie techniczne lub organizacyjne*

Dzięki temu system jest gotowy do natychmiastowego użycia bez konieczności ręcznego wykonywania skryptów SQL!

---

## 🗄️ Migracje Bazy Danych (Alembic)

Projekt korzysta z biblioteki **Alembic** do asynchronicznego wersjonowania schematu bazy danych.

### Przydatne polecenia:

- **Wykonanie wszystkich zaległych migracji do najnowszej wersji**:
  ```bash
  # Lokalnie:
  alembic upgrade head

  # W kontenerze produkcyjnym:
  docker compose exec app alembic upgrade head
  ```

- **Wygenerowanie nowej migracji po zmianach w modelach SQLAlchemy**:
  ```bash
  alembic revision --autogenerate -m "Add new field to issue"
  ```

- **Cofnięcie ostatniej migracji (downgrade)**:
  ```bash
  alembic downgrade -1
  ```

- **Sprawdzenie bieżącej wersji schematu**:
  ```bash
  alembic current
  ```

---

## 💾 Kopie Zapasowe i Przywracanie Systemu (Backup & Restore)

> [!IMPORTANT]
> Odtworzenie pełnego stanu systemu wymaga **zarówno bazy danych PostgreSQL, jak i wolumenu z załącznikami (`uploads`)**.

### Wykonywanie backupu

Do tworzenia spójnych kopii zapasowych służy skrypt `backup.sh`. Skrypt wykonuje zrzut `pg_dump` bazy PostgreSQL oraz archiwizuje pliki załączników do archiwum `.tar.gz` w katalogu `backups/`:

```bash
chmod +x backup.sh
./backup.sh
```

Wynikiem działania są dwa spójne pliki kopii zapasowej:
```text
backups/issue_tracker_db_20260826_203000.sql.gz
backups/issue_tracker_uploads_20260826_203000.tar.gz
```
Skrypt automatycznie czyści kopie starsze niż 14 dni (`RETENTION_DAYS`). Pliki mają uprawnienia tylko dla właściciela.

### Kopia poza serwerem (opcjonalnie)

Kopie trzymane tylko na VPS nie chronią przed awarią dysku. Po jednorazowej konfiguracji [rclone](https://rclone.org/) (np. z OVH Object Storage przez S3) ustaw w `.env`:

```env
BACKUP_RCLONE_REMOTE=ovh-s3:issue-tracker-backups
```

Każde uruchomienie `backup.sh` skopiuje wtedy nowe pliki również do tego miejsca.

---

### Harmonogram Cron (Automatyczny codzienny backup)

Aby skonfigurować automatyczny backup codziennie o godzinie 3:00 w nocy na serwerze produkcyjnym, dodaj wpis do tabeli `crontab`:

```bash
crontab -e
```

Dodaj linijkę (jeśli użytkownik nie należy do grupy `docker`, użyj `sudo ./backup.sh`):
```cron
0 3 * * * cd /opt/simple-issue-tracker && ./backup.sh >> /opt/simple-issue-tracker/backups/backup.log 2>&1
```

---

### Przywracanie systemu z backupu

W przypadku awarii, odzyskiwania po katastrofie lub migracji serwera:

```bash
# 1. Przywrócenie bazy PostgreSQL
# (użyj POSTGRES_USER / POSTGRES_DB z pliku .env)
gunzip < backups/issue_tracker_db_YYYYMMDD_HHMMSS.sql.gz | docker compose exec -T postgres psql -U issue_admin -d issue_tracker_prod

# 2. Przywrócenie wolumenu załączników
docker compose run --rm --no-deps -T --entrypoint tar app -xzf - -C /data < backups/issue_tracker_uploads_YYYYMMDD_HHMMSS.tar.gz
```

---

## 🩺 Monitoring i Healthcheck

Aplikacja udostępnia dedykowany endpoint diagnostyczny:

```http
GET /health
```

### Przykładowa odpowiedź:
```json
{
  "status": "ok",
  "database": "connected"
}
```

Jeśli połączenie z bazą danych zostanie przerwane, endpoint zwraca kod statusu `503 Service Unavailable` ze szczegółami problemu. Endpoint ten jest zintegrowany z mechanizmem `healthcheck` Dockera, który automatycznie monitoruje stan kontenera co 10–15 sekund.

---

## ⚙️ Konfiguracja Środowiska (.env Reference)

| Zmienna | Wymagana | Wartość domyślna | Opis |
| :--- | :---: | :--- | :--- |
| `POSTGRES_USER` / `POSTGRES_DB` | **TAK (Docker)** | - | Użytkownik i nazwa bazy w kontenerze PostgreSQL |
| `POSTGRES_PASSWORD` | **TAK (Docker)** | - | Hasło bazy; tylko litery i cyfry (trafia do URL bazy). Bez niego `docker compose` nie wystartuje |
| `DATABASE_URL` | **TAK (bez Dockera)** | `postgresql+asyncpg://...` | Asynchroniczny connection string bazy (PostgreSQL lub SQLite). W Dockerze budowany automatycznie z `POSTGRES_*` |
| `SECRET_KEY` | **TAK** | wartość deweloperska | Klucz do podpisywania sesji i tokenów CSRF (min. 32 znaki). W produkcji aplikacja nie wystartuje z wartością domyślną |
| `ADMIN_EMAIL` | **TAK** | `admin@example.com` | Adres e-mail konta głównego administratora tworzonego przy pierwszym starcie |
| `ADMIN_PASSWORD` | **TAK** | `AdminPassword123!` | Hasło pierwszego administratora (min. 12 znaków; w produkcji nie może być domyślne) |
| `ADMIN_NAME` | NIE | `Administrator` | Nazwa wyświetlana pierwszego administratora |
| `UPLOAD_DIR` | NIE | `data/uploads` | Ścieżka do katalogu przechowywania załączników (w kontenerze: `/data/uploads`) |
| `MAX_UPLOAD_SIZE`| NIE | `10485760` (10 MB) | Maksymalny rozmiar pojedynczego załącznika w bajtach |
| `THUMBNAIL_MAX_SIZE`| NIE | `240` | Maksymalny wymiar miniatury obrazu w pikselach |
| `DOMAIN` | **TAK (prod)**| `localhost` | Nazwa domeny dla serwera Caddy (np. `tracker.twojadomena.pl`) |
| `PORT` | NIE | `8000` | Port nasłuchiwania serwera aplikacji w kontenerze |
| `ENVIRONMENT` | **TAK (prod)** | `development` | `production` włącza ciasteczka `Secure` i sprawdzanie sekretów; `deploy.sh` wymaga tej wartości |
| `BACKUP_RCLONE_REMOTE` | NIE | - | Zdalne miejsce rclone na kopie z `backup.sh` (np. `ovh-s3:issue-tracker-backups`) |
| `SESSION_MAX_AGE`| NIE | `604800` (7 dni) | Czas ważności sesji użytkownika w sekundach |

---

## 🧪 Testy Automatyczne

Repozytorium zawiera kompletny zestaw testów jednostkowych, integracyjnych i bezpieczeństwa opartych na **pytest** i **pytest-asyncio**.

### Uruchomienie wszystkich testów:

```bash
pip install -r requirements-dev.txt
pytest -v
```

### Zakres pokrycia testowego:
1. `tests/test_auth.py` — Logowanie, błędne hasła, blokada kont nieaktywnych, wylogowanie.
2. `tests/test_issues.py` — Tworzenie issue, walidacja pustego tytułu, blokada nieaktywnego typu, pełny cykl życia statusów (`OPEN` -> `IN_PROGRESS` -> `CLOSED` -> `OPEN`), kontrola uprawnień do edycji (Reporter i Admin vs osoby trzecie).
3. `tests/test_filters.py` — Zaawansowane filtry wielokryterialne (koniunkcja `AND`), szukanie tekstowe, paginacja.
4. `tests/test_comments.py` — Dodawanie, edycja i usuwanie komentarzy, uprawnienia autora oraz moderacja administratora.
5. `tests/test_admin.py` — Tworzenie użytkowników, zmiana ról, dezaktywacja kont, ochrona przed dezaktywacją/degradacją ostatniego aktywnego administratora, zarządzanie typami.
6. `tests/test_security.py` — Ochrona przed atakami XSS, sanitizacja tagów `<script>`, `onerror`, atrybutów `javascript:`.
7. `tests/test_security_tokens.py` — Weryfikacja haszowania `bcrypt`, podpisywania ciasteczek sesyjnych i generowania tokenów CSRF.
8. `tests/test_health.py` — Działanie endpointu diagnostycznego `/health`.
9. `tests/test_attachments.py` — Upload do zgłoszeń i komentarzy, limity rozmiaru, miniatury, pobieranie i usuwanie.
10. `tests/test_change_password.py` — Zmiana własnego hasła i jej walidacja.
11. `tests/test_security_hardening.py` — XSS przez załączniki i nazwy plików, open redirect, limit logowań, unieważnianie sesji, blokada domyślnych sekretów w produkcji.
12. `tests/test_csrf_and_permissions.py` — Wymuszanie CSRF, uprawnienia osoby przypisanej, walidacja błędnych danych.
13. `tests/test_quick_wins.py` — Reset hasła przez admina, strony błędów, domyślny widok aktywnych, skróty „Moje”, sortowanie, wyszukiwanie.
14. `tests/test_migrations.py` — Spójność migracji Alembic z modelami.
15. `tests/test_projects.py` — Panel projektów, dozwolone tagi, blokada zmiany projektu, filtr po projekcie.

---

## 📂 Struktura Katalogów

```text
simple-issue-tracker/
├── app/
│   ├── core/                   # Moduły jądra systemu
│   │   ├── config.py           # Konfiguracja zmiennych środowiskowych (Pydantic)
│   │   ├── database.py         # Silnik SQLAlchemy 2.0 Async i sessionmaker
│   │   ├── security.py         # Haszowanie bcrypt, sesje i tokeny CSRF
│   │   ├── rate_limit.py       # Limit nieudanych logowań (w pamięci procesu)
│   │   ├── markdown.py         # Bezpieczny renderer Markdown z odkażaniem bleach
│   │   └── init_db.py          # Auto-seeding konta administratora i typów
│   ├── models/                 # Deklaratywne modele SQLAlchemy
│   │   ├── user.py             # Model User i UserRole (admin, user)
│   │   ├── issue.py            # Model Issue i IssueStatus (OPEN, IN_PROGRESS, CLOSED)
│   │   ├── issue_type.py       # Model IssueType
│   │   ├── project.py          # Model Project i tabela project_tags (dozwolone tagi)
│   │   ├── tag.py              # Model Tag i tabela asocjacyjna issue_tags
│   │   ├── comment.py          # Model Comment
│   │   └── attachment.py       # Model Attachment
│   ├── schemas/                # Schematy walidacji Pydantic
│   ├── services/               # Warstwa czystej logiki biznesowej i uprawnień
│   │   ├── user_service.py     # Obsługa użytkowników i zabezpieczeń admina
│   │   ├── issue_service.py    # Obsługa zgłoszeń, przejść statusów i filtrów
│   │   ├── comment_service.py  # Obsługa wątków komentarzy
│   │   ├── issue_type_service.py # Obsługa typów zgłoszeń
│   │   ├── project_service.py  # Projekty i ich dozwolone tagi
│   │   ├── tag_service.py      # Obsługa etykiet tekstowych
│   │   ├── attachment_service.py # Załączniki i ich uprawnienia
│   │   └── storage_service.py  # Zapis plików, walidacja, miniatury
│   ├── routers/                # Endpointy FastAPI (prezentacja SSR + HTMX)
│   │   ├── auth.py             # Logowanie, wylogowanie, zmiana hasła
│   │   ├── issues.py           # Lista, szczegóły, tworzenie, edycja i statusy
│   │   ├── comments.py         # Dynamiczne akcje na komentarzach (HTMX)
│   │   ├── attachments.py      # Pobieranie, podgląd i usuwanie załączników
│   │   ├── admin_users.py      # Panel zarządzania użytkownikami i reset haseł
│   │   ├── admin_types.py      # Panel zarządzania typami zgłoszeń
│   │   ├── admin_projects.py   # Panel zarządzania projektami
│   │   └── health.py           # Diagnostyka /health
│   ├── templates/              # Szablony HTML Jinja2
│   │   ├── base.html           # Główny layout, pasek nawigacji, motyw i HTMX
│   │   ├── error.html          # Strona błędu (404, 403, 500)
│   │   ├── auth/               # Logowanie i zmiana hasła
│   │   ├── issues/             # Widoki zgłoszeń (lista, szczegóły, edycja, komentarze)
│   │   └── admin/              # Widoki panelu administracyjnego
│   ├── static/                 # Zasoby statyczne
│   │   ├── css/style.css       # Nowoczesny arkusz stylów CSS (RWD, Dark Mode)
│   │   └── js/htmx.min.js      # Biblioteka HTMX
│   └── main.py                 # Punkt wejścia aplikacji FastAPI
├── alembic/                    # Wersjonowanie migracji bazy danych
│   ├── versions/               # Pliki migracji schematu
│   └── env.py                  # Konfiguracja środowiska Alembic
├── tests/                      # Zestaw testów automatycznych pytest
├── docs/                       # Stan i plan projektu, opis realizacji
├── Dockerfile                  # Obraz produkcyjny (użytkownik bez roota)
├── .dockerignore               # Wyklucza .env, dane i testy z obrazu
├── docker-compose.yml          # Konfiguracja kontenerów App, PostgreSQL i Caddy
├── Caddyfile                   # Konfiguracja reverse proxy i certyfikatów SSL
├── deploy.sh                   # Skrypt automatycznego wdrożenia na VPS
├── backup.sh                   # Kopie zapasowe bazy i załączników (opcjonalnie rclone)
├── .env.example                # Wzorzec konfiguracji środowiskowej
├── pytest.ini                  # Konfiguracja pytest
├── requirements.txt            # Zależności aplikacji (przypięte wersje)
├── requirements-dev.txt        # Zależności do testów
├── README.md                   # Niniejsza dokumentacja
└── ARCHITECTURE.md             # Dokumentacja architektoniczna
```

---

## ❓ Rozwiązywanie Problemów (FAQ & Troubleshooting)

### 1. Caddy nie wystawia certyfikatu SSL (błąd HTTPS)
- **Przyczyna**: Rekord DNS A Twojej domeny nie wskazuje jeszcze na publiczny adres IP serwera lub porty 80/443 są zablokowane na firewallu.
- **Rozwiązanie**:
  1. Sprawdź propagację DNS: `nslookup tracker.twojadomena.pl`.
  2. Sprawdź status firewalla: `sudo ufw status`.
  3. Sprawdź szczegółowe logi Caddy: `docker compose logs caddy`.

### 2. Błąd połączenia z bazą danych po uruchomieniu Docker Compose
- **Przyczyna**: Kontener aplikacji wystartował zanim baza PostgreSQL zakończyła inicjalizację.
- **Rozwiązanie**: Plik `docker-compose.yml` zawiera konfigurację `depends_on: postgres: condition: service_healthy`. Jeśli mimo to wystąpi błąd, zrestartuj aplikację poleceniem:
  ```bash
  docker compose restart app
  ```

### 3. Jak zresetować hasło użytkownika lub administratora?
Hasło dowolnego użytkownika ustawisz w panelu **Użytkownicy → Hasło** (potrzebne konto administratora). Jeśli nie masz dostępu do żadnego konta administratora, uruchom skrypt w kontenerze aplikacji (hasło min. 12 znaków; stare sesje tego konta przestaną działać):
```bash
docker compose exec app python -c "
import asyncio
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.services.user_service import UserService

async def reset():
    async with AsyncSessionLocal() as db:
        user = await UserService.get_by_email(db, 'admin@twojadomena.pl')
        if user:
            user.password_hash = hash_password('NoweBardzoTrudneHaslo123!')
            await db.commit()
            print('Hasło zostało pomyślnie zresetowane!')
        else:
            print('Nie znaleziono użytkownika!')

asyncio.run(reset())
"
```

### 4. Jak zaktualizować aplikację na serwerze do nowszej wersji?
Wystarczy pobrać najnowszy kod z repozytorium i uruchomić skrypt `deploy.sh`:
```bash
cd /opt/simple-issue-tracker
git pull origin main
./deploy.sh        # lub: sudo ./deploy.sh
```
Skrypt przed migracją sam wykonuje backup bazy. Po aktualizacji, która zmienia sposób podpisywania sesji, użytkownicy mogą musieć zalogować się ponownie.

### 5. „Zbyt wiele nieudanych prób logowania”
Po 5 błędnych hasłach w ciągu 15 minut logowanie na dane konto z danego adresu IP jest blokowane na kwadrans. Licznik jest w pamięci aplikacji, więc zeruje go też restart: `docker compose restart app`.

---

## 📄 Licencja

Projekt udostępniany na licencji **MIT**. Możesz go swobodnie używać, modyfikować i wdrażać zarówno w projektach prywatnych, jak i komercyjnych.
