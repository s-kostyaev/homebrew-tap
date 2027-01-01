from __future__ import annotations

import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import sync_formulas as sf  # noqa: E402

SAMPLE_OQ = """class Oq < Formula
  desc "Agent-first CLI for querying Org-mode files with deterministic output"
  homepage "https://github.com/s-kostyaev/oq"
  version "1.1.2"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/oq/releases/download/v#{version}/oq-v#{version}-darwin-arm64.tar.gz"
      sha256 "1111111111111111111111111111111111111111111111111111111111111111"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/s-kostyaev/oq/releases/download/v#{version}/oq-v#{version}-linux-x86_64.tar.gz"
      sha256 "2222222222222222222222222222222222222222222222222222222222222222"
    end
  end
end
"""

SAMPLE_TEXIQ = """class Texiq < Formula
  desc "Agent-first CLI for GNU Info manuals"
  homepage "https://github.com/s-kostyaev/texiq"
  version "1.2.1"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/texiq/releases/download/v#{version}/texiq-macos-arm64.tar.gz"
      sha256 "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/s-kostyaev/texiq/releases/download/v#{version}/texiq-linux-x86_64.tar.gz"
      sha256 "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    end
  end
end
"""


class SyncFormulasTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = dt.datetime(2027, 1, 1, 20, 0, tzinfo=dt.timezone.utc)

    def test_parse_all_repo_formulas(self) -> None:
        paths = sf.discover_formulas(ROOT / "Formula", None)
        self.assertGreaterEqual(len(paths), 5)
        for path in paths:
            parsed = sf.parse_formula_text(path, path.read_text(encoding="utf-8"))
            self.assertEqual(parsed.owner, "s-kostyaev")
            self.assertEqual(parsed.repo, path.stem)
            self.assertEqual(len(parsed.assets), 2)

    def test_parse_rejects_mismatched_repo_url(self) -> None:
        broken = SAMPLE_OQ.replace(
            "https://github.com/s-kostyaev/oq/releases/download",
            "https://github.com/evil/oq/releases/download",
            1,
        )
        with self.assertRaises(sf.FormulaParseError):
            sf.parse_formula_text(Path("oq.rb"), broken)

    def test_detects_sha_only_drift_and_updates_atomically(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "oq.rb"
            path.write_text(SAMPLE_OQ, encoding="utf-8")
            parsed = sf.parse_formula_text(path, SAMPLE_OQ)

            new_mac = "3333333333333333333333333333333333333333333333333333333333333333"
            same_lin = "2222222222222222222222222222222222222222222222222222222222222222"
            release = {
                "tag_name": "v1.1.2",
                "draft": False,
                "prerelease": False,
                "published_at": "2027-01-01T10:00:00Z",
                "assets": [
                    {
                        "name": "oq-v1.1.2-darwin-arm64.tar.gz",
                        "digest": f"sha256:{new_mac}",
                    },
                    {
                        "name": "oq-v1.1.2-darwin-arm64.tar.gz.sha256",
                        "browser_download_url": "https://github.com/s-kostyaev/oq/releases/download/v1.1.2/oq-v1.1.2-darwin-arm64.tar.gz.sha256",
                    },
                    {
                        "name": "oq-v1.1.2-linux-x86_64.tar.gz",
                        "digest": f"sha256:{same_lin}",
                    },
                ],
            }

            sidecar = f"{new_mac}  oq-v1.1.2-darwin-arm64.tar.gz\n"
            check_res = sf.evaluate_formula(
                parsed,
                write=False,
                grace_minutes=30,
                now_utc=self.now,
                fetch_release=lambda _o, _r: release,
                fetch_sidecar=lambda _u: sidecar,
            )
            self.assertEqual(check_res.status, "drift")
            self.assertFalse(check_res.changed)

            write_res = sf.evaluate_formula(
                parsed,
                write=True,
                grace_minutes=30,
                now_utc=self.now,
                fetch_release=lambda _o, _r: release,
                fetch_sidecar=lambda _u: sidecar,
            )
            self.assertEqual(write_res.status, "updated")
            self.assertTrue(write_res.changed)
            updated_text = path.read_text(encoding="utf-8")
            self.assertIn(new_mac, updated_text)
            self.assertNotIn("1111111111111111", updated_text)

            # Idempotent on second run.
            parsed2 = sf.parse_formula_text(path, updated_text)
            res2 = sf.evaluate_formula(
                parsed2,
                write=True,
                grace_minutes=30,
                now_utc=self.now,
                fetch_release=lambda _o, _r: release,
                fetch_sidecar=lambda _u: sidecar,
            )
            self.assertEqual(res2.status, "ok")
            self.assertFalse(res2.changed)

    def test_updates_version_for_static_asset_names_like_texiq(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "texiq.rb"
            path.write_text(SAMPLE_TEXIQ, encoding="utf-8")
            parsed = sf.parse_formula_text(path, SAMPLE_TEXIQ)
            mac_sha = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
            lin_sha = "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
            release = {
                "tag_name": "v1.3.0",
                "draft": False,
                "prerelease": False,
                "published_at": "2027-01-01T10:00:00Z",
                "assets": [
                    {"name": "texiq-macos-arm64.tar.gz", "digest": f"sha256:{mac_sha}"},
                    {"name": "texiq-linux-x86_64.tar.gz", "digest": f"sha256:{lin_sha}"},
                ],
            }
            res = sf.evaluate_formula(
                parsed,
                write=True,
                grace_minutes=30,
                now_utc=self.now,
                fetch_release=lambda _o, _r: release,
                fetch_sidecar=lambda _u: "",
            )
            self.assertEqual(res.status, "updated")
            text = path.read_text(encoding="utf-8")
            self.assertIn('version "1.3.0"', text)
            self.assertIn(mac_sha, text)
            self.assertIn(lin_sha, text)

    def test_fails_closed_on_sidecar_digest_conflict(self) -> None:
        parsed = sf.parse_formula_text(Path("oq.rb"), SAMPLE_OQ)
        release = {
            "tag_name": "v1.1.2",
            "draft": False,
            "prerelease": False,
            "published_at": "2027-01-01T10:00:00Z",
            "assets": [
                {
                    "name": "oq-v1.1.2-darwin-arm64.tar.gz",
                    "digest": "sha256:" + "3" * 64,
                },
                {
                    "name": "oq-v1.1.2-darwin-arm64.tar.gz.sha256",
                    "browser_download_url": "https://github.com/s-kostyaev/oq/releases/download/v1.1.2/oq-v1.1.2-darwin-arm64.tar.gz.sha256",
                },
                {
                    "name": "oq-v1.1.2-linux-x86_64.tar.gz",
                    "digest": "sha256:" + "2" * 64,
                },
            ],
        }
        res = sf.evaluate_formula(
            parsed,
            write=True,
            grace_minutes=30,
            now_utc=self.now,
            fetch_release=lambda _o, _r: release,
            fetch_sidecar=lambda _u: ("4" * 64) + "  oq-v1.1.2-darwin-arm64.tar.gz\n",
        )
        self.assertEqual(res.status, "error")
        self.assertIn("Checksum conflict", res.details)

    def test_incomplete_release_respects_grace_window_in_write_mode(self) -> None:
        parsed = sf.parse_formula_text(Path("oq.rb"), SAMPLE_OQ)
        recent_release = {
            "tag_name": "v1.2.0",
            "draft": False,
            "prerelease": False,
            "published_at": "2027-01-01T19:50:00Z",  # 10 min ago
            "assets": [
                {
                    "name": "oq-v1.2.0-linux-x86_64.tar.gz",
                    "digest": "sha256:" + "2" * 64,
                },
            ],
        }
        res_recent = sf.evaluate_formula(
            parsed,
            write=True,
            grace_minutes=30,
            now_utc=self.now,
            fetch_release=lambda _o, _r: recent_release,
            fetch_sidecar=lambda _u: "",
        )
        self.assertEqual(res_recent.status, "in_progress")

        stale_release = dict(recent_release, published_at="2027-01-01T18:00:00Z")
        res_stale = sf.evaluate_formula(
            parsed,
            write=True,
            grace_minutes=30,
            now_utc=self.now,
            fetch_release=lambda _o, _r: stale_release,
            fetch_sidecar=lambda _u: "",
        )
        self.assertEqual(res_stale.status, "incomplete_release")

        # --check mode always flags missing assets regardless of grace window.
        res_check = sf.evaluate_formula(
            parsed,
            write=False,
            grace_minutes=30,
            now_utc=self.now,
            fetch_release=lambda _o, _r: recent_release,
            fetch_sidecar=lambda _u: "",
        )
        self.assertEqual(res_check.status, "incomplete_release")

    def test_rejects_unsafe_version_injection(self) -> None:
        parsed = sf.parse_formula_text(Path("oq.rb"), SAMPLE_OQ)
        release = {
            "tag_name": 'v1.2.0"; system("id") #',
            "draft": False,
            "prerelease": False,
            "assets": [],
        }
        res = sf.evaluate_formula(
            parsed,
            write=True,
            grace_minutes=30,
            now_utc=self.now,
            fetch_release=lambda _o, _r: release,
            fetch_sidecar=lambda _u: "",
        )
        self.assertEqual(res.status, "error")
        self.assertIn("Unsafe version", res.details)


if __name__ == "__main__":
    unittest.main()
