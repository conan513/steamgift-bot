import re
import logging
import time
from dataclasses import dataclass
from typing import List, Optional, Tuple
import requests
from bs4 import BeautifulSoup

logger = logging.getLogger("SteamGiftsBot")

BASE_URL = "https://www.steamgifts.com"


class SteamGiftsAuthError(Exception):
    """Raised when authentication fails (invalid or expired PHPSESSID)."""
    pass


@dataclass
class UserProfile:
    username: str
    points: int
    level: float
    xsrf_token: str


@dataclass
class Giveaway:
    code: str
    title: str
    points: int
    copies: int
    level: int
    is_entered: bool
    is_pinned: bool
    url: str


class SteamGiftsClient:
    def __init__(self, phpsessid: str, timeout: int = 15):
        self.phpsessid = phpsessid.strip()
        self.timeout = timeout
        self.session = requests.Session()
        self.session.cookies.set("PHPSESSID", self.phpsessid, domain="www.steamgifts.com")
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;"
                "q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8"
            ),
            "Accept-Language": "en-US,en;q=0.9,hu;q=0.8",
            "Connection": "keep-alive",
            "Sec-Ch-Ua": '"Chromium";v="124", "Google Chrome";v="124"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-User": "?1",
        })
        self.current_user: Optional[UserProfile] = None

    def fetch_user_profile(self) -> UserProfile:
        """
        Fetches the main page to verify authentication, retrieve username,
        available points, contributor level, and the active xsrf_token.
        """
        logger.debug("Profil és pontszám adatok lekérése a SteamGiftsről...")
        response = self.session.get(f"{BASE_URL}/", timeout=self.timeout)

        if response.status_code != 200:
            raise requests.HTTPError(
                f"Sikertelen kérés (HTTP {response.status_code}) a SteamGifts főoldalára."
            )

        soup = BeautifulSoup(response.text, "html.parser")

        # Check if user is logged in
        nav_user = soup.find("a", class_="nav__avatar-outer-wrap")
        if not nav_user:
            # Look for login button to confirm not authenticated
            login_btn = soup.find("a", href=re.compile(r"login", re.I))
            if login_btn or "Sign in through STEAM" in response.text:
                raise SteamGiftsAuthError(
                    "A megadott PHPSESSID érvénytelen vagy a munkamenet lejárt! "
                    "Kérlek jelentkezz be a böngésződben, és másold be az új PHPSESSID sütit."
                )
            raise SteamGiftsAuthError(
                "Nem sikerült beazonosítani a bejelentkezett felhasználót. "
                "Ellenőrizd a PHPSESSID sütit vagy az internetkapcsolatot."
            )

        # Extract username
        username = "Unknown"
        user_href = nav_user.get("href", "")
        match_user = re.search(r"/user/([^/]+)", user_href)
        if match_user:
            username = match_user.group(1)

        # Extract points
        nav_points = soup.find("span", class_="nav__points")
        if not nav_points:
            nav_points = soup.find(class_=re.compile(r"nav__points"))
        
        points = 0
        if nav_points:
            p_match = re.search(r"(\d+)", nav_points.get_text())
            if p_match:
                points = int(p_match.group(1))

        # Extract contributor level
        level = 0.0
        # Check span/div with title or text containing "Level"
        level_elem = soup.find(attrs={"title": re.compile(r"Contributor Level", re.I)})
        if level_elem:
            lvl_match = re.search(r"Level\s+(\d+(?:\.\d+)?)", level_elem.get_text() + " " + level_elem.get("title", ""))
            if lvl_match:
                level = float(lvl_match.group(1))
        else:
            lvl_text_match = re.search(r"Level\s+(\d+(?:\.\d+)?)", response.text)
            if lvl_text_match:
                level = float(lvl_text_match.group(1))

        # Extract xsrf_token
        xsrf_input = soup.find("input", {"name": "xsrf_token"})
        if not xsrf_input or not xsrf_input.get("value"):
            raise SteamGiftsAuthError("Nem található xsrf_token az oldalon!")

        xsrf_token = xsrf_input["value"]

        profile = UserProfile(
            username=username,
            points=points,
            level=level,
            xsrf_token=xsrf_token
        )
        self.current_user = profile
        return profile

    def fetch_giveaways(self, search_type: str = "all", page: int = 1) -> List[Giveaway]:
        """
        Parses giveaways from a given page.
        search_type can be 'wishlist', 'all', or 'group'.
        """
        if search_type == "wishlist":
            url = f"{BASE_URL}/giveaways/search?type=wishlist&page={page}"
        elif search_type == "group":
            url = f"{BASE_URL}/giveaways/search?type=group&page={page}"
        else:
            url = f"{BASE_URL}/giveaways/search?page={page}"

        logger.debug(f"Giveaway lista lekérése: {url}")
        response = self.session.get(url, timeout=self.timeout)
        if response.status_code != 200:
            logger.warning(f"Nem sikerült betölteni az oldalt: {url} (HTTP {response.status_code})")
            return []

        soup = BeautifulSoup(response.text, "html.parser")

        # Also update xsrf_token if present in this response
        xsrf_input = soup.find("input", {"name": "xsrf_token"})
        if xsrf_input and xsrf_input.get("value") and self.current_user:
            self.current_user.xsrf_token = xsrf_input["value"]

        # Also update points if updated in header
        nav_points = soup.find("span", class_="nav__points")
        if nav_points and self.current_user:
            p_match = re.search(r"(\d+)", nav_points.get_text())
            if p_match:
                self.current_user.points = int(p_match.group(1))

        giveaways: List[Giveaway] = []
        rows = soup.find_all("div", class_="giveaway__row-outer-wrap")

        for row in rows:
            inner = row.find("div", class_="giveaway__row-inner-wrap")
            is_entered = False
            if inner and "is-faded" in inner.get("class", []):
                is_entered = True

            # Giveaway heading and link
            name_link = row.find("a", class_="giveaway__heading__name")
            if not name_link:
                continue

            title = name_link.get_text().strip()
            href = name_link.get("href", "")
            code_match = re.search(r"/giveaway/([a-zA-Z0-9]+)/?", href)
            if not code_match:
                continue
            code = code_match.group(1)

            # Points and copies from heading thin spans
            points = 0
            copies = 1
            thin_spans = row.find_all("span", class_="giveaway__heading__thin")
            for span in thin_spans:
                text = span.get_text().strip()
                p_m = re.search(r"\((\d+)P\)", text)
                if p_m:
                    points = int(p_m.group(1))
                c_m = re.search(r"\((\d+)\s+Cop(?:y|ies)\)", text, re.I)
                if c_m:
                    copies = int(c_m.group(1))

            # Required level
            level_req = 0
            lvl_col = row.find("div", class_=re.compile(r"giveaway__column--contributor"))
            if lvl_col:
                lvl_m = re.search(r"Level\s+(\d+)", lvl_col.get_text())
                if lvl_m:
                    level_req = int(lvl_m.group(1))

            # Pinned giveaway indicator
            is_pinned = bool(row.find_parent("div", class_="pinned-giveaways__inner-wrap"))

            giveaways.append(
                Giveaway(
                    code=code,
                    title=title,
                    points=points,
                    copies=copies,
                    level=level_req,
                    is_entered=is_entered,
                    is_pinned=is_pinned,
                    url=f"{BASE_URL}/giveaway/{code}/"
                )
            )

        return giveaways

    def enter_giveaway(self, code: str) -> Tuple[bool, Optional[int], str]:
        """
        Sends entry request to ajax.php.
        Returns: (success: bool, updated_points: Optional[int], message: str)
        """
        if not self.current_user or not self.current_user.xsrf_token:
            self.fetch_user_profile()

        xsrf_token = self.current_user.xsrf_token
        url = f"{BASE_URL}/ajax.php"
        data = {
            "xsrf_token": xsrf_token,
            "do": "entry_insert",
            "code": code,
        }
        headers = {
            "X-Requested-With": "XMLHttpRequest",
            "Referer": f"{BASE_URL}/giveaway/{code}/",
            "Origin": BASE_URL,
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        }

        try:
            response = self.session.post(url, data=data, headers=headers, timeout=self.timeout)
            if response.status_code != 200:
                return False, None, f"HTTP hiba: {response.status_code}"

            res_json = response.json()
            res_type = res_json.get("type", "")
            
            if res_type == "success":
                new_points = None
                if "points" in res_json:
                    try:
                        new_points = int(res_json["points"])
                        self.current_user.points = new_points
                    except (ValueError, TypeError):
                        pass
                return True, new_points, "Sikeres nevezés!"
            else:
                msg = res_json.get("msg", "Ismeretlen hiba történt a nevezés során.")
                return False, None, msg

        except requests.JSONDecodeError:
            return False, None, "Nem értelmezhető válasz (nem JSON formátum, lehetséges captcha vagy védelem)."
        except Exception as e:
            return False, None, str(e)
