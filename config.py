import os
from dataclasses import dataclass, field
from typing import List
from dotenv import load_dotenv

# Load variables from .env file if present
load_dotenv()


def str_to_bool(val: str, default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in ("true", "1", "yes", "y", "t")


@dataclass
class BotConfig:
    phpsessid: str = field(default_factory=lambda: os.getenv("COOKIE_PHPSESSID", "").strip())
    check_interval_minutes: int = field(
        default_factory=lambda: int(os.getenv("CHECK_INTERVAL_MINUTES", "30"))
    )
    min_points_reserve: int = field(
        default_factory=lambda: int(os.getenv("MIN_POINTS_RESERVE", "0"))
    )
    max_giveaway_cost: int = field(
        default_factory=lambda: int(os.getenv("MAX_GIVEAWAY_COST", "50"))
    )
    prioritize_wishlist: bool = field(
        default_factory=lambda: str_to_bool(os.getenv("PRIORITIZE_WISHLIST", "true"), True)
    )
    wishlist_only: bool = field(
        default_factory=lambda: str_to_bool(os.getenv("WISHLIST_ONLY", "false"), False)
    )
    min_copies: int = field(
        default_factory=lambda: int(os.getenv("MIN_COPIES", "1"))
    )
    max_pages: int = field(
        default_factory=lambda: int(os.getenv("MAX_PAGES", "3"))
    )
    entry_delay_min: float = field(
        default_factory=lambda: float(os.getenv("ENTRY_DELAY_MIN", "3.0"))
    )
    entry_delay_max: float = field(
        default_factory=lambda: float(os.getenv("ENTRY_DELAY_MAX", "8.0"))
    )
    blacklist_keywords: List[str] = field(
        default_factory=lambda: [
            k.strip().lower()
            for k in os.getenv("BLACKLIST_KEYWORDS", "dlc,soundtrack,beta,vr,pack,server").split(",")
            if k.strip()
        ]
    )
    dry_run: bool = field(
        default_factory=lambda: str_to_bool(os.getenv("DRY_RUN", "false"), False)
    )
    log_level: str = field(
        default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper()
    )

    def validate(self) -> None:
        if not self.phpsessid:
            raise ValueError(
                "A COOKIE_PHPSESSID nincs beállítva! Kérlek add meg a .env fájlban "
                "vagy a környezeti változók között."
            )
        if self.entry_delay_min < 1.0:
            self.entry_delay_min = 1.0
        if self.entry_delay_max < self.entry_delay_min:
            self.entry_delay_max = self.entry_delay_min + 2.0
