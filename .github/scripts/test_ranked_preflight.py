import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ranked_preflight as pre


class LocalChecks(unittest.TestCase):
    def test_real_bot(self):
        self.assertIs(pre.check()["live_verified"], False)

    def test_changed_files(self):
        for name in pre.FILES:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / ".github").mkdir()
                shutil.copy(pre.ROOT / ".github/ranked-bot.sha256", root / ".github")
                shutil.copytree(pre.ROOT / pre.BOT, root / pre.BOT)
                (root / pre.BOT / name).write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    pre.check(root)

    def test_bad_replies(self):
        good = '{"tick":0,"actions":[]}\n{"tick":1,"actions":[]}\n'
        for data, err in [(good, "Traceback"), ("", ""), ("{}\nnull", ""),
                          (good * 2, ""), (good.replace(":1", ":0"), ""),
                          (good.replace(":0", ":false"), ""), ("bad\nbad", "")]:
            with self.subTest(data=data), patch.object(pre.subprocess, "run") as run:
                run.return_value = subprocess.CompletedProcess([], 0, data, err)
                with self.assertRaises(ValueError):
                    pre.check()

    def test_timeout(self):
        with patch.object(pre.subprocess, "run", side_effect=subprocess.TimeoutExpired([], 5)):
            with self.assertRaises(subprocess.TimeoutExpired):
                pre.check()


if __name__ == "__main__":
    unittest.main()
