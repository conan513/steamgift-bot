import sys
import time
import random
import signal
import logging
from threading import Event
from config import BotConfig
from steamgifts import SteamGiftsClient, SteamGiftsAuthError, Giveaway

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("SteamGiftsBot")

stop_event = Event()


def signal_handler(signum, frame):
    logger.info("Leállítási jelzés érkezett. A bot leáll...")
    stop_event.set()


def is_blacklisted(title: str, blacklist_keywords: list) -> bool:
    title_lower = title.lower()
    for word in blacklist_keywords:
        if word in title_lower:
            return True
    return False


def run_cycle(client: SteamGiftsClient, config: BotConfig) -> None:
    logger.info("=" * 60)
    logger.info("Új ellenőrzési ciklus kezdődik...")

    try:
        profile = client.fetch_user_profile()
    except SteamGiftsAuthError as e:
        logger.error(f"Hitelesítési hiba: {e}")
        return
    except Exception as e:
        logger.error(f"Hiba a profil lekérése során: {e}")
        return

    logger.info(
        f"Bejelentkezve: {profile.username} | "
        f"Szint: {profile.level} | "
        f"Egyenleg: {profile.points}P | "
        f"Biztonsági tartalék: {config.min_points_reserve}P"
    )

    available_points = profile.points
    spendable_points = available_points - config.min_points_reserve

    if spendable_points <= 0:
        logger.info(
            f"Nincs elkölthető pont (Jelenlegi: {available_points}P, Tartalék: {config.min_points_reserve}P). "
            f"Várakozás a következő ciklusra..."
        )
        return

    discovered_giveaways: list[Giveaway] = []
    seen_codes = set()

    # 1. Wishlist giveaways (if enabled)
    if config.prioritize_wishlist or config.wishlist_only:
        logger.info("Kívánságlistás játékok keresése...")
        try:
            wishlist_items = client.fetch_giveaways(search_type="wishlist", page=1)
            for g in wishlist_items:
                if g.code not in seen_codes:
                    seen_codes.add(g.code)
                    discovered_giveaways.append(g)
            logger.info(f"Talált kívánságlistás játékok: {len(wishlist_items)} db")
        except Exception as e:
            logger.warning(f"Hiba a kívánságlista lekérésekor: {e}")

    # 2. General giveaways (if not wishlist_only)
    if not config.wishlist_only:
        logger.info(f"Általános játékok felderítése ({config.max_pages} oldal átvizsgálása)...")
        for page in range(1, config.max_pages + 1):
            if stop_event.is_set():
                break
            try:
                page_items = client.fetch_giveaways(search_type="all", page=page)
                for g in page_items:
                    if g.code not in seen_codes:
                        seen_codes.add(g.code)
                        discovered_giveaways.append(g)
            except Exception as e:
                logger.warning(f"Hiba a {page}. oldal lekérésekor: {e}")
                break

    logger.info(f"Összesen átvizsgálásra váró giveaway: {len(discovered_giveaways)} db")

    entered_count = 0
    current_points = profile.points

    for g in discovered_giveaways:
        if stop_event.is_set():
            logger.info("Leállítás folyamatban, ciklus megszakítva.")
            break

        # Check if already entered
        if g.is_entered:
            logger.debug(f"[KIHAGYVA] Már be van nevezve: {g.title}")
            continue

        # Check level requirements
        if g.level > profile.level:
            logger.debug(f"[KIHAGYVA] Magasabb szint szükséges ({g.level} > {profile.level}): {g.title}")
            continue

        # Check minimum copies
        if g.copies < config.min_copies:
            logger.debug(f"[KIHAGYVA] Túl kevés példány ({g.copies} < {config.min_copies}): {g.title}")
            continue

        # Check max cost limit
        if g.points > config.max_giveaway_cost:
            logger.debug(f"[KIHAGYVA] Túl drága ({g.points}P > {config.max_giveaway_cost}P limit): {g.title}")
            continue

        # Check blacklist keywords
        if is_blacklisted(g.title, config.blacklist_keywords):
            logger.debug(f"[KIHAGYVA] Tiltólistás kulcsszó a címben: {g.title}")
            continue

        # Check if enough points available considering reserve
        if g.points > (current_points - config.min_points_reserve):
            logger.debug(
                f"[KIHAGYVA] Nincs elég pont ({g.points}P szükséges, "
                f"elkölthető: {current_points - config.min_points_reserve}P): {g.title}"
            )
            continue

        # Attempt entry
        if config.dry_run:
            logger.info(
                f"[SZIMULÁCIÓ] Nevezés: {g.title} ({g.points}P) | "
                f"Példány: {g.copies} | Szint: {g.level}"
            )
            current_points -= g.points
            entered_count += 1
        else:
            logger.info(f"Nevezés: {g.title} ({g.points}P)...")
            success, new_points, message = client.enter_giveaway(g.code)
            if success:
                entered_count += 1
                if new_points is not None:
                    current_points = new_points
                else:
                    current_points -= g.points

                logger.info(
                    f"  [+] SIKERES nevezés! Új egyenleg: {current_points}P"
                )

                # Check if we should stop due to reserve
                if (current_points - config.min_points_reserve) <= 0:
                    logger.info(
                        f"Elértük a minimális ponttartalékot ({config.min_points_reserve}P). "
                        f"Ebben a ciklusban nincs több nevezés."
                    )
                    break

                # Sleep random delay to mimic human behavior
                delay = random.uniform(config.entry_delay_min, config.entry_delay_max)
                logger.debug(f"Várakozás a következő nevezés előtt: {delay:.1f} mp...")
                if stop_event.wait(delay):
                    break
            else:
                logger.warning(f"  [-] Sikertelen nevezés ({g.title}): {message}")

    logger.info(
        f"Ciklus befejezve. Új nevezések: {entered_count} db | "
        f"Fennmaradó pontok: {current_points}P"
    )
    logger.info("=" * 60)


def main():
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    config = BotConfig()

    # Apply configured log level
    log_level = getattr(logging, config.log_level, logging.INFO)
    logger.setLevel(log_level)

    try:
        config.validate()
    except ValueError as e:
        logger.error(str(e))
        logger.info(
            "Tipp: Másold le a '.env.example' fájlt '.env' néven, "
            "és állítsd be a COOKIE_PHPSESSID változót a saját fiókod sütijével!"
        )
        sys.exit(1)

    logger.info("=" * 60)
    logger.info("SteamGifts Automata Nevező Bot elindult!")
    logger.info(f"Ellenőrzési intervallum: {config.check_interval_minutes} perc")
    logger.info(f"Ponttartalék: {config.min_points_reserve}P | Max költség/játék: {config.max_giveaway_cost}P")
    logger.info(f"Kívánságlista előnyben: {config.prioritize_wishlist} | Csak kívánságlista: {config.wishlist_only}")
    logger.info(f"Szimulációs mód (DRY_RUN): {config.dry_run}")
    logger.info("=" * 60)

    client = SteamGiftsClient(config.phpsessid)

    while not stop_event.is_set():
        run_cycle(client, config)

        if stop_event.is_set():
            break

        wait_seconds = config.check_interval_minutes * 60
        logger.info(
            f"Következő ellenőrzés {config.check_interval_minutes} perc múlva. "
            f"Várakozás..."
        )
        if stop_event.wait(wait_seconds):
            break

    logger.info("A SteamGifts Bot leállt. Viszlát!")


if __name__ == "__main__":
    main()
