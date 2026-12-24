"""The demo output must not read as if the refused request reached the cloud."""
import os
import subprocess
import sys
import unittest

DEMO = os.path.join(os.path.dirname(__file__), "..", "examples", "demo.py")


class DemoOutput(unittest.TestCase):
    def test_outage_case_is_unambiguous(self):
        out = subprocess.run([sys.executable, DEMO], capture_output=True, text=True, check=True).stdout
        self.assertIn("sensitive request with local model down -> refused_sensitive_no_local; "
                      "sent to cloud: 0", out)
        self.assertIn('everything the cloud received in this run: '
                      '"Explain the difference between RAID 5 and RAID 10."', out)
        self.assertNotIn("in total", out)


if __name__ == "__main__":
    unittest.main()
