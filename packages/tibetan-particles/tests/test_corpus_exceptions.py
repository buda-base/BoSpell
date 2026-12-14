"""Exceptions learned from BoCorpus (data/ambiguous.json) and two fixed patterns, so the rules leave real text alone."""
import unittest

from tibetan_particles import fix_particles


def fix(text):
    return fix_particles(text, use_botok=False, groups=["genitive", "quote", "inclusive"])


class CorpusExceptions(unittest.TestCase):
    def test_unchanged(self):
        for text in (
            "སྲེག་གྱིས་ཤིག",                     # imperative of བྱེད, not the agentive
            "ཁྲུས་གྱིས་ཤིག",
            "དག་ཡང་དག་པར་བསྐྱེད།",               # ཡང་དག is "genuine", ཡང is not a particle there
            "རྐྱེན་ཀྱིས་ཚོར་བ།",                 # varies in the corpus (13% ཀྱིས)
            "ཏིང་ངེ་འཛིན་ཅེས་བྱ་བ།",
        ):
            with self.subTest(text=text):
                self.assertEqual(fix(text), text)

    def test_ordinary_syllables_still_fixed(self):
        self.assertEqual(fix("ཅན་ཀྱི་དོན།"), "ཅན་གྱི་དོན།")
        self.assertEqual(fix("བོད་གྱི་སྐད།"), "བོད་ཀྱི་སྐད།")


if __name__ == "__main__":
    unittest.main()
