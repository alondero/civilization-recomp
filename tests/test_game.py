"""Civilization: recompiler checks and scripted runs of the real game, without a window."""
import os
import re
import unittest

from centris.testing import Harness, M68kRecompilerChecks, crop

H = Harness(__file__)


class RecompilerTest(M68kRecompilerChecks, unittest.TestCase):
    """The recompiler's reading of the original 68000 code."""

    H = H


class GameTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        H.build()

    def play(self, name, lines, data_dir=None):
        """Run the script lines in a fresh data folder and check that the game ends normally."""
        data = data_dir or H.fresh_dir(name + "_data")
        r = H.run_script(name + ".script", [*lines, "quit"], data_dir=data, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        return data

    def test_turns_on_earth_and_saved_game(self):
        """Found Rome on the map of Earth, play six turns, save, and load the game in a new run."""
        shots = [H.out(f"earth{i}.bmp") for i in range(8)]
        to_menu = ["wait 1200", "click 320 240", "wait 200", "click 320 240", "wait 300", "click 320 240", "wait 2000"]
        lines = [
            *to_menu, "click 231 342", "wait 60", "click 391 401", "wait 200",
            *["key return", "wait 200"] * 3, "wait 300", "click 320 240", "wait 700",  # skip the creation story
            *["key return", "wait 200"] * 4, "wait 300",  # difficulty, rivals, tribe and name
            "key return", "wait 700", "key return", "wait 600", "key return", "wait 300",
            "cmd b", "wait 300", "key return", "wait 700", *["key return", "wait 400"] * 3,
            f"screenshot {shots[0]}", "key up", "wait 400",
        ]
        for shot in shots[1:7]:
            lines += [f"screenshot {shot}", *["key return", "wait 300"] * 2, "key space", "wait 500"]
        lines += [*["key return", "wait 300"] * 2, "cmd s", "wait 300", "key return", "wait 400", f"screenshot {shots[7]}"]
        data = self.play("earth", lines)

        years = [self.year(s) for s in shots]
        self.assertGreaterEqual(len(set(years)), 6, "the year did not advance")
        saves = [n for n in os.listdir(data) if n.startswith("Chf. Caesar")]
        self.assertEqual(saves, ["Chf. Caesar_3880 BC"])
        with open(os.path.join(data, saves[0]), "rb") as f:
            self.assertIn(b"Rome", f.read())

        # a scripted Open dialog answers with the default name from game.toml
        os.replace(os.path.join(data, saves[0]), os.path.join(data, H.game.default_save))
        os.replace(os.path.join(data, f".{saves[0]}.macfinder"), os.path.join(data, f".{H.game.default_save}.macfinder"))
        loaded = H.out("loaded.bmp")
        self.play("load", [*to_menu, "click 231 324", "wait 60", "click 391 401", "wait 900",
                           *["key return", "wait 300"] * 2, f"screenshot {loaded}"], data_dir=data)
        self.assertEqual(self.year(loaded), years[-1])

    def test_preferences_name_the_games_own_options(self):
        """Every [[runtime.preference]] is an item of the real Options menu."""
        dump = H.out("menus.txt")
        self.play("menus", ["wait 1200", "click 320 240", "wait 300", f"dumpmenus {dump}"])
        with open(dump, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        menus = {title: number for number, title in re.findall(r"^menu\|id=(\d+)\|.*title=(.*)$", "\n".join(lines), re.M)}
        for preference in H.game.preferences:
            start, end = f"item|menu={menus[preference.menu]}|", f"|text={preference.item}"
            self.assertTrue(any(line.startswith(start) and line.endswith(end) for line in lines), preference.item)

    def year(self, shot):
        """The pixels of the year in the Status window."""
        return crop(shot, 16, 211, 72, 224)


if __name__ == "__main__":
    unittest.main()
