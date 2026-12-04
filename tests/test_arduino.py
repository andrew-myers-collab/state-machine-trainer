import re
import unittest

from state_machine_trainer.arduino import to_arduino
from state_machine_trainer.loader import load_machine
from tests.helpers import path, read_text


def machine():
    return load_machine(path("samples", "crossing.json"))


class ArduinoTests(unittest.TestCase):
    def test_golden_file(self):
        self.assertEqual(to_arduino(machine()), read_text("samples", "expected", "crossing.ino"))

    def test_output_is_byte_stable(self):
        self.assertEqual(to_arduino(machine()), to_arduino(machine()))

    def test_one_case_per_state(self):
        text = to_arduino(machine())
        body = text[text.index("static void dispatch(enum Event ev) {"):text.index("static void sm_init(void) {")]
        for name in ("RED", "GREEN", "YELLOW", "WALK", "FAULT_FLASH", "OFF"):
            self.assertEqual(body.count("    case ST_%s:\n" % name), 1, name)

    def test_wrap_safe_millis_form(self):
        text = to_arduino(machine())
        self.assertIn("(unsigned long)(millis() - entered_at) >= 4000UL", text)
        self.assertNotIn("delay(", text)
        self.assertIsNone(re.search(r"millis\(\)\s*>=", text))

    def test_c99_part_sits_outside_ifdef(self):
        text = to_arduino(machine())
        head = text[:text.index("#ifdef ARDUINO")]
        self.assertIn("static void dispatch(enum Event ev)", head)
        self.assertNotIn("setup(", head)
        self.assertNotIn("millis", head)

    def test_no_serial_removes_serial(self):
        text = to_arduino(machine(), serial=False)
        self.assertNotIn("Serial", text)
        self.assertIn("void loop(void)", text)
        self.assertIn("Serial", to_arduino(machine()))


if __name__ == "__main__":
    unittest.main()
