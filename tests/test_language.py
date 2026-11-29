from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from career_assistant.bot.i18n import use_language
from career_assistant.bot.keyboards import main_keyboard, menu_text, source_keyboard
from career_assistant.repositories import Database, UserProfileRepository


class LanguageTests(unittest.TestCase):
    def test_persistence_preserves_notification_time(self):
        with TemporaryDirectory() as directory:
            path = str(Path(directory) / "test.db")
            profiles = UserProfileRepository(Database(path))
            profiles.set_notify_hour(1, 16)
            profiles.set_language(1, "en")
            profiles.set_language(2, "en", default_hour=7)
            reopened = UserProfileRepository(Database(path))
            self.assertEqual(reopened.get_settings(1).notify_hour, 16)
            self.assertEqual(reopened.get_settings(1).language, "en")
            self.assertEqual(reopened.get_settings(2).notify_hour, 7)
            self.assertEqual(reopened.get_settings(3).language, "ru")

    def test_menu_and_sources_use_selected_language(self):
        with use_language("en"):
            self.assertEqual(main_keyboard().keyboard[0][0].text, "🔎 Find jobs")
            self.assertIn("search for jobs", menu_text())
            self.assertEqual(main_keyboard("settings").keyboard[-1][0].text, "🏠 Main menu")
            keyboard = source_keyboard("ssrc", ["hh", "remoteok"])
            self.assertEqual(keyboard.inline_keyboard[1][0].callback_data, "ssrc_remoteok")
            self.assertIn("International remote jobs", keyboard.inline_keyboard[1][0].text)
        self.assertEqual(main_keyboard().keyboard[0][0].text, "🔎 Найти вакансии")
