# SteamGifts Automata Nevező Bot (Auto-Enter Bot)

Ez egy könnyűsúlyú, intelligens automatizált bot a [SteamGifts](https://www.steamgifts.com/) oldalhoz, amely periodikusan ellenőrzi a fiókod pontszámát és automatikusan benevez a nyereményjátékokra, amennyiben van elegendő pontod.

---

## Főbb funkciók

- **Automatikus pontkezelés**: Folyamatosan figyeli a pontjaid számát (`P`), és csak akkor nevez, ha van elég fedezet.
- **Minimális ponttartalék (`MIN_POINTS_RESERVE`)**: Megadhatsz egy értéket (pl. 100 pont), ami alá a bot soha nem csökkenti az egyenlegedet.
- **Kívánságlista prioritás**: Előre veszi a Steam kívánságlistádon lévő játékokat, vagy beállítható, hogy *kizárólag* azokra nevezzen be (`WISHLIST_ONLY=true`).
- **Maximális pontköltség korlát**: Megszabhatod, hogy egyetlen játékra legfeljebb hány pontot költhet (pl. max 50P).
- **Intelligens szűrés**:
  - Szintkövetelmény ellenőrzése (nem próbál meg nevezni olyan játékokra, amelyek a fiókod szintje felett vannak).
  - Már benevezett játékok automatikus kihagyása.
  - Minimális példányszám szűrés (`MIN_COPIES`).
  - Tiltólistás kulcsszavak kiszűrése (pl. DLC-k, hangsávok, béta kulcsok, VR).
- **Fiókvédelem & Rate Limiting**: Véletlenszerű várakozási idő (alapértelmezetten 3–8 másodperc) a nevezések között, hogy emberi viselkedést mintázzon.
- **Szimulációs mód (`DRY_RUN`)**: Kipróbálhatod pontok levonása nélkül is a működést.
- **Docker & Docker Compose támogatás**: Egyszerűen futtatható háttérfolyamatként konténerben.

---

## 1. Lépés: A `PHPSESSID` süti megszerzése

A bot a webes munkameneteden keresztül éri el a SteamGifts fiókodat. Ehhez a bejelentkezett munkamenet sütire (`PHPSESSID`) van szükség:

1. Nyisd meg a böngésződet és jelentkezz be a [https://www.steamgifts.com](https://www.steamgifts.com) oldalon.
2. Nyomd meg az **F12** gombot (Fejlesztői eszközök / Developer Tools).
3. Navigálj a megfelelő fülre:
   - **Google Chrome / Brave / Edge**: `Application` (Alkalmazás) -> bal oldalt `Storage` -> `Cookies` (Sütik) -> `https://www.steamgifts.com`
   - **Mozilla Firefox**: `Storage` (Tároló) -> bal oldalt `Cookies` (Sütik) -> `https://www.steamgifts.com`
4. Keresd meg a **`PHPSESSID`** nevű bejegyzést.
5. Kattints duplán az értékére (Value) és másold ki (egy hosszú betűkből és számokból álló karaktersorozat).

> [!WARNING]
> **Biztonsági figyelmeztetés**: A `PHPSESSID` sütit kezeld jelszóként! Soha ne oszd meg másokkal és ne töltsd fel nyilvános Git repository-ba!

---

## 2. Lépés: Konfiguráció (`.env`)

Másold le a mellékelt `.env.example` fájlt `.env` néven:

```bash
cp .env.example .env
```

Nyisd meg a `.env` fájlt egy tetszőleges szövegszerkesztővel (pl. `nano .env`), és másold be a `COOKIE_PHPSESSID` értékét:

```env
COOKIE_PHPSESSID=itt_a_kimásolt_phpsessid_érték
```

### Konfigurációs lehetőségek részletesen:

| Változó | Alapértelmezett | Leírás |
| :--- | :--- | :--- |
| `COOKIE_PHPSESSID` | *(kötelező)* | A SteamGifts munkamenet-azonosító sütid. |
| `CHECK_INTERVAL_MINUTES` | `30` | Milyen gyakran induljon el az ellenőrzés (percekben). |
| `MIN_POINTS_RESERVE` | `0` | Minimális pont, amit a bot sosem költ el (biztonsági tartalék). |
| `MAX_GIVEAWAY_COST` | `50` | Maximális pont, amit egy játékra hajlandó költeni. |
| `PRIORITIZE_WISHLIST` | `true` | Először a kívánságlistás játékokat vizsgálja át és azokra nevez be. |
| `WISHLIST_ONLY` | `false` | Ha `true`, CSAK kívánságlistán szereplő játékokra nevez be. |
| `MIN_COPIES` | `1` | Csak legalább ennyi példányos játékokra nevez be. |
| `MAX_PAGES` | `3` | Hány oldalt fésüljön át az általános listából ciklusokként. |
| `ENTRY_DELAY_MIN` | `3.0` | Két nevezés közötti minimális szünet másodpercben. |
| `ENTRY_DELAY_MAX` | `8.0` | Két nevezés közötti maximális szünet másodpercben. |
| `BLACKLIST_KEYWORDS` | `dlc,soundtrack...` | Vesszővel elválasztott tiltólistás szavak. |
| `DRY_RUN` | `false` | Ha `true`, csak szimulálja a nevezéseket, nem költ pontot. |
| `LOG_LEVEL` | `INFO` | Részletesség: `INFO` vagy `DEBUG`. |

---

## 3. Futtatás

### A) Futtatás Docker Compose-zal (Ajánlott)

Ha szeretnéd a háttérben, automatikus újraindulással futtatni a botot:

```bash
# Konténer felépítése és indítása a háttérben
docker compose up -d --build

# Napló (logok) megtekintése élőben
docker compose logs -f

# Leállítás
docker compose down
```

---

### B) Futtatás natívan (Python virtuális környezettel)

```bash
# 1. Virtuális környezet létrehozása
python3 -m venv venv

# 2. Virtuális környezet aktiválása
source venv/bin/activate

# 3. Függőségek telepítése
pip install -r requirements.txt

# 4. Bot indítása
python main.py
```

Leállításhoz nyomj `Ctrl + C` billentyűkombinációt a terminálban.

---

## Példa futási napló

```text
2026-09-22 06:45:00 [INFO] ============================================================
2026-09-22 06:45:00 [INFO] Új ellenőrzési ciklus kezdődik...
2026-09-22 06:45:01 [INFO] Bejelentkezve: Felhasznalo | Szint: 3.5 | Egyenleg: 340P | Biztonsági tartalék: 0P
2026-09-22 06:45:01 [INFO] Kívánságlistás játékok keresése...
2026-09-22 06:45:02 [INFO] Talált kívánságlistás játékok: 2 db
2026-09-22 06:45:02 [INFO] Általános játékok felderítése (3 oldal átvizsgálása)...
2026-09-22 06:45:05 [INFO] Összesen átvizsgálásra váró giveaway: 48 db
2026-09-22 06:45:05 [INFO] Nevezés: Cyberpunk 2077 (60P)...
2026-09-22 06:45:06 [INFO]   [+] SIKERES nevezés! Új egyenleg: 280P
2026-09-22 06:45:11 [INFO] Nevezés: Hades II (30P)...
2026-09-22 06:45:12 [INFO]   [+] SIKERES nevezés! Új egyenleg: 250P
2026-09-22 06:45:17 [INFO] Ciklus befejezve. Új nevezések: 2 db | Fennmaradó pontok: 250P
2026-09-22 06:45:17 [INFO] ============================================================
2026-09-22 06:45:17 [INFO] Következő ellenőrzés 30 perc múlva. Várakozás...
```
