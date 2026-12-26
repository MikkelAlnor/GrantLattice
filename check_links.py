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
"""
import sys
if sys.version_info < (3, 8):
    print("GrantLattice needs Python 3.8 or newer. You have %d.%d. "
          "Install Python from https://www.python.org/downloads/" % sys.version_info[:2])
    sys.exit(1)
import concurrent.futures as cf
import http.client
import ipaddress
import json
import socket
from datetime import date
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from build import atomic_write, configure_stdout, term_safe
from validate import _load_json, _valid_https_url

ROOT = Path(__file__).parent
HEADERS = {"User-Agent": "Mozilla/5.0 (GrantLattice link check)"}
BROKEN_CODES = {404, 410}
MAX_REDIRECTS = 5
SKIPPED = "not a public https URL"
# Names in state/links.json for the states of check(). "manual" is "check by hand".
# "skipped" links were not opened (see the module text); they are saved as "check".
SAVED_STATES = {"ok": "ok", "broken": "broken", "manual": "check", "skipped": "check"}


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
    for handler in (urllib.request.ProxyHandler({}), urllib.request.UnknownHandler(), PublicHTTPSHandler(),
                    SafeRedirectHandler(), urllib.request.HTTPDefaultErrorHandler(),
                    urllib.request.HTTPErrorProcessor()):
        op.add_handler(handler)
    return op


def urlopen(req, timeout):
    """Open req with opener() (public https only). Tests replace this function."""
    return opener().open(req, timeout=timeout)


def check(url, timeout=15):
    """Return (state, detail). state is 'ok', 'broken', 'manual' or 'skipped' (not a public https URL)."""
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
            if method == "HEAD" and e.code in (403, 405, 501):
                continue  # Some servers reject HEAD. Try GET.
            return ("broken" if e.code in BROKEN_CODES else "manual"), str(e.code)
        except urllib.error.URLError as e:
            if isinstance(e.reason, BlockedURL):
                return "skipped", SKIPPED
            if isinstance(e.reason, socket.gaierror):
                return "broken", "host not found"
            return "manual", str(e.reason)[:60]
        except (TimeoutError, socket.timeout):
            return "manual", "timeout"
        except Exception as e:  # noqa: BLE001 - report anything else for manual review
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


def save(out, today=None):
    """Write the results to state/links.json: {"date", "links": {url: {"status", "code", "checked"}}}."""
    day = (today or date.today()).isoformat()
    links = {o["link"]: {"status": SAVED_STATES[o["state"]],
                         "code": int(o["detail"]) if o["detail"].isdigit() else None, "checked": day}
             for o in out}
    target = ROOT / "state" / "links.json"
    try:
        target.parent.mkdir(exist_ok=True)
        atomic_write(target, json.dumps({"date": day, "links": links}, ensure_ascii=False, indent=1))
    except OSError as e:
        print(f"WARNING: state/links.json could not be saved ({e}). The dashboard shows no broken links.",
              file=sys.stderr)


def main(argv=None):
    configure_stdout()
    argv = sys.argv[1:] if argv is None else argv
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
    save(out)
    if "--json" in argv:
        print(term_safe(json.dumps(out, ensure_ascii=False, indent=1)))
    else:
        print(f"Checked {len(out)} links: {len(out) - len(broken) - len(manual) - len(skipped)} ok, "
              f"{len(broken)} broken, {len(manual)} to check by hand."
              + (f" {len(skipped)} skipped ({SKIPPED})." if skipped else ""))
        for title, group in (("Broken", broken), ("Check by hand", manual), (f"Skipped, {SKIPPED}", skipped)):
            if group:
                print(f"\n{title}:")
                for o in group:
                    # The text comes from web pages: no terminal control sequences, one line per field.
                    f = {k: term_safe(o[k], keep_newlines=False) for k in ("detail", "file", "foundation", "program", "link")}
                    print(f"- [{f['detail']}] {f['file']}: {f['foundation']} – {f['program']}\n  {f['link']}")
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
