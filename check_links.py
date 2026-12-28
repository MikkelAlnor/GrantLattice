"""Check that every listing's link still opens.

Usage: python3 check_links.py          -> print a summary, exit 1 if a link is broken
       python3 check_links.py --json   -> print the results as JSON

A link counts as broken when the server answers 404 or 410, or when the
host name does not resolve. Other answers (403, 429, timeouts) often come
from sites that block automated requests, so they are reported as
"check by hand" and do not fail the run.

Each run saves the results in state/links.json. The dashboard and the weekly
report use the file to show broken links.

Only public https links are opened. A link that is not https, or whose host
name points to a private, loopback, link-local or other non-public address,
is not opened and is reported as "skipped" (saved as "check" in
state/links.json, so it is never counted as broken). The same check applies to
every redirect, and a redirect from https to http is refused. System proxy
settings are not used, because the address check needs a direct connection.

If most links fail the certificate check, Python has no CA certificates (for
example Python from python.org on macOS before "Install Certificates.command").
The script then prints a warning once and saves it in state/links.json, so the
weekly report shows it too. Until the user runs the command, the check uses the
macOS file /etc/ssl/cert.pem, which lacks some newer root certificates. Then one
failed certificate check is enough for the warning.
"""
import sys
if sys.version_info < (3, 9):
    print("GrantLattice needs Python 3.9 or newer. You have %d.%d. "
          "Install Python from https://www.python.org/downloads/" % sys.version_info[:2])
    sys.exit(1)
import argparse
import concurrent.futures as cf
from functools import lru_cache
import http.client
import ipaddress
import json
import os
import socket
import ssl
from datetime import date
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from build import atomic_write, configure_stdout, term_safe
from validate import _load_json, _valid_https_url

ROOT = Path(__file__).resolve().parent
HEADERS = {"User-Agent": "Mozilla/5.0 (GrantLattice link check)"}
BROKEN_CODES = {404, 410}
MAX_REDIRECTS = 5
SKIPPED = "not a public https URL"
# Names in state/links.json for the states of check(). "manual" is "check by hand".
# "skipped" links were not opened (see the module text); they are saved as "check".
SAVED_STATES = {"ok": "ok", "broken": "broken", "manual": "check", "skipped": "check"}
# The detail of a link whose server certificate could not be checked (state "manual").
CERT_FAILED = "certificate check failed"
CERT_HELP = ("Python cannot check HTTPS certificates. On macOS with Python from python.org, "
             "open Applications → Python 3.x → Install Certificates.command.")
# The CA certificates of macOS. They are used when Python itself has none (see cert_context()).
SYSTEM_CAFILE = "/etc/ssl/cert.pem"


class BlockedURL(OSError):
    """The link or a redirect target is not a public https URL. check() reports it as skipped."""


def public_ip(ip):
    """True if ip (an ipaddress object) is a public unicast address."""
    if ip.version == 6:
        for embedded in (ip.ipv4_mapped, ip.sixtofour, ip.teredo and ip.teredo[1]):
            if embedded and not public_ip(embedded):
                return False
    return not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
                or ip.is_unspecified or getattr(ip, "is_site_local", False)) and ip.is_global


def public_addresses(host, port):
    """Resolve host. Return the getaddrinfo() results, or raise BlockedURL if ANY address is not public.

    socket.gaierror (host not found) passes through, so a missing host still counts as broken.
    """
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not infos:
        raise BlockedURL(f"{host} has no address")
    for info in infos:
        address = info[4][0].split("%", 1)[0]  # an IPv6 scope such as fe80::1%en0
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            raise BlockedURL(f"{host} has an address that cannot be checked") from None
        if not public_ip(ip):
            raise BlockedURL(f"{host} points to a non-public address")
    return infos


def check_url(url):
    """Raise BlockedURL unless url is an https URL that passes validate.py's link check."""
    if not _valid_https_url(url):
        raise BlockedURL(SKIPPED)


class PublicHTTPSConnection(http.client.HTTPSConnection):
    """An HTTPS connection that connects only to the public address it has checked.

    The check and the connection use the same DNS answer, so a second answer (DNS rebinding) cannot
    send the request to a private address. TLS still checks the certificate for the host name.
    """

    def connect(self):
        last = None
        for family, socktype, proto, _, sockaddr in public_addresses(self.host, self.port):
            sock = socket.socket(family, socktype, proto)
            try:
                if self.timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
                    sock.settimeout(self.timeout)
                sock.connect(sockaddr)
            except OSError as e:
                sock.close()
                last = e
                continue
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
            return
        raise last or OSError(f"could not connect to {self.host}")


class PublicHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(PublicHTTPSConnection, req, context=self._context)


def has_ca_certificates(paths):
    """True if ssl.get_default_verify_paths() points to a CA file or to a folder with files in it."""
    if paths.cafile:
        return True
    if not paths.capath:
        return False
    try:
        with os.scandir(paths.capath) as entries:
            return any(True for _ in entries)
    except OSError:
        return False


@lru_cache(maxsize=1)
def cert_context():
    """Return the SSL context for the link check, or None for Python's default context.

    Python from python.org on macOS has no CA certificates until the user runs "Install
    Certificates.command". Then every certificate check fails. In that case, if the macOS file
    /etc/ssl/cert.pem exists, the check uses it. The context still checks the certificate and the host name.
    Windows has no such file: Python reads the Windows certificate store there.
    """
    if has_ca_certificates(ssl.get_default_verify_paths()) or not os.path.isfile(SYSTEM_CAFILE):
        return None
    try:
        context = ssl.create_default_context(cafile=SYSTEM_CAFILE)
    except (OSError, ssl.SSLError):
        return None
    if ssl.HAS_ALPN:
        context.set_alpn_protocols(["http/1.1"])  # As in Python's default context for http.client.
    return context


def cert_failure(exc):
    """True if exc is a failed check of the server's TLS certificate."""
    return isinstance(exc, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(exc)


def cert_detail(exc):
    """The detail for a failed certificate check: CERT_FAILED and, if known, the reason."""
    why = getattr(exc, "verify_message", None)
    return f"{CERT_FAILED}: {why}"[:80] if isinstance(why, str) and why else CERT_FAILED


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Follow at most MAX_REDIRECTS redirects, and only to https URLs that pass check_url()."""
    max_redirections = MAX_REDIRECTS
    max_repeats = 2

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Some sites redirect https to http by mistake (for example https://sdu.dk/... to http://www.sdu.dk/...).
        # Never open http: try the same address with https instead. The connection still checks the address.
        if newurl[:7].lower() == "http://":
            newurl = "https://" + newurl[7:]
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def opener():
    """An opener with https only (no http, file, ftp or data handlers) and no proxy."""
    op = urllib.request.OpenerDirector()
    for handler in (urllib.request.ProxyHandler({}), urllib.request.UnknownHandler(),
                    PublicHTTPSHandler(context=cert_context()),
                    SafeRedirectHandler(), urllib.request.HTTPDefaultErrorHandler(),
                    urllib.request.HTTPErrorProcessor()):
        op.add_handler(handler)
    return op


def urlopen(req, timeout):
    """Open req with opener() (public https only). Tests replace this function."""
    return opener().open(req, timeout=timeout)


def check(url, timeout=15):
    """Return (state, detail). state is 'ok', 'broken', 'manual' or 'skipped' (not a public https URL).

    A failed certificate check gives ('manual', detail), and the detail starts with CERT_FAILED.
    """
    try:
        check_url(url)
    except BlockedURL:
        return "skipped", SKIPPED
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, headers=HEADERS, method=method)
            with urlopen(req, timeout=timeout) as resp:
                return "ok", str(resp.status)
        except BlockedURL:
            return "skipped", SKIPPED
        except urllib.error.HTTPError as e:
            # The error holds the server's answer. Close it, so the connection is not left open.
            # (On Python 3.9 an HTTPError without an answer, fp None, cannot be closed and has nothing to close.)
            if getattr(e, "fp", None) is not None:
                e.close()
            if method == "HEAD" and e.code in (403, 405, 501):
                continue  # Some servers reject HEAD. Try GET.
            return ("broken" if e.code in BROKEN_CODES else "manual"), str(e.code)
        except urllib.error.URLError as e:
            if isinstance(e.reason, BlockedURL):
                return "skipped", SKIPPED
            if isinstance(e.reason, socket.gaierror):
                return "broken", "host not found"
            if cert_failure(e.reason):
                return "manual", cert_detail(e.reason)
            return "manual", str(e.reason)[:60]
        except (TimeoutError, socket.timeout):
            return "manual", "timeout"
        except Exception as e:  # noqa: BLE001 - report anything else for manual review
            if cert_failure(e):
                return "manual", cert_detail(e)
            return "manual", str(e)[:60]
    return "manual", "no answer"


def listings():
    """Yield (file name, listing) for listings that have a link. Links that are not strings are left out."""
    for f in sorted((ROOT / "data").glob("*.json")):
        try:
            data = _load_json(f)
        except (OSError, ValueError):
            data = None
        if not isinstance(data, list):
            print(term_safe(f"WARNING: data/{f.name} could not be read; its links were not checked. "
                            "Run python3 validate.py for details."), file=sys.stderr)
            continue
        for r in data:
            if isinstance(r, dict) and isinstance(r.get("link"), str) and r["link"]:
                yield f.name, r


def cert_failures(out):
    """Return (number of links that failed the certificate check, number of links that were opened)."""
    opened = [o for o in out if o["state"] != "skipped"]
    return sum(1 for o in opened if o["detail"].startswith(CERT_FAILED)), len(opened)


def certificate_problem(out, fallback=None):
    """True if Python cannot check HTTPS certificates: most of the opened links failed the certificate check.

    When the check uses the macOS file (fallback; default: cert_context() is not None), one failure is
    enough: the file lacks some newer root certificates, and Install Certificates.command fixes that too.
    """
    failed, opened = cert_failures(out)
    if not failed:
        return False
    if failed * 2 > opened:
        return True
    return cert_context() is not None if fallback is None else fallback


def save(out, today=None, cert_problem=False):
    """Write the results to state/links.json: {"date", "links": {url: {"status", "code", "checked"}}}.

    With cert_problem, the file also has "certificate_problem": true (see certificate_problem()).
    """
    day = (today or date.today()).isoformat()
    links = {o["link"]: {"status": SAVED_STATES[o["state"]],
                         "code": int(o["detail"]) if o["detail"].isdigit() else None, "checked": day}
             for o in out}
    saved = {"date": day, "links": links, **({"certificate_problem": True} if cert_problem else {})}
    target = ROOT / "state" / "links.json"
    try:
        target.parent.mkdir(exist_ok=True)
        atomic_write(target, json.dumps(saved, ensure_ascii=False, indent=1))
    except OSError as e:
        print(f"WARNING: state/links.json could not be saved ({e}). The dashboard shows no broken links.",
              file=sys.stderr)


def parse_args(argv=None):
    """Read the command-line options. --help prints the help and exits; an unknown option exits with code 2."""
    parser = argparse.ArgumentParser(prog="check_links.py", description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", action="store_true", help="print the results as JSON")
    return parser.parse_args(argv)


def main(argv=None):
    configure_stdout()
    args = parse_args(argv)
    rows = list(listings())
    if not rows and not any((ROOT / "data").glob("*.json")):
        print("No listings yet. Nothing to check.")
        return 0
    with cf.ThreadPoolExecutor(16) as ex:
        results = list(ex.map(lambda fr: (fr, check(fr[1]["link"])), rows))
    out = [{"file": f, "foundation": r.get("foundation"), "program": r.get("program"),
            "link": r["link"], "state": state, "detail": detail}
           for (f, r), (state, detail) in results]
    broken = [o for o in out if o["state"] == "broken"]
    manual = [o for o in out if o["state"] == "manual"]
    skipped = [o for o in out if o["state"] == "skipped"]
    cert_problem = certificate_problem(out)
    save(out, cert_problem=cert_problem)
    failed, opened = cert_failures(out)
    warning = (f"WARNING: {CERT_HELP} Until then, {failed} of {opened} {'link' if opened == 1 else 'links'} "
               "cannot be checked.")
    if args.json:
        print(term_safe(json.dumps(out, ensure_ascii=False, indent=1)))
        if cert_problem:
            print(warning, file=sys.stderr)  # stdout has only the JSON.
    else:
        print(f"Checked {len(out)} {'link' if len(out) == 1 else 'links'}: "
              f"{len(out) - len(broken) - len(manual) - len(skipped)} ok, "
              f"{len(broken)} broken, {len(manual)} to check by hand."
              + (f" {len(skipped)} skipped ({SKIPPED})." if skipped else ""))
        if cert_problem:
            print(warning)
        for title, group in (("Broken", broken), ("Check by hand", manual), (f"Skipped, {SKIPPED}", skipped)):
            if group:
                print(f"\n{title}:")
                for o in group:
                    # The text comes from web pages: no terminal control sequences, one line per field.
                    f = {k: term_safe(o[k], keep_newlines=False) for k in ("detail", "file", "foundation", "program", "link")}
                    print(f"- [{f['detail']}] {f['file']}: {f['foundation']} – {f['program']}\n  {f['link']}")
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
