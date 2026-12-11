"""Unit tests for cli-for-xserver."""

import io
import json
import os
import stat
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from email.message import Message
from unittest.mock import MagicMock, patch

from cli_for_xserver.cli import create_parser, main
from cli_for_xserver.client import (
    VALID_DNS_TYPES,
    XServerAPIError,
    XServerClient,
    load_token,
    normalize_domain,
    save_token,
)
from cli_for_xserver.commands.dns import (
    validate_dns_type,
    validate_host,
    validate_priority,
    validate_ttl,
)


class _FakeResponse:
    def __init__(self, body_dict):
        self._raw = json.dumps(body_dict).encode("utf-8")

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TestDomainNormalizationAndAuth(unittest.TestCase):
    def test_normalize_domain_ascii_and_trailing_dot(self):
        self.assertEqual(normalize_domain("Example.COM."), "example.com")
        self.assertEqual(normalize_domain("  sub.example.jp  "), "sub.example.jp")

    def test_normalize_domain_idn_to_punycode(self):
        self.assertEqual(normalize_domain("日本語.jp"), "xn--wgv71a119e.jp")

    def test_normalize_domain_invalid(self):
        for bad in ("", "   ", "https://example.com", "example.com/path", "bad domain.jp"):
            with self.assertRaises(ValueError):
                normalize_domain(bad)

    def test_token_precedence_and_file_permissions(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg_path = os.path.join(tmpdir, "xserver", "config.json")
            with patch.dict(
                os.environ,
                {"XSERVER_CONFIG_PATH": cfg_path},
                clear=False,
            ):
                os.environ.pop("XSERVER_API_KEY", None)
                os.environ.pop("XSERVER_TOKEN", None)

                saved = save_token("xs_from_file")
                self.assertEqual(saved, cfg_path)
                mode = stat.S_IMODE(os.stat(cfg_path).st_mode)
                self.assertEqual(mode, 0o600)

                self.assertEqual(load_token(), "xs_from_file")

                with patch.dict(os.environ, {"XSERVER_API_KEY": "xs_from_env"}):
                    self.assertEqual(load_token(), "xs_from_env")
                    self.assertEqual(load_token("xs_from_flag"), "xs_from_flag")


class TestClientRequests(unittest.TestCase):
    def test_bearer_header_query_and_json_body(self):
        client = XServerClient(token="xs_test_token")
        captured = {}

        def fake_urlopen(req, timeout=30):
            captured["url"] = req.full_url
            captured["method"] = req.get_method()
            captured["auth"] = req.get_header("Authorization")
            captured["body"] = req.data.decode("utf-8") if req.data else None
            return _FakeResponse({"id": 123, "type": "TXT"})

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = client.add_dns_record(
                "example.com",
                record_type="TXT",
                host="@",
                content="v=spf1 ~all",
                ttl=3600,
                priority=0,
            )

        self.assertEqual(res["id"], 123)
        self.assertEqual(captured["method"], "POST")
        self.assertEqual(captured["url"], "https://api.xserver.ne.jp/v1/domain/example.com/dns")
        self.assertEqual(captured["auth"], "Bearer xs_test_token")
        body_json = json.loads(captured["body"])
        self.assertEqual(body_json["type"], "TXT")
        self.assertEqual(body_json["host"], "@")

    def test_retry_on_429_and_nested_error_parsing(self):
        client = XServerClient(token="xs_test_token")
        headers_429 = Message()
        headers_429["Retry-After"] = "0"
        err_429 = urllib.error.HTTPError(
            url="https://api.xserver.ne.jp/v1/me",
            code=429,
            msg="Too Many Requests",
            hdrs=headers_429,
            fp=io.BytesIO(b'{"error":{"code":"RATE_LIMIT_EXCEEDED","message":"slow down"}}'),
        )

        with patch(
            "urllib.request.urlopen",
            side_effect=[err_429, _FakeResponse({"services": {"domain": {}}})],
        ), patch("time.sleep") as mock_sleep:
            res = client.get_me()

        self.assertIn("services", res)
        mock_sleep.assert_called_once_with(0.0)

        err_422 = urllib.error.HTTPError(
            url="https://api.xserver.ne.jp/v1/domain/example.com/dns",
            code=422,
            msg="Unprocessable Entity",
            hdrs=Message(),
            fp=io.BytesIO(
                json.dumps(
                    {
                        "error": {
                            "code": "VALIDATION_ERROR",
                            "message": "Invalid input",
                            "errors": ["ttl must be between 60 and 86400"],
                        }
                    }
                ).encode("utf-8")
            ),
        )
        with patch("urllib.request.urlopen", side_effect=err_422):
            with self.assertRaises(XServerAPIError) as ctx:
                client.list_dns_records("example.com")
        self.assertEqual(ctx.exception.status, 422)
        self.assertEqual(ctx.exception.code, "VALIDATION_ERROR")
        self.assertIn("ttl must be between 60 and 86400", str(ctx.exception))


class TestValidationAndDryRun(unittest.TestCase):
    def test_dns_validators(self):
        for rtype in VALID_DNS_TYPES:
            self.assertEqual(validate_dns_type(rtype.lower()), rtype)
        with self.assertRaises(ValueError):
            validate_dns_type("CAA")

        self.assertEqual(validate_ttl(60), 60)
        self.assertEqual(validate_ttl(86400), 86400)
        for bad_ttl in (59, 86401):
            with self.assertRaises(ValueError):
                validate_ttl(bad_ttl)

        self.assertEqual(validate_priority(0), 0)
        self.assertEqual(validate_priority(999), 999)
        for bad_pri in (-1, 1000):
            with self.assertRaises(ValueError):
                validate_priority(bad_pri)

        self.assertEqual(validate_host("@"), "@")
        with self.assertRaises(ValueError):
            validate_host("a" * 65)

    def test_dry_run_makes_zero_http_calls(self):
        dry_run_invocations = [
            ["--token", "xs_test", "dns", "add", "example.com", "--type", "TXT", "--host", "@", "--content", "hello", "--dry-run"],
            ["--token", "xs_test", "dns", "update", "example.com", "10", "--ttl", "600", "--dry-run"],
            ["--token", "xs_test", "dns", "delete", "example.com", "10", "--dry-run"],
            ["--token", "xs_test", "ns", "set", "example.com", "ns1.example.jp", "ns2.example.jp", "--dry-run"],
            ["--token", "xs_test", "whois", "set", "example.com", "--privacy", "on", "--dry-run"],
            ["--token", "xs_test", "lock", "set", "example.com", "--locked", "--dry-run"],
        ]
        with patch("urllib.request.urlopen", side_effect=AssertionError("HTTP call must not happen during --dry-run")):
            for argv in dry_run_invocations:
                out = io.StringIO()
                err = io.StringIO()
                with redirect_stdout(out), redirect_stderr(err):
                    rc = main(argv)
                self.assertEqual(rc, 0, f"Failed for {argv}: stderr={err.getvalue()}")
                self.assertIn("[DRY-RUN]", out.getvalue())

    def test_dns_delete_refuses_non_interactive_without_force(self):
        with patch("sys.stdin.isatty", return_value=False), patch(
            "urllib.request.urlopen",
            side_effect=AssertionError("HTTP DELETE must not happen without --force"),
        ):
            out = io.StringIO()
            err = io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                rc = main(["--token", "xs_test", "dns", "delete", "example.com", "42"])
        self.assertEqual(rc, 1)
        self.assertIn("--force", err.getvalue())


class TestCLIParserRouting(unittest.TestCase):
    def test_parser_subcommands_and_aliases(self):
        parser = create_parser()
        cases = [
            (["whoami", "--json"], ("command", "whoami")),
            (["auth", "status"], ("auth_action", "status")),
            (["auth", "set-token", "xs_abc", "--no-verify"], ("auth_action", "set-token")),
            (["logs", "--status-class", "error", "--limit", "10"], ("command", "logs")),
            (["domain", "list"], ("domain_action", "list")),
            (["domain", "get", "example.com"], ("domain_action", "get")),
            (["domain", "check", "example.com"], ("domain_action", "check")),
            (["domain", "pricing", "--tld", "jp"], ("domain_action", "pricing")),
            (["dns", "list", "example.com", "--type", "TXT"], ("dns_action", "list")),
            (["nameservers", "get", "example.com"], ("ns_action", "get")),
            (["registrar-lock", "set", "example.com", "--unlocked", "-f"], ("lock_action", "set")),
        ]
        for argv, (attr, expected) in cases:
            ns = parser.parse_args(argv)
            self.assertEqual(getattr(ns, attr), expected)

    def test_main_routes_aliases(self):
        with patch("urllib.request.urlopen", return_value=_FakeResponse({"nameservers": ["ns1.example.jp"]})):
            out = io.StringIO()
            with redirect_stdout(out):
                rc = main(["--token", "xs_test", "nameservers", "get", "example.com"])
            self.assertEqual(rc, 0)
            self.assertIn("ns1.example.jp", out.getvalue())

        with patch("urllib.request.urlopen", return_value=_FakeResponse({"domain_name": "example.com", "locked": True})):
            out = io.StringIO()
            with redirect_stdout(out):
                rc = main(["--token", "xs_test", "registrar-lock", "get", "example.com"])
            self.assertEqual(rc, 0)
            self.assertIn("Locked:", out.getvalue())


if __name__ == "__main__":
    unittest.main()
