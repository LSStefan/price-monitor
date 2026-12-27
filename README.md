# price-monitor

[![CI](https://github.com/LSStefan/price-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/LSStefan/price-monitor/actions/workflows/ci.yml)

Urmărește prețul produselor din magazine online, păstrează istoricul și trimite un email când prețul ajunge la ținta aleasă. Poate rula singur, zilnic, pe Linux sau în Docker.

**Tehnologii:** Python, SQLAlchemy, SQLite / PostgreSQL, BeautifulSoup, pytest, Docker, systemd, GitHub Actions

## Ce face

- Citește prețul din pagina produsului, fără browser.
- Trimite alerta o singură dată, când prețul ajunge la țintă. Dacă emailul nu pleacă, reîncearcă la verificarea următoare.
- Reia automat cererile când magazinul are o eroare temporară.
- Continuă cu celelalte produse când un link dă eroare și anunță pe email după 3 eșecuri la rând.
- Scrie în loguri fiecare verificare.

Magazin suportat acum: **Dedeman**.

## Configurare

Ai nevoie de Git și Python 3.14. Comenzile sunt pentru Linux sau WSL.

```bash
git clone https://github.com/LSStefan/price-monitor.git
cd price-monitor
python3 -m venv venv
venv/bin/pip install -r requirements.txt
cp .env.example .env
```

Completează în `.env` datele de email. Fără ele programul merge, dar nu trimite alerte.

## Rulare

| Comandă | Ce face |
|---|---|
| `venv/bin/python main.py` | meniul: adaugi, ștergi și vezi produse |
| `venv/bin/python main.py verifica` | verifică prețurile o singură dată |
| `venv/bin/python main.py porneste` | verifică la fiecare 24 de ore (`CHECK_INTERVAL_HOURS`) |

### Zilnic, cu systemd

Fișierele din `deploy/` presupun că proiectul este în `~/proiecte/price-monitor`. Dacă este în altă parte, schimbă calea în `price-monitor.service`.

```bash
mkdir -p ~/.config/systemd/user
cp deploy/price-monitor.* ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now price-monitor.timer
```

Logurile se văd cu `journalctl --user -u price-monitor`. Oprirea se face cu `systemctl --user disable --now price-monitor.timer`.

### Cu Docker și PostgreSQL

Completează `POSTGRES_PASSWORD` în `.env`, apoi:

```bash
docker compose up -d --build
docker compose run --rm monitor python main.py meniu   # adaugi produse
docker compose logs -f monitor                         # vezi verificările
docker compose down                                    # oprești; datele rămân
```

## Teste

```bash
venv/bin/pip install -r requirements-dev.txt
venv/bin/python -m pytest
```

Testele folosesc pagini salvate local, deci nu depind de internet și nu trimit emailuri. GitHub Actions le rulează cu SQLite și PostgreSQL și pornește aplicația în Docker.

## Structură

| Fișier | Rol |
|---|---|
| `main.py` | meniul și comenzile |
| `monitor.py` | verificarea prețurilor și decizia de a trimite alerte |
| `notifier.py` | trimiterea emailurilor |
| `scraper.py` | descărcarea paginilor |
| `stores/` | citirea prețului pentru fiecare magazin |
| `database.py` | tabelele: produse, linkuri, istoric, alerte, erori |

Pentru un magazin nou: adaugă în `stores/` un fișier cu funcția `get_price(html)`, o linie în `STORES` și un test cu o pagină salvată. Verifică înainte că termenii magazinului și `robots.txt` permit citirea automată.

## Limite

- Programul este pentru uz personal, cu o verificare pe zi și pauză între cereri.
- Dacă magazinul schimbă structura paginii, funcția lui `get_price` trebuie actualizată.
