import socket
import unittest
from io import BytesIO
from unittest.mock import patch

from urllib3.response import HTTPResponse

from tools import fetch_page


def dns_answer(address, port):
    return (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (address, port))


class ScraperAddressTests(unittest.TestCase):
    def test_https_uses_checked_ip_and_preserves_tls_identity(self):
        with (
            patch("tools.socket.getaddrinfo", return_value=[dns_answer("1.1.1.1", 443)]) as resolve,
            patch("tools.urllib3.HTTPSConnectionPool") as create_pool,
        ):
            create_pool.return_value.urlopen.return_value = HTTPResponse(
                body=BytesIO(b"page"),
                headers={"Content-Type": "text/plain; charset=utf-8"},
                status=200,
                preload_content=False,
            )
            self.assertEqual(fetch_page("https://example.org/page?x=1"), (b"page", "utf-8"))

        resolve.assert_called_once_with("example.org", 443, type=socket.SOCK_STREAM)
        self.assertEqual(create_pool.call_args.args, ("1.1.1.1", 443))
        self.assertEqual(create_pool.call_args.kwargs["server_hostname"], "example.org")
        self.assertEqual(create_pool.call_args.kwargs["assert_hostname"], "example.org")
        self.assertEqual(create_pool.call_args.kwargs["cert_reqs"], "CERT_REQUIRED")
        request = create_pool.return_value.urlopen.call_args
        self.assertEqual(request.args, ("GET", "/page?x=1"))
        self.assertEqual(request.kwargs["headers"]["Host"], "example.org")
        self.assertFalse(request.kwargs["redirect"])

    def test_each_redirect_is_validated_before_connection(self):
        answers = [[dns_answer("1.1.1.1", 80)], [dns_answer("127.0.0.1", 80)]]
        with (
            patch("tools.socket.getaddrinfo", side_effect=answers) as resolve,
            patch("tools.urllib3.HTTPConnectionPool") as create_pool,
        ):
            create_pool.return_value.urlopen.return_value = HTTPResponse(
                body=BytesIO(),
                headers={"Location": "http://internal.example.org/page"},
                status=302,
                preload_content=False,
            )
            with self.assertRaisesRegex(ValueError, "not on the public internet"):
                fetch_page("http://example.org/page")

        self.assertEqual(resolve.call_count, 2)
        self.assertEqual(create_pool.call_count, 1)

    def test_mixed_dns_answers_are_rejected_before_connection(self):
        answers = [dns_answer("1.1.1.1", 443), dns_answer("127.0.0.1", 443)]
        with (
            patch("tools.socket.getaddrinfo", return_value=answers),
            patch("tools.urllib3.HTTPSConnectionPool") as create_pool,
        ):
            with self.assertRaisesRegex(ValueError, "not on the public internet"):
                fetch_page("https://example.org/page")
        create_pool.assert_not_called()
