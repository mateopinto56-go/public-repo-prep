import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
import unittest

from PIL import Image

BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bin", "cmd-gif")
loader = importlib.machinery.SourceFileLoader("cmd_gif", BIN)
cmd_gif = importlib.util.module_from_spec(importlib.util.spec_from_loader("cmd_gif", loader))
loader.exec_module(cmd_gif)


class Test(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = t.name

    def run_it(self, *args):
        p = subprocess.run([sys.executable, BIN, "o.gif", *args], cwd=self.d, capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr, os.path.exists(os.path.join(self.d, "o.gif"))

    def test_gif_plays_once_for_the_given_time(self):
        code, out, err, made = self.run_it("echo hi", "exit 3", "--seconds", "4")
        self.assertEqual((code, err, made), (0, "", True))
        self.assertIn("hi\nexit 0", out)
        self.assertIn("exit 3", out)
        with Image.open(os.path.join(self.d, "o.gif")) as im:
            self.assertNotIn("loop", im.info)
            total = 0
            for i in range(im.n_frames):
                im.seek(i)
                total += im.info["duration"]
        self.assertAlmostEqual(total, 4000, delta=150)

    def test_last_state_has_commands_output_and_codes(self):
        states = cmd_gif.script([("echo hi", "hi", 0), ("false", "", 1)], 92, 5)
        self.assertEqual([x for _, x in states[-1][0]], ["$ echo hi", "hi", "exit 0", "", "$ false", "exit 1", ""])

    def test_commands_share_the_folder(self):
        os.mkdir(os.path.join(self.d, "in"))
        self.assertIn("one", self.run_it("--cwd", "in", "echo one > a.txt", "cat a.txt")[1])
        self.assertTrue(os.path.exists(os.path.join(self.d, "in", "a.txt")))

    def test_other_exit_codes_write_nothing(self):
        code, _, err, made = self.run_it("--expect", "0,0", "true", "exit 2")
        self.assertEqual((code, made), (1, False))
        self.assertIn("got [0, 2]", err)
        self.assertEqual(self.run_it("--expect", "0,2", "true", "exit 2")[0::3], (0, True))

    def test_too_slow_or_too_tall_writes_nothing(self):
        self.assertEqual(self.run_it("--timeout", "0.3", "sleep 5")[0::3], (1, False))
        self.assertEqual(self.run_it("seq 60")[0::3], (2, False))

    def test_timeout_also_stops_what_the_command_started(self):
        self.assertEqual(self.run_it("--timeout", "0.5", "(sleep 2; touch late) & wait")[0::3], (1, False))
        time.sleep(2.5)
        self.assertFalse(os.path.exists(os.path.join(self.d, "late")))

    def test_killed_command_has_the_code_a_shell_gives(self):
        self.assertEqual(cmd_gif.run("kill -9 $$", self.d, 10)[1], 137)

    def test_bad_arguments_run_nothing(self):
        for args in (["--expect", "0,1"], ["--expect", ""], ["--seconds", "601"], ["--expect", "x"], ["--columns", "3"], ["--seconds", "0"]):
            self.assertEqual(self.run_it("touch ran", *args)[0], 2, args)
            self.assertFalse(os.path.exists(os.path.join(self.d, "ran")), args)

    def test_missing_folder_is_said_before_running(self):
        p = subprocess.run([sys.executable, BIN, "docs/o.gif", "touch ran"], cwd=self.d, capture_output=True, text=True)
        self.assertEqual((p.returncode, os.path.exists(os.path.join(self.d, "ran"))), (2, False))
        self.assertIn("docs", p.stderr)

    def test_colours_and_progress_bars_are_cleaned(self):
        out, _ = cmd_gif.run(r"printf '\033[31mred\033[0m\n10%%\r99%%\n'", self.d, 10)
        self.assertEqual(out, "red\n99%")
        self.assertEqual(cmd_gif.run(r"printf 'a\033(B\033[mb'", self.d, 10)[0], "ab")  # tput sgr0

    def test_long_lines_wrap_and_keep_their_indent(self):
        self.assertEqual(cmd_gif.wrap("    a", 20), ["    a"])
        self.assertTrue(all(len(x) <= 20 for x in cmd_gif.wrap("word " * 20 + "x" * 50, 20)))


if __name__ == "__main__":
    unittest.main()
