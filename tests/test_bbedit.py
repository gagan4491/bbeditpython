import contextlib
import io
import os
import subprocess
import unittest
from unittest.mock import patch

import bbedit


class BBEditTests(unittest.TestCase):
    @patch("bbedit.subprocess.check_output", return_value="  from clipboard\n")
    def test_arguments_take_precedence_over_clipboard(self, paste):
        self.assertEqual(bbedit.get_selected_text(["selected", "text"]), "selected text")
        paste.assert_not_called()
        self.assertEqual(bbedit.get_selected_text([]), "from clipboard")
        paste.assert_called_once_with(["/usr/bin/pbpaste"], text=True)

    def test_prompt_variants_and_dynamic_users(self):
        for user, ending in (
            ("root", "]"),
            ("gagan", "]$"),
            ("deploy", "]#"),
            ("ubuntu", "] $"),
            ("ec2-user", "] #"),
        ):
            with self.subTest(user=user, ending=ending):
                text = f"\x1b[32m[{user}@server (IPv4 192.0.2.10) /tmp{ending}\x1b[0m cat file"
                self.assertEqual(
                    bbedit.parse_selection(text),
                    (user, "server", "192.0.2.10", "/tmp", "cat file"),
                )

    def test_invalid_selections(self):
        for text in ("cat file", "[root@server (999.0.2.10) /tmp] cat file"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                bbedit.parse_selection(text)
        with self.assertRaises(ValueError):
            bbedit.extract_filename("cat first second")

    @patch("bbedit.get_remote_home", return_value="/srv/users/deploy")
    def test_path_resolution(self, home):
        for cwd, filename, expected in (
            ("~", "/etc//hosts", "/etc/hosts"),
            ("/var/www", "./config/../file", "/var/www/file"),
            ("~/app", "config/file", "/srv/users/deploy/app/config/file"),
            ("~//app", "file", "/srv/users/deploy/app/file"),
            ("/tmp", "~//notes", "/srv/users/deploy/notes"),
        ):
            with self.subTest(cwd=cwd, filename=filename):
                self.assertEqual(bbedit.resolve_file_path("deploy", "192.0.2.10", cwd, filename), expected)
        self.assertEqual(home.call_count, 3)

    @patch("bbedit.subprocess.run", return_value=subprocess.CompletedProcess([], 0, "/root\n"))
    def test_host_key_policy(self, run):
        for value in (None, "accept-new"):
            with self.subTest(value=value), patch.dict(os.environ, clear=True):
                if value is not None:
                    os.environ["BBEDIT_STRICT_HOST_KEY_CHECKING"] = value
                self.assertEqual(bbedit.get_remote_home("root", "192.0.2.10"), "/root")
                self.assertIn(f"StrictHostKeyChecking={value or 'yes'}", run.call_args.args[0])
                self.assertIn("root@192.0.2.10", run.call_args.args[0])
        run.reset_mock()
        with patch.dict(os.environ, BBEDIT_STRICT_HOST_KEY_CHECKING="no"):
            with self.assertRaises(ValueError):
                bbedit.get_remote_home("root", "192.0.2.10")
        run.assert_not_called()

    @patch("bbedit.subprocess.run")
    def test_url_and_dry_run(self, run):
        selection = "[deploy@server (192.0.2.10) /var/www]$ sudo vim -- 'a b#?.txt'"
        url = "sftp://deploy@192.0.2.10//var/www/a%20b%23%3F.txt"
        with contextlib.redirect_stdout(io.StringIO()) as output:
            bbedit.open_bbedit_with_sftp(selection, dry_run=True)
            self.assertIn(url, output.getvalue())
            run.assert_not_called()
            bbedit.open_bbedit_with_sftp(selection)
        run.assert_called_once_with([bbedit.BBEDIT, url], check=True)
