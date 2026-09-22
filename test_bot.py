import unittest
from unittest.mock import patch, MagicMock
from bs4 import BeautifulSoup
from config import BotConfig, str_to_bool
from steamgifts import SteamGiftsClient, SteamGiftsAuthError, UserProfile, Giveaway
from main import is_blacklisted

SAMPLE_PROFILE_HTML = """
<!DOCTYPE html>
<html>
<head><title>SteamGifts</title></head>
<body>
    <div class="nav__left-container">
        <a class="nav__avatar-outer-wrap" href="/user/GamerGuy">
            <div class="nav__avatar-inner-wrap"></div>
        </a>
        <div class="nav__points-container">
            <span class="nav__points">350</span>
        </div>
        <div title="Contributor Level 4.2" class="nav__button">Level 4.2</div>
    </div>
    <form>
        <input type="hidden" name="xsrf_token" value="abc123tokenXYZ" />
    </form>
</body>
</html>
"""

SAMPLE_LOGGED_OUT_HTML = """
<!DOCTYPE html>
<html>
<head><title>SteamGifts</title></head>
<body>
    <div class="nav__left-container">
        <a href="/?login" class="nav__sits">Sign in through STEAM</a>
    </div>
</body>
</html>
"""

SAMPLE_GIVEAWAYS_HTML = """
<div class="giveaways">
    <!-- Pinned giveaway -->
    <div class="pinned-giveaways__inner-wrap">
        <div class="giveaway__row-outer-wrap">
            <div class="giveaway__row-inner-wrap">
                <a class="giveaway__heading__name" href="/giveaway/PINNED1/half-life-3">Half-Life 3</a>
                <span class="giveaway__heading__thin">(50P)</span>
                <span class="giveaway__heading__thin">(5 Copies)</span>
                <div class="giveaway__column--contributor">Level 2+</div>
            </div>
        </div>
    </div>

    <!-- Regular entered giveaway -->
    <div class="giveaway__row-outer-wrap">
        <div class="giveaway__row-inner-wrap is-faded">
            <a class="giveaway__heading__name" href="/giveaway/ENTERED2/portal-2">Portal 2</a>
            <span class="giveaway__heading__thin">(30P)</span>
            <span class="giveaway__heading__thin">(1 Copy)</span>
        </div>
    </div>

    <!-- Regular unentered giveaway -->
    <div class="giveaway__row-outer-wrap">
        <div class="giveaway__row-inner-wrap">
            <a class="giveaway__heading__name" href="/giveaway/REGULAR3/hades-ii">Hades II</a>
            <span class="giveaway__heading__thin">(25P)</span>
            <div class="giveaway__column--contributor">Level 1+</div>
        </div>
    </div>

    <!-- DLC game -->
    <div class="giveaway__row-outer-wrap">
        <div class="giveaway__row-inner-wrap">
            <a class="giveaway__heading__name" href="/giveaway/DLC444/witcher-3-expansion-pack-dlc">Witcher 3 DLC</a>
            <span class="giveaway__heading__thin">(10P)</span>
        </div>
    </div>
</div>
<input type="hidden" name="xsrf_token" value="abc123tokenXYZ" />
"""


class TestSteamGiftsBot(unittest.TestCase):
    def test_config_validation(self):
        # Empty phpsessid should raise ValueError
        cfg = BotConfig(phpsessid="")
        with self.assertRaises(ValueError):
            cfg.validate()

        # Valid config
        cfg_valid = BotConfig(phpsessid="test_session_id", entry_delay_min=0.5, entry_delay_max=0.2)
        cfg_valid.validate()
        self.assertGreaterEqual(cfg_valid.entry_delay_min, 1.0)
        self.assertGreater(cfg_valid.entry_delay_max, cfg_valid.entry_delay_min)

    def test_str_to_bool(self):
        self.assertTrue(str_to_bool("true"))
        self.assertTrue(str_to_bool("1"))
        self.assertTrue(str_to_bool("YES"))
        self.assertFalse(str_to_bool("false"))
        self.assertFalse(str_to_bool("0"))
        self.assertFalse(str_to_bool("no"))
        self.assertTrue(str_to_bool(None, default=True))

    def test_blacklist_filter(self):
        keywords = ["dlc", "soundtrack", "beta", "vr"]
        self.assertTrue(is_blacklisted("Cyberpunk 2077: Phantom Liberty DLC", keywords))
        self.assertTrue(is_blacklisted("Game Official Soundtrack", keywords))
        self.assertTrue(is_blacklisted("Super Hot VR Edition", keywords))
        self.assertFalse(is_blacklisted("The Witcher 3: Wild Hunt", keywords))
        self.assertFalse(is_blacklisted("Hades II", keywords))

    @patch("requests.Session.get")
    def test_fetch_user_profile(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = SAMPLE_PROFILE_HTML
        mock_get.return_value = mock_response

        client = SteamGiftsClient(phpsessid="valid_token")
        profile = client.fetch_user_profile()

        self.assertEqual(profile.username, "GamerGuy")
        self.assertEqual(profile.points, 350)
        self.assertAlmostEqual(profile.level, 4.2)
        self.assertEqual(profile.xsrf_token, "abc123tokenXYZ")

    @patch("requests.Session.get")
    def test_fetch_user_profile_unauthorized(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = SAMPLE_LOGGED_OUT_HTML
        mock_get.return_value = mock_response

        client = SteamGiftsClient(phpsessid="expired_token")
        with self.assertRaises(SteamGiftsAuthError):
            client.fetch_user_profile()

    @patch("requests.Session.get")
    def test_fetch_giveaways(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = SAMPLE_GIVEAWAYS_HTML
        mock_get.return_value = mock_response

        client = SteamGiftsClient(phpsessid="valid_token")
        client.current_user = UserProfile(username="GamerGuy", points=350, level=4.2, xsrf_token="abc123tokenXYZ")

        giveaways = client.fetch_giveaways(search_type="all", page=1)
        self.assertEqual(len(giveaways), 4)

        # 1. Pinned
        g_pinned = giveaways[0]
        self.assertEqual(g_pinned.code, "PINNED1")
        self.assertEqual(g_pinned.title, "Half-Life 3")
        self.assertEqual(g_pinned.points, 50)
        self.assertEqual(g_pinned.copies, 5)
        self.assertEqual(g_pinned.level, 2)
        self.assertFalse(g_pinned.is_entered)
        self.assertTrue(g_pinned.is_pinned)

        # 2. Entered
        g_entered = giveaways[1]
        self.assertEqual(g_entered.code, "ENTERED2")
        self.assertEqual(g_entered.points, 30)
        self.assertTrue(g_entered.is_entered)

        # 3. Regular
        g_reg = giveaways[2]
        self.assertEqual(g_reg.code, "REGULAR3")
        self.assertEqual(g_reg.points, 25)
        self.assertEqual(g_reg.level, 1)
        self.assertFalse(g_reg.is_entered)

    @patch("requests.Session.post")
    def test_enter_giveaway_success(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"type": "success", "points": "325"}
        mock_post.return_value = mock_response

        client = SteamGiftsClient(phpsessid="valid_token")
        client.current_user = UserProfile(username="GamerGuy", points=350, level=4.2, xsrf_token="abc123tokenXYZ")

        success, new_points, msg = client.enter_giveaway("REGULAR3")
        self.assertTrue(success)
        self.assertEqual(new_points, 325)
        self.assertEqual(client.current_user.points, 325)

    @patch("requests.Session.post")
    def test_enter_giveaway_error(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"type": "error", "msg": "Not Enough Points"}
        mock_post.return_value = mock_response

        client = SteamGiftsClient(phpsessid="valid_token")
        client.current_user = UserProfile(username="GamerGuy", points=10, level=4.2, xsrf_token="abc123tokenXYZ")

        success, new_points, msg = client.enter_giveaway("EXPENSIVE")
        self.assertFalse(success)
        self.assertIsNone(new_points)
        self.assertEqual(msg, "Not Enough Points")


if __name__ == "__main__":
    unittest.main()
