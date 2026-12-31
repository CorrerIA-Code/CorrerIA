"""O que a IA relê da conversa (chat_turns.py)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import chat_turns  # noqa: E402


class LastThatFit(unittest.TestCase):
    def fit(self, *messages, room=10):
        return chat_turns.last_that_fit(list(messages), len, room)

    def test_by_size_and_not_by_number(self):
        self.assertEqual(self.fit(*["a"] * 9), ["a"] * 9, "muitas curtas: todas")
        self.assertEqual(self.fit("aaaaaa", "bbbbbb", "cccc"), ["bbbbbb", "cccc"], "a mais velha sai primeiro")
        self.assertEqual(self.fit("a", "bbbbbbbbbbb", "c"), ["c"], "sem pular uma do meio: a conversa não fica com buraco")

    def test_the_last_one_always_goes(self):
        self.assertEqual(self.fit("a", "b" * 40), ["b" * 40])
        self.assertEqual(self.fit(), [])


if __name__ == "__main__":
    unittest.main()
