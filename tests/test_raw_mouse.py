import struct
import unittest

from rewire_core.infrastructure.windows.raw_mouse import decode_relative_mouse


def report(header_size, dx, dy, *, flags=0, kind=0):
    size = header_size + 24
    return (struct.pack("<II", kind, size) + bytes(header_size - 8)
            + struct.pack("<HxxIIiiI", flags, 0, 0, dx, dy, 0))


class RawMouseTests(unittest.TestCase):
    def test_relative_motion_preserves_signed_counts_on_both_abis(self):
        for header_size in (16, 24):
            with self.subTest(header_size=header_size):
                self.assertEqual(decode_relative_mouse(report(header_size, -123, 456), header_size),
                                 (-123, 456))

    def test_absolute_non_mouse_and_empty_reports_are_ignored(self):
        for data in (report(24, 1, 2, flags=1), report(24, 1, 2, kind=1),
                     report(24, 0, 0), b""):
            self.assertIsNone(decode_relative_mouse(data, 24))

    def test_truncated_or_inconsistent_report_is_ignored(self):
        data = report(24, 1, 2)
        self.assertIsNone(decode_relative_mouse(data[:-1], 24))
        self.assertIsNone(decode_relative_mouse(struct.pack("<II", 0, 99) + data[8:], 24))
