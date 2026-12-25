import json, os, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

BIN = Path(__file__).resolve().parent.parent / "bin" / "public-prep"
os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")  # a global hook would change the commits of the tests

def run(*a):
    return subprocess.run([sys.executable, str(BIN), *map(str, a)], capture_output=True, text=True)

class Prep(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.cfg = self.d / "prep.json"
        self.cfg.write_text(json.dumps({"author_name": "Jane Doe", "author_email": "jane@example.com",
                                        "forbidden_terms": ["acme-corp"]}))
        self.src = self.d / "src"; self.src.mkdir()
        (self.src / "main.py").write_text("print('hello')\n")

    def test_scan_clean(self):
        self.assertEqual(run("scan", self.src, "--config", self.cfg).returncode, 0)

    def test_scan_says_how_many_files_it_checked(self):
        (self.src / "node_modules").mkdir(); (self.src / "node_modules" / "x.js").write_text("1\n")
        (self.src / "logo.bin").write_bytes(bytes(range(256)))
        r = run("scan", self.src, "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("clean (1 text file(s) checked)", r.stdout)

    def test_scan_that_checked_no_file_is_not_clean(self):
        (self.src / "main.py").unlink()
        for name in (None, "node_modules", "logo.bin"):  # empty, then everything excluded, then only a binary
            with self.subTest(name):
                if name == "node_modules": (self.src / name).mkdir(); (self.src / name / "x.js").write_text("1\n")
                if name == "logo.bin": (self.src / name).write_bytes(bytes(range(256)))
                r = run("scan", self.src, "--config", self.cfg)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr); self.assertIn("no text file was checked", r.stderr)
                self.assertNotIn("clean", r.stdout)

    def test_scan_rejects_missing_and_file_paths(self):
        for target in (self.d / "does-not-exist", self.src / "main.py"):
            r = run("scan", target, "--config", self.cfg)
            self.assertEqual(r.returncode, 2)
            self.assertIn("not a directory", r.stderr)
            self.assertNotIn("clean", r.stdout)
            self.assertNotIn("Traceback", r.stderr)

    def test_deleted_working_directory_is_not_clean(self):
        gone = self.d / "gone"
        launch = "import os, sys; os.rmdir(sys.argv[1]); os.execv(sys.argv[2], sys.argv[2:])"  # delete it, then start there
        for args, code, text in ((("scan", "."), 2, "no longer exists"), (("scan", "../src"), 0, "clean"), (("scan", self.src), 0, "clean"),
                                 (("export", self.src, "out"), 1, "use absolute paths")):
            gone.mkdir()
            r = subprocess.run([sys.executable, "-c", launch, str(gone), sys.executable, str(BIN), *map(str, args)],
                               capture_output=True, text=True, cwd=gone)
            self.assertEqual(r.returncode, code, r.stdout + r.stderr); self.assertIn(text, r.stdout + r.stderr)
            self.assertNotIn("Traceback", r.stderr); self.assertEqual("clean" in r.stdout, code == 0)
        (self.src / "k.txt").write_text("key = AKI" + "AABCDEFGHIJKLMNOP\n")
        r = subprocess.run([sys.executable, str(BIN), "scan", "src"], capture_output=True, text=True, cwd=self.d)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("k.txt:1: secret-looking", r.stdout)

    def test_export_rejects_missing_source(self):
        dest = self.d / "out_missing"
        r = run("export", self.d / "does-not-exist", dest, "--config", self.cfg)
        self.assertEqual(r.returncode, 2)
        self.assertIn("not a directory", r.stderr)
        self.assertNotIn("clean", r.stdout)
        self.assertNotIn("Traceback", r.stderr)
        self.assertFalse(dest.exists())

    def test_wrong_number_of_paths_is_usage_error(self):
        for args in (("export", self.src), ("scan", self.src, self.d / "does-not-exist"), ("audit-history", self.src, self.src)):
            r = run(*args, "--config", self.cfg)
            self.assertEqual(r.returncode, 2, args); self.assertIn(args[0], r.stderr)
            self.assertNotIn("Traceback", r.stderr); self.assertNotIn("clean", r.stdout)

    def test_broken_config_is_clean_error(self):
        cases = {"missing": None, "invalid": "{bad", "list": "[1, 2]", "string": json.dumps({"forbidden_terms": "acme"})}
        for name, text in cases.items():
            cfg = self.d / f"{name}.json"
            if text is not None: cfg.write_text(text)
            r = run("scan", self.src, "--config", cfg)
            self.assertEqual(r.returncode, 2, name); self.assertNotIn("Traceback", r.stderr)
            self.assertNotIn("clean", r.stdout)
        self.assertIn("forbidden_terms", r.stderr)

    def test_empty_config_path_is_usage_error(self):
        dest = self.d / "out_empty_config"
        for args in (("scan", self.src), ("export", self.src, dest), ("audit-history", self.src)):
            r = run(*args, "--config", "")
            self.assertEqual(r.returncode, 2, (args[0], r.stdout)); self.assertIn("--config is empty", r.stderr)
            self.assertNotIn("clean", r.stdout)
        self.assertFalse(dest.exists())

    def test_example_config_loads(self):
        example = Path(__file__).resolve().parent.parent / "examples" / "prep.example.json"
        self.assertEqual(run("scan", self.src, "--config", example).returncode, 0)

    def test_scan_finds_issues(self):
        (self.src / "bad.txt").write_text("path /home/someone/x\nmail bob@corp.test\nfrom ACME-Corp\nkey AKI" + "AABCDEFGHIJKLMNOP\n")
        r = run("scan", self.src, "--config", self.cfg)
        self.assertEqual(r.returncode, 1)
        for needle in ("personal absolute path", "e-mail address", "forbidden term", "secret-looking"):
            self.assertIn(needle, r.stdout)

    def test_forbidden_term_message_preserves_original_term(self):
        (self.src / "note.txt").write_text("made for Acme-Corp\n")
        r = run("scan", self.src, "--config", self.cfg)
        self.assertEqual(r.returncode, 1)
        self.assertIn("forbidden term 'acme-corp'", r.stdout)
        self.assertNotIn("\\", r.stdout)

    def test_author_email_is_allowed(self):
        (self.src / "a.md").write_text("contact jane@example.com\n")
        self.assertEqual(run("scan", self.src, "--config", self.cfg).returncode, 0)

    def test_export_creates_single_clean_commit(self):
        dest = self.d / "out"
        r = run("export", self.src, dest, "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        log = subprocess.run(["git", "-C", str(dest), "log", "--format=%an|%ae|%cn|%ce|%B"], capture_output=True, text=True).stdout
        self.assertEqual(log.count("Jane Doe|jane@example.com|Jane Doe|jane@example.com"), 1)
        self.assertEqual(run("audit-history", dest, "--config", self.cfg).returncode, 0)

    def test_export_rejects_dirty_source(self):
        (self.src / "x.md").write_text("see /Us" + "ers/someone/file\n")
        self.assertNotEqual(run("export", self.src, self.d / "out2", "--config", self.cfg).returncode, 0)

    def test_symlink_rejected(self):
        (self.src / "link").symlink_to("/etc/hosts")
        r = run("scan", self.src, "--config", self.cfg)
        self.assertEqual(r.returncode, 1); self.assertIn("symlink", r.stdout)

    def test_binary_warns_but_does_not_fail(self):
        (self.src / "blob.bin").write_bytes(bytes(range(256)))
        r = run("scan", self.src, "--config", self.cfg)
        self.assertEqual(r.returncode, 0); self.assertIn("not analyzed", r.stderr)

    def test_text_in_other_encodings_is_scanned(self):
        text = "# Contrase\u00f1a de producci\u00f3n\nkey = AKI" + "AABCDEFGHIJKLMNOP\n"
        for enc in ("latin-1", "cp1252", "utf-16"):
            with self.subTest(enc):
                (self.src / "notes.txt").write_bytes(text.encode(enc))
                r = run("scan", self.src, "--config", self.cfg)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("notes.txt:2: secret-looking", r.stdout)
                dest = self.d / ("out-" + enc)
                self.assertNotEqual(run("export", self.src, dest, "--config", self.cfg).returncode, 0)
                self.assertFalse(dest.exists())

    def test_text_in_an_unsupported_encoding_gives_a_warning(self):
        (self.src / "main.py").unlink()  # then nothing was checked
        for enc in ("utf-32", "utf-16-le"):  # utf-16-le: no byte order mark
            with self.subTest(enc):
                (self.src / "notes.txt").write_bytes(("key = AKI" + "AABCDEFGHIJKLMNOP\n").encode(enc))
                r = run("scan", self.src, "--config", self.cfg)
                self.assertIn("not analyzed (binary): notes.txt", r.stderr)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr); self.assertNotIn("clean", r.stdout)

    def test_a_false_utf_16_mark_does_not_hide_a_secret(self):
        text = b"key = AKI" + b"AABCDEFGHIJKLMNOP\n"
        for mark in (b"\xff\xfe", b"\xfe\xff"):
            for data in (mark + text, mark + text + b"\n"):  # odd and even length
                with self.subTest(data[:2] + data[-2:]):
                    (self.src / "notes.txt").write_bytes(data)
                    r = run("scan", self.src, "--config", self.cfg)
                    self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("notes.txt:1: secret-looking", r.stdout)

    def test_text_read_as_windows_1252_gives_a_warning(self):
        cfg = self.d / "terms.json"; cfg.write_text(json.dumps({**json.loads(self.cfg.read_text()), "forbidden_terms": ["\u0420\u043e\u043c\u0430\u0448\u043a\u0430", "\u82b1\u5c4b"]}))
        for enc, text in (("cp1251", "\u0420\u043e\u043c\u0430\u0448\u043a\u0430"), ("shift_jis", "\u82b1\u5c4b"), ("latin-1", "se\u00f1al")):
            with self.subTest(enc):
                (self.src / "notes.txt").write_bytes((text + "\n").encode(enc))
                r = run("scan", self.src, "--config", cfg)
                self.assertEqual(r.returncode, 0, r.stdout); self.assertIn("read as Windows-1252", r.stderr); self.assertIn("notes.txt", r.stderr)
        (self.src / "notes.txt").write_text("se\u00f1al\n", encoding="utf-8")
        self.assertNotIn("notes.txt", run("scan", self.src, "--config", cfg).stderr)

    def test_a_stray_null_byte_does_not_hide_a_secret(self):
        (self.src / "notes.txt").write_text("key = AKI" + "AABCDEFGHIJKLMNOP\n\0")
        r = run("scan", self.src, "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("notes.txt:1: secret-looking", r.stdout)

    @unittest.skipIf(not hasattr(os, "geteuid") or os.geteuid() == 0, "needs a user bound by file permissions")
    def test_unreadable_file_or_folder_is_not_clean(self):
        (self.src / "private").mkdir(); (self.src / "secret.txt").write_text("x\n")
        for name, mode in (("private", 0o700), ("secret.txt", 0o600)):
            with self.subTest(name):
                p = self.src / name
                p.chmod(0)
                self.addCleanup(p.chmod, mode)
                r = run("scan", self.src, "--config", self.cfg)
                p.chmod(mode)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn(name, r.stdout)

    @unittest.skipIf(not hasattr(os, "geteuid") or os.geteuid() == 0, "needs a user bound by file permissions")
    def test_folder_that_can_be_listed_but_not_entered(self):
        d = self.src / "private"; (d / "sub").mkdir(parents=True); (d / "a.txt").write_text("x\n")
        d.chmod(0o400); self.addCleanup(d.chmod, 0o700)
        r = run("scan", self.src, "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(r.stdout.count("private"), 1, r.stdout); self.assertIn("folder cannot be read", r.stdout)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs named pipes")
    def test_named_pipe_is_not_clean(self):
        os.mkfifo(self.src / "pipe")
        r = run("scan", self.src, "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("pipe:0: not a regular file", r.stdout)
        dest = self.d / "out-pipe"
        r = run("export", self.src, dest, "--config", self.cfg)
        self.assertNotEqual(r.returncode, 0); self.assertNotIn("Traceback", r.stderr); self.assertFalse(dest.exists())

    def test_refused_export_creates_nothing(self):
        (self.src / "x.md").write_text("see /home/someone/file\n")
        dest = self.d / "out3"
        self.assertNotEqual(run("export", self.src, dest, "--config", self.cfg).returncode, 0)
        self.assertFalse(dest.exists())

    def test_export_to_existing_empty_dest(self):
        # Test that export works when dest exists but is empty
        dest = self.d / "existing_dest"
        dest.mkdir()  # Create empty destination
        r = run("export", self.src, dest, "--config", self.cfg)
        # After fix, should succeed; currently crashes with FileExistsError
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(dest.exists())

    def test_export_refuses_a_destination_that_is_not_empty(self):
        dest = self.d / "used"; dest.mkdir(); (dest / "private.txt").write_text("mine\n")
        r = run("export", self.src, dest, "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("DEST must be empty", r.stderr)
        self.assertEqual([p.name for p in dest.iterdir()], ["private.txt"])

    def test_without_git_nothing_is_copied_or_checked(self):
        dest = self.d / "out_no_git"
        for args in (("export", self.src, dest), ("audit-history", self.src)):
            r = subprocess.run([sys.executable, str(BIN), *map(str, args)], capture_output=True, text=True, env={**os.environ, "PATH": str(self.d)})
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr); self.assertIn("git was not found", r.stderr)
            self.assertNotIn("Traceback", r.stderr); self.assertFalse(dest.exists())

    def test_export_never_copies_git_dir_with_custom_exclude(self):
        self.cfg.write_text(json.dumps({"author_name": "Jane Doe", "author_email": "jane@example.com",
                                        "exclude": ["*.log"]}))
        (self.src / ".git").mkdir(); (self.src / ".git" / "old-history-marker").write_text("x")
        dest = self.d / "out4"
        run("export", self.src, dest, "--config", self.cfg)
        self.assertTrue((dest / "main.py").exists())
        self.assertFalse((dest / ".git" / "old-history-marker").exists())

    def test_export_never_copies_env_file_with_custom_exclude(self):
        self.cfg.write_text(json.dumps({"exclude": ["dist"]}))
        (self.src / "app").mkdir()
        for d in (self.src, self.src / "app"):
            (d / ".env").write_text("DB_PASSWORD=synthetic-value\n")
        dest = self.d / "out_env"
        r = run("export", self.src, dest, "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((dest / "main.py").exists())
        self.assertEqual([p for p in dest.rglob(".env")], [])

    def test_audit_detects_foreign_author_and_trailer(self):
        r = self.d / "repo"; r.mkdir()
        g = lambda *a: subprocess.run(["git", "-C", str(r), *a], check=True, capture_output=True)
        g("init", "-q"); (r / "f").write_text("x"); g("add", "f")
        g("-c", "user.name=Other", "-c", "user.email=o@example.org", "commit", "-qm", "msg\n\nCo-" + "authored-by: X <x@example.org>")
        out = run("audit-history", r, "--config", self.cfg)
        self.assertEqual(out.returncode, 1); self.assertIn("trailer", out.stdout)

    def test_audit_rejects_non_repository_and_empty_repository(self):
        for target in (self.src, self.d / "does-not-exist"):
            out = run("audit-history", target, "--config", self.cfg)
            self.assertEqual(out.returncode, 2, target); self.assertIn("not a git repository", out.stderr)
            self.assertNotIn("Traceback", out.stderr)
        empty = self.d / "empty"; empty.mkdir()
        subprocess.run(["git", "-C", str(empty), "init", "-q"], check=True)
        out = run("audit-history", empty, "--config", self.cfg)
        self.assertEqual(out.returncode, 2); self.assertIn("no commits", out.stderr)
        self.assertNotIn("Traceback", out.stderr)

    def test_audit_history_record_separator_in_message(self):
        r = self.d / "repo2"; r.mkdir()
        g = lambda *a: subprocess.run(["git", "-C", str(r), *a], check=True, capture_output=True)
        g("init", "-q"); (r / "f").write_text("x"); g("add", "f")
        g("-c", "user.name=Jane Doe", "-c", "user.email=jane@example.com",
          "commit", "-qm", "msg" + chr(0x1e) + "with sep")
        out = run("audit-history", r, "--config", self.cfg)
        self.assertEqual(out.returncode, 0); self.assertIn("history clean", out.stdout)

    def test_audit_subject_email_is_not_a_trailer(self):
        r = self.d / "repo"; r.mkdir()
        g = lambda *a: subprocess.run(["git", "-C", str(r), *a], check=True, capture_output=True)
        g("init", "-q"); (r / "f").write_text("x"); g("add", "f")
        g("-c", "user.name=Jane Doe", "-c", "user.email=jane@example.com", "commit", "-qm", "fix: use admin@example.com as the key")
        out = run("audit-history", r, "--config", self.cfg)
        self.assertEqual(out.returncode, 0); self.assertIn("clean", out.stdout)
    def test_audit_history_checks_other_branches(self):
        repo = self.d / "repo"; repo.mkdir()
        def g(name, *a):
            subprocess.run(["git", "-C", str(repo), "-c", f"user.name={name}", "-c", "user.email=jane@example.com", *a], check=True, capture_output=True)
        g("Jane Doe", "init", "-q", "-b", "main")
        g("Jane Doe", "commit", "-q", "--allow-empty", "-m", "one")
        g("Jane Doe", "switch", "-q", "-c", "side")
        g("Someone Else", "commit", "-q", "--allow-empty", "-m", "two")
        g("Jane Doe", "switch", "-q", "main")
        r = run("audit-history", repo, "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_audit_history_reports_trailer_without_email(self):
        repo = self.d / "repo"; repo.mkdir()
        def g(*a):
            subprocess.run(["git", "-C", str(repo), "-c", "user.name=Jane Doe", "-c", "user.email=jane@example.com", *a], check=True, capture_output=True)
        g("init", "-q", "-b", "main")
        g("commit", "-q", "--allow-empty", "-m", "one", "-m", "Reviewed-by: Bob Smith")
        r = run("audit-history", repo, "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("trailer", r.stdout)

    def test_scan_finds_forbidden_term_in_a_file_name(self):
        (self.src / "acme-corp-notes.md").write_text("hello\n")
        r = run("scan", self.src, "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout); self.assertIn("file name", r.stdout)

    def test_scan_finds_newer_token_shapes(self):
        samples = ["github" + "_pat_" + "A1" * 20, "gh" + "o_" + "a1B2" * 9, "sk" + "-proj-" + "Ab3_" * 12]
        for token in samples:
            (self.src / "main.py").write_text("key = %r\n" % token)
            r = run("scan", self.src, "--config", self.cfg)
            self.assertEqual(r.returncode, 1, (token, r.stdout)); self.assertIn("secret-looking", r.stdout)

    @unittest.skipIf(os.name == "nt", "the fake gitleaks is a shell script")
    def test_export_shows_why_gitleaks_failed(self):
        fake = self.d / "bin"; fake.mkdir()
        (fake / "gitleaks").write_text("#!/bin/sh\necho 'Error: unknown command \"git\" for \"gitleaks\"' >&2\nexit 1\n")
        (fake / "gitleaks").chmod(0o755)
        r = subprocess.run([sys.executable, str(BIN), "export", str(self.src), str(self.d / "out"), "--config", str(self.cfg)],
                           capture_output=True, text=True, env={**os.environ, "PATH": f"{fake}{os.pathsep}{os.environ['PATH']}"})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("unknown command", r.stderr); self.assertIn("gitleaks failed or found something", r.stderr)

    def test_export_refuses_destination_inside_source(self):
        dest = self.src / "out"; dest.mkdir()
        r = run("export", self.src, dest, "--config", self.cfg)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual(list(dest.iterdir()), [])


    def test_exclude_with_a_trailing_slash_leaves_the_folder_out(self):
        (self.src / "private").mkdir(); (self.src / "private" / "n.txt").write_text("mail bob@corp.test\n")
        self.cfg.write_text(json.dumps({"exclude": ["private/"]}))
        dest = self.d / "out"
        r = run("export", self.src, dest, "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertFalse((dest / "private").exists())

    def test_exclude_pattern_that_can_never_match_is_an_error(self):
        for pattern in ("private/*", "a/b", "/private", "./private", "/", "", ".."):
            with self.subTest(pattern):
                self.cfg.write_text(json.dumps({"exclude": [pattern]}))
                dest = self.d / "out"
                r = run("export", self.src, dest, "--config", self.cfg)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("exclude", r.stderr); self.assertFalse(dest.exists())


    def test_scan_finds_stripe_and_slack_keys(self):
        for token in ("sk" + "_live_" + "a1B2" * 6, "rk" + "_live_" + "a1B2" * 6, "xo" + "xb-" + "1234567890-" * 2 + "a1B2" * 6, "xo" + "xp-" + "1234567890-" * 3 + "a1b2" * 8):
            with self.subTest(token[:8]):
                (self.src / "main.py").write_text("key = %r\n" % token)
                r = run("scan", self.src, "--config", self.cfg)
                self.assertEqual(r.returncode, 1, r.stdout); self.assertIn("secret-looking", r.stdout)

    def test_scan_finds_a_pgp_private_key(self):
        for kind, rc in (("PGP PRIV" + "ATE KEY BLOCK", 1), ("OPENSSH PRIV" + "ATE KEY", 1), ("PGP PUBLIC KEY BLOCK", 0), ("PGP MESSAGE", 0)):
            with self.subTest(kind):
                (self.src / "k.asc").write_text("-----BEGIN " + kind + "-----\n")
                self.assertEqual(run("scan", self.src, "--config", self.cfg).returncode, rc)

    def scan_line(self, line, *cfg):
        (self.src / "a.txt").write_text(line + "\n", encoding="utf-8")
        return run("scan", self.src, "--config", *(cfg or (self.cfg,)))

    def test_accents_do_not_hide_a_home_folder_or_an_address(self):
        users, home = "/Us" + "ers/", "/ho" + "me/"
        bad = [(users + "\u00c1lvaro/x", "path"), (home + "\u00e1ngel/x", "path"), (home + "\u00f1andu", "path"), (home + "\u0438\u0432\u0430\u043d/x", "path"), ('"' + home + '\\u00e1ngel"', "path"),
               ("jos\u00e9@corp.test", "e-mail"), ("jose\u0301@corp.test", "e-mail"), ("bob@espa\u00f1a.test", "e-mail"), ("\u1f00\u03bb\u03c6\u1fb3@corp.test", "e-mail"), ("jos%C3%A9@corp.test", "e-mail"), ("\u8054\u7cfbbob@corp.test", "e-mail"), ("2\u00d7bob@corp.test", "e-mail")]
        for line, what in bad:
            with self.subTest(line):
                r = self.scan_line(line); self.assertEqual(r.returncode, 1, r.stdout); self.assertIn(what, r.stdout)
        good = ("jane@example.com", "\u8054\u7cfbjane@example.com", "2\u00d7jane@example.com", "caf\u00e9 @ 3.50 cada uno", "GET /users/\u00e1ngel", "\u5728 " + home + "\u4e0b\u9762", home + "\u2026", "\u8c22\u8c22@bob.smith", "\u00e1@2x.png")
        for line in good:
            with self.subTest(line):
                r = self.scan_line(line); self.assertEqual(r.returncode, 0, r.stdout)

    def test_an_allowed_address_with_an_accent_is_allowed_in_both_forms(self):
        for one, two in (("jos\u00e9@corp.test", "jose\u0301@corp.test"), ("jose\u0301@corp.test", "jos\u00e9@corp.test")):
            cfg = self.d / "allowed.json"; cfg.write_text(json.dumps({"allowed_emails": [one]}))
            for line in (one, two, two.upper()):
                r = self.scan_line(line, cfg); self.assertEqual(r.returncode, 0, ascii(line) + r.stdout)

    def test_a_longer_address_in_a_file_name_is_not_the_allowed_one(self):
        for name, n in (("jane@example.company.txt", 1), ("jos\u00e9@corp.test.txt", 1), ("jane@example.com.txt", 0), ("jane@example.com-notes.txt", 0), ("jane@example.com_1.txt", 0)):
            with self.subTest(name):
                f = self.src / name; f.write_text("x\n"); r = run("scan", self.src, "--config", self.cfg); f.unlink()
                self.assertEqual(r.returncode, 0, r.stdout); self.assertEqual(r.stderr.count("e-mail address in file name"), n, r.stderr)

    def test_placeholders_and_similar_names_are_not_secrets(self):
        (self.src / "main.py").write_text("\n".join(["sk" + "_test_" + "a1B2" * 6, "ta" + "sk" + "_live_" + "a1B2" * 6, "sk" + "_live_...", "xo" + "xb-your-bot-token-goes-here-please"]) + "\n")
        r = run("scan", self.src, "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout)

    @unittest.skipIf(os.name == "nt", "needs symbolic links")
    def test_says_when_gitleaks_is_missing(self):
        only_git = self.d / "bin"; only_git.mkdir(); (only_git / "git").symlink_to(shutil.which("git"))
        (self.src / "main.py").write_text('password = "hunter2"\n')
        for args in (("scan", self.src), ("export", self.src, self.d / "out")):
            with self.subTest(args[0]):
                r = subprocess.run([sys.executable, str(BIN), *map(str, args), "--config", str(self.cfg)], capture_output=True, text=True, env={**os.environ, "PATH": str(only_git)})
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("gitleaks is not installed", r.stderr)

    def test_scan_says_that_it_does_not_know_every_secret(self):
        self.assertIn("only looked for", run("scan", self.src, "--config", self.cfg).stderr)


    def test_export_names_files_that_were_copied_but_not_committed(self):
        (self.src / "build").mkdir(); (self.src / "build" / "keep.js").write_text("1\n"); (self.src / "a\u00f1o.txt").write_text("x\n")
        (self.src / ".gitignore").write_text("build/\na*o.txt\n")
        r = run("export", self.src, self.d / "out", "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("copied but not committed", r.stderr); self.assertIn("build/", r.stderr); self.assertIn("a\u00f1o.txt", r.stderr)
        self.assertNotIn("main.py", r.stderr)


    def test_git_and_env_are_left_out_in_any_capitals(self):
        old = self.src / ".GIT"; old.mkdir(); (old / "old-history-marker").write_text("x")
        (self.src / "sub").mkdir()
        for name in (".ENV", "sub/.Env"): (self.src / name).write_text("DB_PASSWORD=synthetic-value\n")
        (self.src / "env").write_text("x\n"); (self.src / "git").write_text("x\n")  # only similar names
        dest = self.d / "out"; r = run("export", self.src, dest, "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sorted(x.relative_to(dest).as_posix() for x in dest.rglob("*") if ".git" not in x.relative_to(dest).parts), ["env", "git", "main.py", "sub"])
        self.assertFalse((dest / ".git" / "old-history-marker").exists())

    def test_export_says_what_a_hook_changed_in_the_commit(self):
        bodies = {"message": "printf 'private-branch: Initial release\\n' > \"$1\"", "files": "echo x > extra.txt; git add extra.txt", "nothing": "true"}
        for name, body in bodies.items():
            with self.subTest(name):
                hooks = self.d / name; hooks.mkdir()
                hook = hooks / ("commit-msg" if name == "message" else "pre-commit"); hook.write_text("#!/bin/sh\n" + body + "\n"); hook.chmod(0o755)
                conf = self.d / (name + ".conf"); conf.write_text(f'[core]\n\thooksPath = "{hooks.as_posix()}"\n')
                r = subprocess.run([sys.executable, str(BIN), "export", str(self.src), str(self.d / ("out-" + name)), "--config", str(self.cfg)], capture_output=True, text=True, env={**os.environ, "GIT_CONFIG_GLOBAL": str(conf)})
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual("not your commit_message: private-branch" in r.stderr, name == "message", r.stderr)
                self.assertEqual("changed after the scan: extra.txt" in r.stderr, name == "files", r.stderr)

    def test_export_fails_if_its_own_commit_does_not_pass_the_audit(self):
        hooks = self.d / "hooks"; hooks.mkdir()
        (hooks / "commit-msg").write_text("#!/bin/sh\nprintf '\\nReviewed-by: Bob\\n' >> \"$1\"\n"); (hooks / "commit-msg").chmod(0o755)
        conf = self.d / "gitconfig"; conf.write_text(f'[core]\n\thooksPath = "{hooks.as_posix()}"\n')
        cfg = self.d / "message.json"; cfg.write_text(json.dumps({**json.loads(self.cfg.read_text()), "commit_message": "Initial release\n\nReviewed-by: Bob"}))
        for name, config, env in (("hook", self.cfg, {"GIT_CONFIG_GLOBAL": str(conf)}), ("message", cfg, {})):
            with self.subTest(name):
                dest = self.d / ("out-" + name)
                r = subprocess.run([sys.executable, str(BIN), "export", str(self.src), str(dest), "--config", str(config)], capture_output=True, text=True, env={**os.environ, **env})
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("trailer", r.stdout)
                self.assertNotIn("exported", r.stdout); self.assertIn(str(dest), r.stderr); self.assertTrue((dest / "main.py").exists())


    def test_audit_history_checks_branches_that_only_exist_on_the_remote(self):
        repo = self.d / "repo"; repo.mkdir()
        def g(name, *a):
            subprocess.run(["git", "-C", str(repo), "-c", f"user.name={name}", "-c", "user.email=jane@example.com", *a], check=True, capture_output=True)
        g("Jane Doe", "init", "-q", "-b", "main"); g("Jane Doe", "commit", "-q", "--allow-empty", "-m", "one")
        g("Jane Doe", "switch", "-q", "-c", "side"); g("Someone Else", "commit", "-q", "--allow-empty", "-m", "two"); g("Jane Doe", "switch", "-q", "main")
        subprocess.run(["git", "clone", "-q", str(repo), str(self.d / "clone")], check=True, capture_output=True)
        r = run("audit-history", self.d / "clone", "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("author/committer differs", r.stdout)


    @unittest.skipIf(os.name == "nt", "the fake gitleaks is a shell script")
    def test_export_says_that_the_copy_stays_when_gitleaks_finds_something(self):
        fake = self.d / "bin"; fake.mkdir(); (fake / "gitleaks").write_text("#!/bin/sh\nexit 1\n"); (fake / "gitleaks").chmod(0o755)
        dest = self.d / "out"
        r = subprocess.run([sys.executable, str(BIN), "export", str(self.src), str(dest), "--config", str(self.cfg)],
                           capture_output=True, text=True, env={**os.environ, "PATH": f"{fake}{os.pathsep}{os.environ['PATH']}"})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn(f"the copy was left at {dest}", r.stderr); self.assertTrue((dest / "main.py").exists())


    def test_export_explains_a_commit_that_git_refuses(self):
        (self.d / "empty").mkdir(); (self.src / ".gitignore").write_text("*\n")
        for name in ("empty", "src"):  # no files at all; all of them ignored
            with self.subTest(name):
                r = run("export", self.d / name, self.d / ("out-" + name), "--config", self.cfg)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertNotIn("Traceback", r.stderr)
                self.assertIn("git commit failed: ", r.stderr); self.assertIn("the copy was left at", r.stderr)

    def test_name_that_git_trims_passes_its_own_audit(self):
        for i, name in enumerate(("Jane Doe Jr.", "Jane Doe,", '"Jane Doe"')):  # old versions of Git also trim the dot
            with self.subTest(name):
                self.cfg.write_text(json.dumps({"author_name": name, "author_email": "jane@example.com"}))
                r = run("export", self.src, self.d / f"out{i}", "--config", self.cfg)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_exclude_pattern_that_left_nothing_out_gives_a_warning(self):
        for folder in ("private", "node_modules/Private"):  # the second one is already out: it does not make "Private" useful
            (self.src / folder).mkdir(parents=True); (self.src / folder / "n.txt").write_text("x\n")
        for i, pattern in enumerate(("Private", "privte", "private ", "!private")):
            with self.subTest(pattern):
                self.cfg.write_text(json.dumps({"exclude": ["node_modules", pattern]}))
                for args in (("scan", self.src), ("export", self.src, self.d / f"out{i}")):
                    r = run(*args, "--config", self.cfg)
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn(f"'{pattern}' matched nothing", r.stderr)

    def test_useful_and_built_in_patterns_give_no_warning(self):
        (self.src / "private").mkdir(); (self.src / "private" / "n.txt").write_text("x\n")
        self.cfg.write_text(json.dumps({"exclude": ["private/", "node_modules", "*.log"]}))
        example = Path(__file__).resolve().parent.parent / "examples" / "prep.example.json"
        for cfg in (self.cfg, example):
            self.assertNotIn("matched nothing", run("scan", self.src, "--config", cfg).stderr)

    def test_environment_files_are_named(self):
        for name in (".env.local", ".env.production", "prod.env", ".envrc", ".ENV.local"):
            with self.subTest(name):
                p = self.src / name; p.write_text("DB_PASSWORD=synthetic-value\n")
                for args in (("scan", self.src), ("export", self.src, self.d / f"out{len(list(self.d.iterdir()))}")):
                    r = run(*args, "--config", self.cfg)
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertRegex(r.stderr, "environment file.*: " + re.escape(name))
                p.unlink()
        for name in (".env.example", ".env.sample", "example.env", "environment.md"): (self.src / name).write_text("DB_PASSWORD=\n")
        (self.src / ".env").write_text("DB_PASSWORD=synthetic-value\n")  # never exported
        self.assertNotIn("environment file", run("scan", self.src, "--config", self.cfg).stderr)

    def make_history(self, name="Jane Doe"):
        repo = self.d / "repo"; repo.mkdir()
        def g(who, *a):
            return subprocess.run(["git", "-C", str(repo), "-c", f"user.name={who}", "-c", "user.email=jane@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
        g(name, "init", "-q", "-b", "main"); g(name, "commit", "-q", "--allow-empty", "-m", "one"); g("Jane Doe", "commit", "-q", "--allow-empty", "-m", "two")
        return repo, g

    def test_audit_history_refuses_a_shallow_clone(self):
        repo, _ = self.make_history("Someone Else")
        subprocess.run(["git", "clone", "-q", "--depth", "1", repo.as_uri(), str(self.d / "clone")], check=True, capture_output=True)
        r = run("audit-history", self.d / "clone", "--config", self.cfg)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr); self.assertIn("--unshallow", r.stderr); self.assertNotIn("history clean", r.stdout)
        subprocess.run(["git", "-C", str(self.d / "clone"), "fetch", "-q", "--unshallow"], check=True, capture_output=True)
        r = run("audit-history", self.d / "clone", "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("author/committer differs", r.stdout)

    def test_audit_history_reads_the_commits_that_git_replace_hides(self):
        repo, g = self.make_history("Someone Else")
        old = g("Jane Doe", "rev-parse", "HEAD~1"); tree = g("Jane Doe", "rev-parse", "HEAD~1^{tree}")
        g("Jane Doe", "replace", old, g("Jane Doe", "commit-tree", tree, "-m", "one"))
        r = run("audit-history", repo, "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("author/committer differs", r.stdout); self.assertIn("refs/replace, which are not checked", r.stderr)

    def test_audit_history_reads_the_commits_of_git_notes(self):
        repo, g = self.make_history(); self.assertNotIn("refs/replace", run("audit-history", repo, "--config", self.cfg).stderr)
        g("Jane Doe", "notes", "add", "-m", "note"); self.assertEqual(run("audit-history", repo, "--config", self.cfg).returncode, 0)
        g("Other", "notes", "--ref", "team/review", "add", "-m", "note")
        r = run("audit-history", repo, "--config", self.cfg); self.assertEqual(r.returncode, 1, r.stdout); self.assertIn("author/committer differs", r.stdout)

    def test_audit_history_leaves_a_stash_alone(self):
        repo, g = self.make_history(); (repo / "a").write_text("x"); g("Jane Doe", "add", "a"); g("Other", "stash")  # never pushed
        r = run("audit-history", repo, "--config", self.cfg); self.assertEqual(r.returncode, 0, r.stdout)

    def test_audit_finds_a_coauthor_line_used_as_the_subject(self):
        repo, g = self.make_history()
        for ok in ("docs: how to write co-authored-by lines", "sort-by: accept a list", "ask jane@example.com"): g("Jane Doe", "commit", "-q", "--allow-empty", "-m", ok)
        r = run("audit-history", repo, "--config", self.cfg); self.assertEqual(r.returncode, 0, r.stdout)
        for n, bad in enumerate(("Co-" + "authored-by: X <x@corp.test>", "signed-off-by : X <x@corp.test>"), 1):
            g("Jane Doe", "commit", "-q", "--allow-empty", "-m", bad)
            r = run("audit-history", repo, "--config", self.cfg); self.assertEqual(r.returncode, 1, bad); self.assertEqual(r.stdout.count("co-author line"), n, r.stdout)

    def test_audit_history_reads_annotated_tags(self):
        repo, g = self.make_history()
        g("Jane Doe", "tag", "light"); g("Jane Doe", "tag", "-a", "good", "-m", "release")
        r = run("audit-history", repo, "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        g("Someone Else", "tag", "-a", "v1", "-m", "release"); g("Jane Doe", "tag", "-a", "v2", "-m", "for acme-corp")
        r = run("audit-history", repo, "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("v1 tagger differs", r.stdout); self.assertIn("v2 forbidden term", r.stdout)

    def test_a_git_dir_in_the_environment_is_ignored(self):
        repo, g = self.make_history("Someone Else"); before = g("Jane Doe", "rev-parse", "HEAD")
        env = {**os.environ, "GIT_DIR": str(repo / ".git")}  # Git sets it for its hooks
        dest = self.d / "out"
        r = subprocess.run([sys.executable, str(BIN), "export", str(self.src), str(dest), "--config", str(self.cfg)], capture_output=True, text=True, env=env)
        self.assertEqual(g("Jane Doe", "rev-parse", "HEAD"), before, "export wrote into the other repository")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertTrue((dest / ".git").is_dir())
        r = subprocess.run([sys.executable, str(BIN), "audit-history", str(dest), "--config", str(self.cfg)], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_other_git_variables_of_a_hook_are_ignored(self):
        repo, g = self.make_history(); index = repo / ".git" / "index"; before = index.read_bytes() if index.exists() else None
        for i, extra in enumerate(({"GIT_INDEX_FILE": str(index)}, {"GIT_ALTERNATE_OBJECT_DIRECTORIES": str(self.d / "warm" / ".git" / "objects")}, {"GIT_AUTHOR_DATE": "2001-02-03T04:05:06Z", "GIT_COMMITTER_DATE": "2001-02-03T04:05:06Z"})):
            with self.subTest(list(extra)[0]):
                if i == 1: run("export", self.src, self.d / "warm", "--config", self.cfg)  # a repository that already has the same objects
                dest = self.d / f"out{i}"
                r = subprocess.run([sys.executable, str(BIN), "export", str(self.src), str(dest), "--config", str(self.cfg)], capture_output=True, text=True, env={**os.environ, **extra})
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertEqual(index.read_bytes() if index.exists() else None, before)
                out = lambda *a: subprocess.run(["git", "-C", str(dest), *a], capture_output=True, text=True)
                self.assertEqual(out("ls-files").stdout, "main.py\n"); self.assertEqual(out("fsck", "--full").returncode, 0); self.assertNotIn("2001", out("log", "--format=%ad %cd").stdout)

    def test_variables_that_name_another_repository_are_ignored(self):
        repo, g = self.make_history("Someone Else"); state = lambda: (g("Jane Doe", "rev-parse", "HEAD"), g("Jane Doe", "status", "--porcelain")); before = state()
        git_dir = str(repo / ".git")
        for i, extra in enumerate(({"GIT_WORK_TREE": str(repo)}, {"GIT_DIR": git_dir, "GIT_WORK_TREE": str(repo)}, {"GIT_COMMON_DIR": git_dir}, {"GIT_OBJECT_DIRECTORY": str(repo / ".git" / "objects")})):
            with self.subTest(list(extra)):
                dest, call = self.d / f"out{i}", lambda *a: subprocess.run([sys.executable, str(BIN), *map(str, a), "--config", str(self.cfg)], capture_output=True, text=True, env={**os.environ, **extra})
                r = call("export", self.src, dest); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertEqual(state(), before)
                self.assertEqual(subprocess.run(["git", "-C", str(dest), "ls-files"], capture_output=True, text=True).stdout, "main.py\n")
                r = call("audit-history", dest); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                r = call("audit-history", repo); self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    @unittest.skipIf(os.name == "nt", "the hook is a shell script")
    def test_export_from_a_real_hook_leaves_that_repository_alone(self):
        repo, g = self.make_history(); (repo / "private.txt").write_text("one\n"); g("Jane Doe", "add", "-A"); g("Jane Doe", "commit", "-q", "-m", "three")
        hook = repo / ".git" / "hooks" / "pre-commit"; hook.parent.mkdir(exist_ok=True)
        hook.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{BIN}" export "{self.src}" "{self.d}/out" --config "{self.cfg}" >"{self.d}/log" 2>&1\n'); hook.chmod(0o755)
        (repo / "private.txt").write_text("two\n"); g("Jane Doe", "commit", "-q", "-a", "-m", "four")  # -a: the hook gets GIT_INDEX_FILE
        self.assertIn("exported", (self.d / "log").read_text())
        self.assertEqual(g("Jane Doe", "log", "--format=%s").split(), ["four", "three", "two", "one"]); self.assertEqual(g("Jane Doe", "show", "--format=", "--name-only").split(), ["private.txt"])
        out = lambda *a: subprocess.run(["git", "-C", str(self.d / "out"), *a], capture_output=True, text=True).stdout
        self.assertEqual(out("ls-files"), "main.py\n"); self.assertEqual(out("log", "--format=%s"), "Initial release\n")

    def test_accents_match_in_both_unicode_forms(self):
        nfc, nfd = "Garc\u00eda", "Garci\u0301a"
        for term, text in ((nfc, nfd), (nfd, nfc), (nfc, nfd.upper())):
            self.cfg.write_text(json.dumps({"forbidden_terms": [term]}))
            for name, body in (("notes.txt", f"client {text}\n"), (f"{text}.txt", "x\n")):
                with self.subTest(term=ascii(term), name=ascii(name)):
                    p = self.src / name; p.write_text(body, encoding="utf-8")
                    dest = self.d / "out"
                    r = run("export", self.src, dest, "--config", self.cfg)
                    self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("forbidden term", r.stdout); self.assertFalse(dest.exists())
                    p.unlink()

    def test_exclude_matches_in_both_unicode_forms(self):
        nfc, nfd = "Informaci\u00f3n", "Informacio\u0301n"
        for i, (pattern, folder) in enumerate(((nfc, nfd), (nfd, nfc))):
            with self.subTest(ascii(pattern)):
                p = self.src / folder; p.mkdir(); (p / "n.txt").write_text("mail bob@corp.test\n")
                self.cfg.write_text(json.dumps({"exclude": [pattern]}))
                dest = self.d / f"out{i}"
                r = run("export", self.src, dest, "--config", self.cfg)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertNotIn("matched nothing", r.stderr)
                self.assertEqual([x.name for x in dest.iterdir() if x.name != ".git"], ["main.py"])
                shutil.rmtree(p)

    def test_forbidden_terms_match_text_copied_from_a_document(self):
        self.cfg.write_text(json.dumps({"forbidden_terms": ["Acme Office", "Stra\u00dfe"]}))
        for text in ("Acme\u00a0Office", "Acme O\ufb03ce", "Acme  Of\u00adfice", "Ac\u200bme Office", "STRASSE"):
            with self.subTest(ascii(text)):
                (self.src / "notes.txt").write_text(text + "\n", encoding="utf-8")
                self.assertEqual(run("scan", self.src, "--config", self.cfg).returncode, 1)

    def test_folding_never_hides_a_term_that_a_plain_search_finds(self):
        repo, g = self.make_history(); tree, who = g("Jane Doe", "rev-parse", "HEAD^{tree}"), "Jane Doe <jane@example.com> 1700000000 +0000"
        cases = [("Y\u0131ld\u0131z", "Informe de YILDIZ"), ("istanbul ltd", "\u0130stanbul Ltd"), ("istanbul ltd", "I\u0307STANBUL LTD"), ("\u0130stanbul", "istanbul"),
                 ("jose", "from jose\u0301 with"), ("\u304b", "\u304b\u3099"), ("stra\u00dfe", "STRASSE"), ("\u03bf\u03b4\u03bf\u03c2", "\u039f\u0394\u039f\u03a3")]
        for term, text in cases:
            with self.subTest(ascii(term) + " in " + ascii(text)):
                self.cfg.write_text(json.dumps({"forbidden_terms": [term]}))
                for name, content in (("a.txt", text), (text + ".txt", "x")):
                    p = self.src / name; p.write_text(content + "\n", encoding="utf-8")
                    r = run("scan", self.src, "--config", self.cfg); p.unlink()
                    self.assertEqual(r.returncode, 1, r.stdout); self.assertIn("in file name" if content == "x" else "a.txt:1: forbidden term", r.stdout)
                # byte by byte: on macOS, Git joins an accent to its letter when it gets the message with -m
                g("Jane Doe", "update-ref", "refs/heads/case", self.raw_object(repo, "commit", f"tree {tree}\nauthor {who}\ncommitter {who}\n\n{text}\n".encode())); r = run("audit-history", repo, "--config", self.cfg)
                self.assertEqual(r.returncode, 1, r.stdout); self.assertIn("forbidden term in message", r.stdout)
        self.cfg.write_text(json.dumps({"forbidden_terms": ["Y\u0131ld\u0131z", "jose"]}))
        (self.src / "a.txt").write_text("yildirim, jos, y\u0131l\n", encoding="utf-8")
        r = run("scan", self.src, "--config", self.cfg); self.assertEqual(r.returncode, 0, r.stdout)

    def test_audit_matches_terms_in_both_unicode_forms(self):
        repo, g = self.make_history(); g("Jane Doe", "commit", "-q", "--allow-empty", "-m", "for Garci\u0301a")
        self.cfg.write_text(json.dumps({**json.loads(self.cfg.read_text()), "forbidden_terms": ["Garc\u00eda"]}))
        r = run("audit-history", repo, "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("forbidden term", r.stdout)

    def test_name_that_differs_from_a_pattern_only_in_capitals_gives_a_warning(self):
        for folder in ("docs/private", "Private"):  # the first one makes the pattern useful
            (self.src / folder).mkdir(parents=True); (self.src / folder / "n.txt").write_text("x\n")
        self.cfg.write_text(json.dumps({"exclude": ["private"]}))
        for args in (("scan", self.src), ("export", self.src, self.d / "out")):
            r = run(*args, "--config", self.cfg)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("differ from exclude pattern 'private': Private", r.stderr)

    def test_config_that_would_be_partly_ignored_is_an_error(self):
        for text in ('{"excludes": ["private/"]}', '{"Exclude": ["private"]}', '{"forbidden-terms": ["x"]}', '{"forbidden_term": ["x"]}',
                     '{"exclude": ["private"], "exclude": ["dist"]}', '{"forbidden_terms": [""]}', '{"forbidden_terms": [" "]}'):
            with self.subTest(text):
                self.cfg.write_text(text); dest = self.d / "out"
                r = run("export", self.src, dest, "--config", self.cfg)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr); self.assertNotIn("Traceback", r.stderr); self.assertFalse(dest.exists())

    def test_a_space_at_an_end_of_a_forbidden_term_is_the_end_of_a_word(self):
        repo, g = self.make_history(); tree, who = g("Jane Doe", "rev-parse", "HEAD^{tree}"), "Jane Doe <jane@example.com> 1700000000 +0000"
        for term, text, code in (("acme-corp ", "(acme-corp)", 1), (" ai ", "use ai now", 1), (" ai ", "AI", 1), (" ai ", "(ai)", 1), (" ai ", "use\u00a0AI, now", 1), (" ai ", "he said it", 0),
                                 (" ai ", "aid", 0), (" ai", "aid", 1), (" ai", "bonsai", 0), ("ai ", "bonsai", 1), (" garc\u00eda ", "de garci\u0301a, s", 1), ("ai", "said", 1)):
            with self.subTest(term=term, text=text):
                self.cfg.write_text(json.dumps({"forbidden_terms": [term]})); (self.src / "a.txt").write_text(text + "\n", encoding="utf-8")
                r = run("scan", self.src, "--config", self.cfg); self.assertEqual(r.returncode, code, r.stdout + r.stderr)
                g("Jane Doe", "update-ref", "refs/heads/case", self.raw_object(repo, "commit", f"tree {tree}\nauthor {who}\ncommitter {who}\n\n{text}\n".encode()))
                r = run("audit-history", repo, "--config", self.cfg); self.assertEqual(r.returncode, code, r.stdout + r.stderr)

    def test_config_is_read_as_utf_8_in_any_locale(self):
        self.cfg.write_text(json.dumps({"forbidden_terms": ["Garc\u00eda"]}, ensure_ascii=False), encoding="utf-8")
        (self.src / "a.txt").write_text("Garc\u00eda\n", encoding="utf-8")
        r = subprocess.run([sys.executable, "-X", "utf8=0", str(BIN), "scan", str(self.src), "--config", str(self.cfg)], capture_output=True, env={**os.environ, "LC_ALL": "C", "PYTHONCOERCECLOCALE": "0", "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertNotIn(b"Traceback", r.stderr)

    def raw_object(self, repo, kind, data):
        """An object written byte by byte: git commit would repair some of these, and without --literally Git refuses a null byte."""
        return subprocess.run(["git", "-C", str(repo), "hash-object", "--literally", "-t", kind, "-w", "--stdin"], input=data, check=True, capture_output=True).stdout.decode().strip()

    def test_audit_history_never_calls_clean_a_message_it_cannot_read(self):
        self.cfg.write_text(json.dumps({"author_name": "Jane Doe", "author_email": "jane@example.com", "forbidden_terms": ["Garc\u00eda", "\u0420\u043e\u043c\u0430\u0448\u043a\u0430", "\u82b1\u5c4b", "\u4e2d\u56fd\u9879\u76ee"]}))
        repo, g = self.make_history(); tree = g("Jane Doe", "rev-parse", "HEAD^{tree}")
        who = b"Jane Doe <jane@example.com> 1700000000 +0000"
        term, other = "for Garc\u00eda\n", "for Pe\u00f1a\n"
        cases = [  # encoding header, message, settings of the repository, what the audit says
            ("ISO-8859-1", term.encode("latin-1"), {}, "forbidden term"),
            ("ISO-8859-1", term.encode("latin-1"), {"i18n.commitEncoding": "ISO-8859-1"}, "forbidden term"),
            ("", term.encode("utf-8"), {"i18n.logOutputEncoding": "ISO-8859-1"}, "forbidden term"),
            ("", term.encode("latin-1"), {}, "forbidden term"),
            ("", other.encode("latin-1"), {}, "cannot be read"),
            ("ISO-8859-1", term.encode("utf-8"), {}, "forbidden term"),
            ("UTF-8", term.encode("latin-1"), {}, "forbidden term"),
            ("KOI8-R", term.encode("latin-1"), {}, "forbidden term"),
            ("X-NONE", term.encode("latin-1"), {}, "forbidden term"),
            ("X-NONE", other.encode("latin-1"), {}, "cannot be read"),
            ("ISO-8859-1", "for \u82b1\u5c4b Garc\u00eda\n".encode("utf-8"), {}, "forbidden term"),
            *((declared, "for \u0420\u043e\u043c\u0430\u0448\u043a\u0430\n".encode(real), settings, "forbidden term") for real in ("koi8-r", "cp1251", "iso8859-5")
              for declared in ("", "ISO-8859-1") for settings in ({}, {"i18n.commitEncoding": "ISO-8859-1"})),
            *((declared, "for \u82b1\u5c4b\n".encode(real), {}, "forbidden term") for real in ("shift_jis", "euc_jp", "iso2022_jp", "gb18030", "utf-7", "hz") for declared in ("", "ISO-8859-1")),
            ("Shift_JIS", b"broken \x81\n", {}, "cannot be read"),
            # only ASCII bytes, so they always look like good UTF-8. Python does not know the first encodings, and Git only in some systems
            *((declared, b"fix \x1b$)A\x0eVP9zOnD?\x0f now\n", {}, "problem(s)") for declared in ("ISO-2022-CN", "iso-2022-cn", "ISO-2022-CN-EXT", "ISO-8859-1", "X-NONE", "")),
            ("JAVA", b"fix \\u4e2d\\u56fd\\u9879\\u76ee now\n", {}, "problem(s)"),
            ("ISO-2022-JP", b"broken \x1b$(D0!\x1b(B\n", {}, "cannot be read"),
            ("X-NONE", b"plain\n", {}, "cannot be read"),
            ("EUC-JP", "for \u00d1u\n".encode("utf-8"), {}, "cannot be read"),
            *((declared, "for \u82b1\u5c4b\n".encode(real), {}, "forbidden term") for real in ("utf-16-le", "utf-16-be", "utf-32-le", "utf-32-be") for declared in ("", real[:6], "UCS-2")),
            ("ISO-2022-JP", "for \u65e5\u672c\n".encode("iso2022_jp"), {}, None),
            ("", b"\x1b[31mred\x1b[0m\n", {}, None),
            ("ISO-8859-1", other.encode("latin-1"), {}, None),
            ("KOI8-R", "\u0420\u043e\u043c\u0430\n".encode("koi8-r"), {}, None),
            ("", other.encode("utf-8"), {"i18n.commitEncoding": "ISO-8859-1"}, None),
        ]
        for n, (enc, message, settings, expected) in enumerate(cases):
            with self.subTest(enc=enc, message=message, settings=settings):
                header = b"encoding " + enc.encode() + b"\n" if enc else b""
                g("Jane Doe", "update-ref", "refs/heads/case", self.raw_object(repo, "commit", b"tree " + tree.encode() + b"\nauthor " + who + b"\ncommitter " + who + b"\n" + header + b"\n" + message))
                for k, v in settings.items(): g("Jane Doe", "config", k, v)
                r = run("audit-history", repo, "--config", self.cfg)
                for k in settings: g("Jane Doe", "config", "--unset", k)
                self.assertNotIn("Traceback", r.stderr)
                self.assertEqual(r.returncode, 1 if expected else 0, r.stdout + r.stderr); self.assertIn(expected or "history clean", r.stdout)

    def test_audit_history_compares_the_identity_of_a_commit_as_it_is(self):
        repo, g = self.make_history(); head, tree = g("Jane Doe", "rev-parse", "HEAD"), g("Jane Doe", "rev-parse", "HEAD^{tree}")
        def audit(configured, name, email="jane@example.com"):
            self.cfg.write_text(json.dumps({"author_name": configured, "author_email": "jane@example.com"}))
            who = f"{name} <{email}> 1700000000 +0000"
            for ref in ("refs/heads/main", "refs/heads/case"): g("Jane Doe", "update-ref", ref, self.raw_object(repo, "commit", f"tree {tree}\nauthor {who}\ncommitter {who}\n\none\n".encode()))
            g("Jane Doe", "update-ref", "refs/tags/v1", self.raw_object(repo, "tag", f"object {head}\ntype commit\ntag v1\ntagger {who}\n\nrelease\n".encode()))
            g("Jane Doe", "update-ref", "refs/heads/main", "refs/heads/case")
            r = run("audit-history", repo, "--config", self.cfg); self.assertEqual(r.stderr, "")
            return r.stdout
        for name, email in (("Jane Doe.", "jane@example.com"), ("Jane Doe", "jane@example.com."), ('"Jane Doe"', "jane@example.com")):
            out = audit("Jane Doe", name, email); self.assertIn("author/committer differs", out, name); self.assertIn("v1 tagger differs", out, name)
        # the tag points to a commit of Jane Doe, so for the others only the tag and the new commit are looked at
        for configured, name in (("Jane Doe Jr.", "Jane Doe Jr."), ("Jane Doe Jr.", "Jane Doe Jr"), (" Jane Doe Jr., ", "Jane Doe Jr."), (" Jane Doe, ", "Jane Doe")):
            out = audit(configured, name); new = g("Jane Doe", "rev-parse", "--short=8", "main")
            self.assertNotIn(f"{new} author/committer differs", out, name); self.assertNotIn("tagger differs", out, name)

    @unittest.skipIf(os.name == "nt", "the fake gpg is a shell script")
    def test_audit_history_does_not_depend_on_log_show_signature(self):
        repo, g = self.make_history(); tree, who = g("Jane Doe", "rev-parse", "HEAD^{tree}"), "Jane Doe <jane@example.com> 1700000000 +0000"
        gpg = self.d / "gpg"; gpg.write_text("#!/bin/sh\necho 'gpg: Good signature from Somebody' >&2\necho '[GNUPG:] GOODSIG 1 Somebody'\n"); gpg.chmod(0o755)
        g("Jane Doe", "config", "gpg.program", str(gpg)); g("Jane Doe", "config", "log.showSignature", "true")
        signature = "gpgsig -----BEGIN PGP SIGNATURE-----\n \n x\n -----END PGP SIGNATURE-----\n"
        for message, code, expected in (("one", 0, "history clean"), ("for acme-corp", 1, "forbidden term in message")):
            g("Jane Doe", "update-ref", "refs/heads/case", self.raw_object(repo, "commit", f"tree {tree}\nauthor {who}\ncommitter {who}\n{signature}\n{message}\n".encode()))
            self.assertIn("Good signature", g("Jane Doe", "log", "-1", "--format=%H", "case"))
            r = run("audit-history", repo, "--config", self.cfg); self.assertEqual((r.returncode, r.stderr), (code, ""), r.stdout); self.assertIn(expected, r.stdout)

    def test_a_git_setting_does_not_hide_a_trailer(self):
        repo, g = self.make_history(); tree, who = g("Jane Doe", "rev-parse", "HEAD^{tree}"), "Jane Doe <jane@example.com> 1700000000 +0000"
        for k, v, line in (("core.abbrev", "12", "Reviewed: Bob"), ("trailer.separators", "=", "Reviewed: Bob"), ("core.commentChar", "R", "Reviewed: Bob"),  # the first setting changes nothing
                           ("trailer.separators", "=", "Reviewed=Bob"), ("core.commentChar", ";", "; note\nReviewed: Bob")):  # the last two are trailers only with the setting
            with self.subTest(k, line=line):
                g("Jane Doe", "update-ref", "refs/heads/case", self.raw_object(repo, "commit", f"tree {tree}\nauthor {who}\ncommitter {who}\n\nfix\n\n{line}\n".encode()))
                g("Jane Doe", "config", k, v); r = run("audit-history", repo, "--config", self.cfg); g("Jane Doe", "config", "--unset", k)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("trailer or co-author line", r.stdout)

    def test_audit_history_reads_the_bytes_of_a_tag_message(self):
        self.cfg.write_text(json.dumps({"author_name": "Jane Doe", "author_email": "jane@example.com", "forbidden_terms": ["Garc\u00eda"]}))
        repo, g = self.make_history(); head = g("Jane Doe", "rev-parse", "HEAD")
        for text, expected in (("Garc\u00eda", "v1 forbidden term"), ("Pe\u00f1a", "v1 tag message cannot be read"), ("one\0for Garc\u00eda", "v1 forbidden term"), ("one\0two", "v1 tag message cannot be read")):
            g("Jane Doe", "update-ref", "refs/tags/v1", self.raw_object(repo, "tag", b"object " + head.encode() + b"\ntype commit\ntag v1\ntagger Jane Doe <jane@example.com> 1700000000 +0000\n\n" + text.encode("latin-1") + b"\n"))
            r = run("audit-history", repo, "--config", self.cfg); self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn(expected, r.stdout)

    def test_export_writes_utf_8_whatever_the_git_settings_say(self):
        self.cfg.write_text(json.dumps({"author_name": "Jos\u00e9 Doe", "author_email": "jane@example.com", "commit_message": "Versi\u00f3n"}))
        env = {**os.environ, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "i18n.commitEncoding", "GIT_CONFIG_VALUE_0": "ISO-8859-1"}
        r = subprocess.run([sys.executable, str(BIN), "export", str(self.src), str(self.d / "out"), "--config", str(self.cfg)], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertNotIn("changed the message", r.stderr)
        raw = subprocess.run(["git", "-C", str(self.d / "out"), "cat-file", "commit", "HEAD"], capture_output=True).stdout
        self.assertNotIn(b"\nencoding ", raw); self.assertIn("Versi\u00f3n".encode(), raw)

    def test_a_pattern_that_counts_the_two_characters_of_an_accent_still_excludes(self):
        self.cfg.write_text(json.dumps({"author_name": "Jane Doe", "author_email": "jane@example.com", "exclude": ["caf??"]}))
        (self.src / "cafe\u0301").mkdir(); (self.src / "cafe\u0301" / "a.txt").write_text("x\n")
        r = run("export", self.src, self.d / "out", "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertEqual([p.name for p in (self.d / "out").iterdir() if p.name != ".git"], ["main.py"]); self.assertNotIn("matched nothing", r.stderr)

    def test_says_when_there_is_no_config(self):
        self.assertIn("no --config", run("scan", self.src).stderr); self.assertNotIn("no --config", run("scan", self.src, "--config", self.cfg).stderr)

    def test_audit_history_reads_what_a_tag_replacement_or_a_graft_hides(self):
        repo, g = self.make_history("Someone Else")
        (repo / ".git" / "info").mkdir(exist_ok=True); (repo / ".git" / "info" / "grafts").write_text(g("Jane Doe", "rev-parse", "HEAD") + "\n")  # HEAD without its parent
        r = run("audit-history", repo, "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("author/committer differs", r.stdout)
        (repo / ".git" / "info" / "grafts").unlink()
        g("Someone Else", "tag", "-a", "v1", "-m", "release"); g("Jane Doe", "tag", "-a", "good", "-m", "release")
        g("Jane Doe", "replace", g("Jane Doe", "rev-parse", "v1"), g("Jane Doe", "rev-parse", "good"))
        self.assertIn("v1 tagger differs", run("audit-history", repo, "--config", self.cfg).stdout)

    def test_destination_inside_source_with_other_capitals(self):
        if not (self.d / "SRC").exists(): self.skipTest("needs a disk that ignores capital letters")
        r = run("export", self.d / "SRC", self.src / "out", "--config", self.cfg)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr); self.assertFalse((self.src / "out").exists())

    def test_escapes_do_not_hide_a_term_or_a_path(self):
        self.cfg.write_text(json.dumps({"forbidden_terms": ["Garc\u00eda"]}))
        home = "/ho" + "me/someone"
        for text in ('{"name": "Garc\\u00eda"}', '{"name": "Garci\\u0301a"}', "Garc\\xeda", "Garc&iacute;a", "Garc&#237;a", "?q=Garc%C3%ADa",
                     '"C:' + '\\\\Users\\\\bob"', "C:" + "/Users/bob", "c:" + "\\\\users\\\\bob", home.replace("/", "\\/"), home.replace("/", "%2F")):
            with self.subTest(text):
                (self.src / "data.json").write_text(text + "\n")
                r = run("scan", self.src, "--config", self.cfg)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("data.json:1:", r.stdout)

    def test_a_number_too_long_to_be_a_character_is_not_an_error(self):
        for text, code in (("&#" + "1" * 5000 + ";", 0), ("&#" + "0" * 5000 + "64;", 0), ("jane&#" + "0" * 5000 + "64;corp.test", 1), ("jane&#0;" + "x", 0)):
            with self.subTest(text[:8] + text[-12:]):
                (self.src / "page.html").write_text(text + "\n")
                r = run("scan", self.src, "--config", self.cfg)
                self.assertEqual(r.returncode, code, r.stdout[-300:] + r.stderr[-300:]); self.assertNotIn("Traceback", r.stderr)

    def test_a_folder_called_head_is_not_taken_for_the_commit(self):
        (self.src / "HEAD").mkdir(); (self.src / "HEAD" / "a.txt").write_text("x\n")
        r = run("export", self.src, self.d / "out", "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("exported", r.stdout)
        r = run("audit-history", self.d / "out", "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("history clean", r.stdout)

    def test_export_accepts_the_name_that_git_stores_for_yours(self):
        self.cfg.write_text(json.dumps({**json.loads(self.cfg.read_text()), "author_name": "Jane <JD> Doe"}))
        r = run("export", self.src, self.d / "out", "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("exported", r.stdout)

    def test_a_url_that_ends_in_users_is_not_a_windows_path(self):
        for text in ('return "redirect:/users/" + id', "http://users/v1/list", "https://users/", "route:/users/:id", '"GET:/users/"'):
            with self.subTest(text):
                (self.src / "routes.js").write_text(text + "\n")
                r = run("scan", self.src, "--config", self.cfg)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("clean", r.stdout)
        for text in ("C:" + "/Users/bob/x", '"c:' + '//users/bob"'):
            with self.subTest(text):
                (self.src / "routes.js").write_text(text + "\n")
                r = run("scan", self.src, "--config", self.cfg)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("personal absolute path", r.stdout)

    def test_escapes_do_not_hide_an_address_or_a_key(self):
        address, key = "e-mail address not on the allow list", "secret-looking string"
        cases = [(t, address) for t in ("?email=bob%40corp.test", "bob&#64;corp.test", '"bob\\u0040corp.test"', "postgres://bob%40corp.test:x@h/db")]
        cases += [("sk" + "%5Flive%5F" + "a1B2" * 6, key), ("sk" + "\\u005flive\\u005f" + "a1B2" * 6, key)]
        for text, what in cases:
            with self.subTest(text):
                (self.src / "data.txt").write_text(text + "\n")
                r = run("scan", self.src, "--config", self.cfg)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertEqual(r.stdout.count(what), 1, r.stdout)
        (self.src / "data.txt").write_text("?email=jane%40example.com\n")
        self.assertEqual(run("scan", self.src, "--config", self.cfg).returncode, 0)

    def test_the_new_commit_is_never_signed(self):
        # Your own Git configuration and its hooks stay in force here: signing is only added to them, with a program that always fails.
        env = {k: v for k, v in os.environ.items() if k not in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM")}
        mine = lambda key, other: subprocess.run(["git", "config", "--global", key], capture_output=True, text=True, env=env).stdout.strip() or other
        self.cfg.write_text(json.dumps({"author_name": mine("user.name", "Jane Doe"), "author_email": mine("user.email", "jane@example.com")}))
        extra = {"commit.gpgsign": "true", "gpg.format": "openpgp", "gpg.program": "false"}
        env["GIT_CONFIG_COUNT"] = str(len(extra))
        for i, (k, v) in enumerate(extra.items()): env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"] = k, v
        r = subprocess.run([sys.executable, str(BIN), "export", str(self.src), str(self.d / "out"), "--config", str(self.cfg)], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("gpgsig", subprocess.run(["git", "-C", str(self.d / "out"), "cat-file", "commit", "HEAD"], capture_output=True, text=True, check=True).stdout)

    def test_a_repository_inside_the_source_gives_a_warning(self):
        inner = self.src / "vendor" / "lib"; inner.mkdir(parents=True); (inner / ".git").write_text("gitdir: ../../.git/modules/lib\n"); (inner / "a.py").write_text("1\n")
        (self.src / ".git").mkdir()
        for args in (("scan", self.src), ("export", self.src, self.d / "out")):
            r = run(*args, "--config", self.cfg)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("another repository or a submodule, and export copies its files: " + str(Path("vendor/lib")), r.stderr)
            self.assertEqual(r.stderr.count("another repository"), 1)

    def test_export_names_committed_files_that_the_source_ignores(self):
        repo = self.d / "mono"; app = repo / "app"; (app / "drafts").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        (repo / ".gitignore").write_text("notes.txt\n"); (repo / ".git" / "info").mkdir(exist_ok=True); (repo / ".git" / "info" / "exclude").write_text("drafts/\n")
        for f in ("notes.txt", "drafts/a.txt", "main.py"): (app / f).write_text("x\n")
        r = run("export", app, self.d / "out", "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for name in ("notes.txt", "drafts/"): self.assertIn(f"committed, although the source repository ignores it: {name}", r.stderr)
        self.assertNotIn("main.py", r.stderr)
        (repo / ".gitignore").write_text("app/\n")  # the source itself
        r = run("export", app, self.d / "out2", "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("committed, although the source repository ignores it: the whole folder", r.stderr)

    def test_keys_and_addresses_in_file_names(self):
        key = self.src / ("AKI" + "AABCDEFGHIJKLMNOP.txt"); key.write_text("x\n")
        r = run("scan", self.src, "--config", self.cfg)
        self.assertEqual(r.returncode, 1, r.stdout); self.assertIn("secret-looking string in file name", r.stdout); key.unlink()
        for name in ("bob@corp.test.csv", "icon@dark.svg", "logo@2x.png", "jane@example.com.txt"): (self.src / name).write_text("x\n")
        r = run("scan", self.src, "--config", self.cfg)
        self.assertEqual(r.returncode, 0, r.stdout); self.assertIn("e-mail address in file name: bob@corp.test.csv", r.stderr); self.assertEqual(r.stderr.count("in file name"), 1, r.stderr)


class RetinaAssets(unittest.TestCase):
    def test_retina_file_names_are_not_e_mail_addresses(self):
        d = Path(tempfile.mkdtemp())
        (d / "index.html").write_text('<img src="logo' + '@2x.png" srcset="hero' + '@1.5x.webp 2x">\n')
        r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent.parent / "bin" / "public-prep"), "scan", str(d)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
