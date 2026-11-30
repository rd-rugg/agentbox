"""The box's pre-commit guard skips public web addresses and nothing else."""
import importlib.machinery
import importlib.util
import pathlib
import unittest

HOOK = pathlib.Path(__file__).resolve().parent.parent / "server" / "git-hooks" / "pre-commit"
loader = importlib.machinery.SourceFileLoader("pre_commit_guard", str(HOOK))
spec = importlib.util.spec_from_loader("pre_commit_guard", loader)
guard = importlib.util.module_from_spec(spec)
loader.exec_module(guard)


class PublicOrigin(unittest.TestCase):
    def test_a_site_address_is_public(self):
        for value in ("https://www.example.org", "https://www.example.org/",
                      "http://localhost:8000", "https://api.example.co.uk:8443"):
            self.assertTrue(guard.public_origin(value), value)

    def test_anything_that_can_carry_a_secret_is_still_checked(self):
        for value in (
            "https://hooks.slack.com/services/T000/B000/XXXXXXXXXXXX",
            "https://example.com/?token=abcdef1234567890",
            "https://user:pass@example.com",
            "postgresql://user:pass@db.example.com/app",
            "https://example.com/#access_token=abc",
            "sk-abcdef1234567890abcdef",
            "https://example.com:notaport",
        ):
            self.assertFalse(guard.public_origin(value), value)


if __name__ == "__main__":
    unittest.main()
