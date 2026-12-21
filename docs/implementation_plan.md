# Stan i plan: Simple Issue Tracker

Ostatnia aktualizacja: 2026-12-21. Poprzednia wersja (plan budowy od zera) jest w historii gita.

## 1. Cel i zakres

Prosty tracker zgłoszeń dla jednej osoby i kilku współpracowników, jedna instancja na VPS (OVH),
jeden zespół. Zgłoszenia można grupować w proste projekty (nazwa, opis, dozwolone tagi). Każda nowa funkcja musi mieć konkretny powód wynikający
z codziennego używania; w razie wątpliwości nie robimy jej (KISS/YAGNI).

## 2. Zrobione

| Obszar | Co działa | Testy |
| --- | --- | --- |
| Logowanie i sesje | bcrypt, podpisane ciasteczko HttpOnly/Secure, limit 5 nieudanych prób na 15 min, zmiana hasła unieważnia inne sesje, bezpieczny parametr `next` | `test_auth.py`, `test_change_password.py`, `test_security_hardening.py` |
| CSRF | token powiązany z sesją, w formularzach i nagłówku HTMX, sprawdzany także w testach | `test_csrf_and_permissions.py` |
| Zgłoszenia | tworzenie, edycja, statusy `OPEN`/`IN_PROGRESS`/`CLOSED` z `closed_at`, tagi, przypisanie, filtry AND, paginacja | `test_issues.py`, `test_filters.py` |
| Uprawnienia | role `ADMIN` i `USER`; edycja: zgłaszający i admin; status: także osoba przypisana; przypisywanie: admin; ochrona ostatniego admina | `test_issues.py`, `test_admin.py`, `test_csrf_and_permissions.py` |
| Komentarze | Markdown (sanityzowany), edycja i usuwanie przez autora, moderacja przez admina | `test_comments.py`, `test_security.py` |
| Załączniki | do zgłoszeń i komentarzy, limit 10 MB, miniatury WebP, typ ustalany po rozszerzeniu, podgląd inline tylko dla bezpiecznych formatów, nagłówki `nosniff` + CSP sandbox | `test_attachments.py`, `test_security_hardening.py` |
| Projekty | panel admina (nazwa, opis, dozwolone tagi), najwyżej jeden projekt na zgłoszenie i bez zmiany po przypisaniu, tagi sprawdzane względem projektu, filtr listy | `test_projects.py` |
| Administracja | użytkownicy (tworzenie, role, aktywacja), typy zgłoszeń | `test_admin.py` |
| Wdrożenie | Docker (użytkownik bez roota, przypięte zależności), Caddy z HTTPS, HSTS, CSP i limitem 25 MB, `deploy.sh` z backupem przed migracją, `backup.sh` z opcjonalną kopią przez rclone | sprawdzone ręcznie lokalnie |

## 3. Do zrobienia teraz

1. **Szybkie ulepszenia wybrane przez właściciela** (lista w raporcie z audytu): każde bez nowych zależności i migracji.
2. **Wdrożenie na VPS OVH**: DNS, firewall (22/80/443), `.env` produkcyjny, `./deploy.sh`, cron z `backup.sh`,
   jednorazowy test przywracania z backupu na serwerze.

## 4. Świadomie pomijamy

| Funkcja | Dlaczego nie teraz | Kiedy wrócić |
| --- | --- | --- |
| Uprawnienia per projekt, archiwizacja i usuwanie projektów | Kilka osób widzi wszystko; projekt to tylko grupa zgłoszeń z listą tagów | Gdy pojawi się drugi, niezależny zespół |
| Tablica Kanban, sprinty | Trzy statusy i filtry wystarczają przy kilku osobach | Gdy aktywnych zgłoszeń regularnie jest więcej niż ok. 50 |
| Powiadomienia e-mail | Wymaga SMTP, szablonów i kolejki | Gdy ktoś realnie przegapia przypisania |
| Publiczna rejestracja | Konta zakłada administrator | Nigdy dla tego zastosowania |
| Publiczne REST API | Brak zewnętrznych klientów | Gdy pojawi się integracja (np. CI) |
| Przechowywanie plików w S3 | Wolumen Dockera + backup wystarcza | Gdy załączniki przekroczą ok. 10 GB |
| Wiele procesów / Redis | Jeden proces Uvicorn obsłuży kilku użytkowników; limiter logowania jest w pamięci | Gdy zabraknie wydajności jednego procesu |

## 5. Definicja gotowości do wdrożenia

- [x] Wszystkie testy przechodzą (`pytest`), w tym CSRF i testy bezpieczeństwa.
- [x] Obraz buduje się i startuje; `/health` zwraca `ok` przez Caddy.
- [x] Backup i przywracanie bazy oraz załączników działają (sprawdzone lokalnie).
- [ ] To samo sprawdzone na serwerze produkcyjnym, HTTPS z certyfikatem Let's Encrypt.
- [ ] Backup w cronie i kopia poza serwerem (rclone) skonfigurowane.
