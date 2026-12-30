"""EllewenSama'nın katkı takvimini indirip yerel bir SVG dosyasına yazar."""
import argparse
import json
import os
import sys
import time
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from neon11_svg import render

LOGIN = "EllewenSama"
LEVELS = ("NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE")
QUERY = """
query Calendar($name: String!) {
  user(login: $name) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionLevel } }
      }
    }
  }
}
"""


class CalendarParser(HTMLParser):
    """Lejantı atla, yalnızca tarihi ve katkı seviyesi olan hücreleri oku."""

    def __init__(self):
        super().__init__()
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag not in ("td", "rect"):
            return
        fields = dict(attrs)
        if "data-date" in fields and "data-level" in fields:
            self.rows.append((fields["data-date"], int(fields["data-level"])))


def validated(rows, today):
    days = {}
    for stamp, level in rows:
        day = date.fromisoformat(stamp)
        if day in days or level not in range(5):
            raise ValueError("Yinelenen tarih veya geçersiz katkı düzeyi")
        days[day] = level
    if not 364 <= len(days) <= 373 or (max(days) - min(days)).days + 1 != len(days):
        raise ValueError("Eksik veya beklenmeyen takvim")
    if not -1 <= (today - max(days)).days <= 1:
        raise ValueError("Güncel takvim alınamadı")
    return days


def from_html(body, today):
    parser = CalendarParser()
    parser.feed(body)
    parser.close()
    return validated(parser.rows, today)


def from_graphql(body, today):
    obj = json.loads(body)
    if obj.get("errors"):
        raise ValueError("GitHub GraphQL takvimi alınamadı")
    weeks = obj["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return validated(((d["date"], LEVELS.index(d["contributionLevel"]))
                      for w in weeks for d in w["contributionDays"]), today)


def download(request):
    request.add_header("User-Agent", "EllewenSama-Neon11/1.0")
    with urlopen(request, timeout=20) as res:
        return res.read().decode("utf-8")


def fetch():
    today = datetime.now(timezone.utc).date()
    # Önizlemeyle aynı herkese açık takvimi kullan. Bu isteğe token eklenmez.
    sources = [(Request(f"https://github.com/users/{LOGIN}/contributions"), from_html)]
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        payload = json.dumps({"query": QUERY, "variables": {"name": LOGIN}}).encode()
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        sources.append((Request("https://api.github.com/graphql", payload, headers), from_graphql))
    for attempt in range(3):
        for request, parse in sources:
            try:
                return parse(download(request), today)
            except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError) as err:
                print(f"{request.host} · {type(err).__name__}", file=sys.stderr)
        if attempt < 2:
            time.sleep(2 ** (attempt + 1))
    raise RuntimeError("Takvim doğrulanamadı. Önceki SVG korundu.")


def generate(destination):
    days = fetch()
    svg = render(days)
    # Geçerli XML hazır olana kadar hedef dosyaya dokunma.
    ElementTree.fromstring(svg)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=destination.parent, delete=False, encoding="utf-8") as tmp:
        tmp.write(svg)
    Path(tmp.name).replace(destination)
    print(f"{LOGIN} · {min(days)} – {max(days)} · {len(days)} gün · {destination}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("neon-11.svg"))
    try:
        generate(parser.parse_args().output)
    except RuntimeError as error:
        sys.exit(str(error))
