# Copyright 2015,2016 Nir Cohen
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.


import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from distro import distro

Distribution = distro.LinuxDistribution


class TestReleaseSources(unittest.TestCase):
    def setUp(self) -> None:
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.etc = Path(root.name) / "etc"
        self.etc.mkdir()
        self.dist = Distribution(root_dir=root.name)

    def test_missing_pretty_name(self) -> None:
        (self.etc / "os-release").write_text("NAME=Example\nVERSION_ID=1\n")
        self.assertEqual(self.dist.name(pretty=True), "Example 1")

    def test_version_without_name(self) -> None:
        (self.etc / "os-release").write_text("VERSION_ID=1\n")
        self.assertEqual(self.dist.name(pretty=True), "1")

    def test_unreadable_os_release(self) -> None:
        (self.etc / "os-release").touch()
        with patch("builtins.open", side_effect=PermissionError):
            self.assertEqual(self.dist.os_release_info(), {})

    def test_non_utf8_marker(self) -> None:
        (self.etc / "arch-release").write_bytes(bytes([255]))
        (self.etc / "fedora-release").write_text("Fedora release 35")
        self.assertEqual(self.dist.id(), "fedora")

    def test_debian_version_directory(self) -> None:
        (self.etc / "debian_version").mkdir()
        (self.etc / "os-release").write_text("ID=debian\nVERSION_ID=12")
        self.assertEqual(self.dist.version(best=True), "12")

    def test_armbian_non_ascii_comment(self) -> None:
        (self.etc / "armbian-release").write_text("# café\nVERSION=24.1", encoding="utf-8")
        self.assertEqual(self.dist.distro_release_attr("version_id"), "24.1")

    def test_lsb_binary_stream(self) -> None:
        parsed = Distribution._parse_lsb_release_content([b"Distributor ID: Test"])
        self.assertEqual(parsed, {"distributor_id": "Test"})

    def test_lsb_extra_key_whitespace(self) -> None:
        parsed = Distribution._parse_lsb_release_content(["  Distributor ID : Test"])
        self.assertEqual(parsed, {"distributor_id": "Test"})

    def test_lsb_missing_value(self) -> None:
        self.assertEqual(Distribution._parse_lsb_release_content(["Codename: N/A"]), {"codename": ""})

    def test_binary_release_line(self) -> None:
        parsed = Distribution._parse_distro_release_content(b"Fedora release 35")
        self.assertEqual(parsed["version_id"], "35")

    def test_iterable_os_release(self) -> None:
        parsed = Distribution._parse_os_release_content(iter([b'NAME="My Linux"\n', b"ID=my"]))
        self.assertEqual(parsed, {"id": "my", "name": "My Linux"})

    def test_broken_quotes_on_forward_only_input(self) -> None:
        class Pipe(io.StringIO):
            def seek(self, *args, **kwargs):
                raise io.UnsupportedOperation()

        parsed = Distribution._parse_os_release_content(Pipe('NAME="broken\nID=ok'))
        self.assertEqual(parsed["id"], "ok")

    def test_malformed_line_keeps_other_quoted_fields(self) -> None:
        parsed = Distribution._parse_os_release_content(io.StringIO('NAME="Good Name" # hi\nBAD="'))
        self.assertEqual(parsed["name"], "Good Name")

    def test_invalid_key(self) -> None:
        parsed = Distribution._parse_os_release_content(io.StringIO("=oops\nID=ok"))
        self.assertEqual(parsed, {"id": "ok"})
