"""The indefinite particle ཅིག ཞིག ཤིག: ད -> ཅིག, མ -> ཞིག. Other letters are not enough of a rule."""
import unittest

from tibetan_particles import fix_particles

G = ["indefinite"]
SWAPS = [
    ("ཁྱེད་ཚོ་བསམ་ཅིག།", "ཁྱེད་ཚོ་བསམ་ཞིག།"),        # མ -> ཞིག
    ("འདིར་ཐོན་ཞིག།", "འདིར་ཐོན་ཞིག།"),               # ན has no rule: both occur, left alone
]
UNCHANGED = [
    "རྫོགས་པར་འགྱུར་ཅིག།",           # ར has no rule
    "འདི་ཀློག་ཅིག་ཅེས་བཤད།",           # ག is below the 95% bar
    "ཁྱེད་གཟིགས་ཞིག་ཅེས་བཤད།",         # ས is below the 95% bar
    "འཕང་བར་འཛུམ་ཤིག་གེར་བཞུད་དོ།",    # ཤིག་གེར is an ideophone, not the particle
]


class Indefinite(unittest.TestCase):
    def test_swaps(self):
        for text, want in SWAPS:
            with self.subTest(text=text):
                self.assertEqual(fix_particles(text, groups=G), want)

    def test_unchanged(self):
        for text in UNCHANGED:
            with self.subTest(text=text):
                self.assertEqual(fix_particles(text, groups=G), text)

    def test_runs_by_default(self):
        self.assertEqual(fix_particles("ཁྱེད་ཚོ་བསམ་ཅིག།"), "ཁྱེད་ཚོ་བསམ་ཞིག།")


if __name__ == "__main__":
    unittest.main()
