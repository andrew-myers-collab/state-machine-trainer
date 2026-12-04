import unittest

from state_machine_trainer.loader import load_machine
from state_machine_trainer.mermaid import to_mermaid
from tests.helpers import mk, path, read_text, tr


class MermaidTests(unittest.TestCase):
    def test_golden_file(self):
        m = load_machine(path("samples", "crossing.json"))
        self.assertEqual(to_mermaid(m), read_text("samples", "expected", "crossing.mmd"))

    def test_timeout_label(self):
        text = to_mermaid(load_machine(path("samples", "crossing.json")))
        self.assertIn("RED --> GREEN : after 4000 ms [!ped_waiting]", text)

    def test_final_state_arrow(self):
        text = to_mermaid(load_machine(path("samples", "crossing.json")))
        self.assertIn("    OFF --> [*]\n", text)
        self.assertTrue(text.startswith("stateDiagram-v2\n    [*] --> RED\n"))

    def test_mark_unreachable_class_line(self):
        m = mk(states=("A", "B", "C", "D"), transitions=[tr("A", "B", event="E")])
        text = to_mermaid(m, mark_unreachable=True)
        self.assertIn("classDef unreachable stroke-dasharray: 5 5", text)
        self.assertIn("class C, D unreachable", text)
        self.assertNotIn("classDef", to_mermaid(m))


if __name__ == "__main__":
    unittest.main()
