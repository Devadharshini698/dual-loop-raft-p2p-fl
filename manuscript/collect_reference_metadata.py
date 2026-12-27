"""Snapshot publisher/official bibliography metadata for manuscript review."""
import json
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

DOIS = {
    "DautovHusom2024": "10.1145/3643915.3644093",
    "ChandraToueg1996": "10.1145/226643.226647",
    "Hayashibara2004": "10.1109/reldis.2004.1353004",
    "Das2002": "10.1109/dsn.2002.1028914",
    "Dadgar2018": "10.1109/dsn-w.2018.00017",
    "Bifet2007": "10.1137/1.9781611972771.42",
    "Shiozaki2025": "10.1109/ipdpsw66978.2025.00091",
}
OFFICIAL = {
    "Ongaro2014": "https://www.usenix.org/conference/atc14/technical-sessions/presentation/ongaro",
    "McMahan2017": "https://proceedings.mlr.press/v54/mcmahan17a.html",
    "Collins2021": "https://proceedings.mlr.press/v139/collins21a.html",
    "Geifman2019": "https://proceedings.mlr.press/v97/geifman19a.html",
    "Beutel2020": "https://arxiv.org/abs/2007.14390",
}


def read(url):
    req = urllib.request.Request(url, headers={"User-Agent": "ManuscriptMetadataReview/1.0"})
    return urllib.request.urlopen(req, timeout=20).read()


class Meta(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = {}

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        a = dict(attrs)
        name = a.get("name", "")
        if name.startswith("citation_"):
            self.values.setdefault(name, []).append(a.get("content", ""))


records = {}
for key, doi in DOIS.items():
    url = "https://api.crossref.org/works/" + doi
    item = json.loads(read(url))["message"]
    published = item.get("published") or item.get("issued") or {}
    records[key] = {
        "source": url, "doi": doi, "title": item["title"][0],
        "authors": [" ".join(filter(None, (a.get("given"), a.get("family"))))
                    for a in item.get("author", [])],
        "year": published.get("date-parts", [[None]])[0][0],
        "venue": item.get("container-title", [""])[0],
    }
swim_year_source = "https://api.openalex.org/works/https://doi.org/10.1109/dsn.2002.1028914"
records["Das2002"]["year"] = json.loads(read(swim_year_source))["publication_year"]
records["Das2002"]["year_source"] = swim_year_source
for key, url in OFFICIAL.items():
    parser = Meta()
    parser.feed(read(url).decode("utf-8", errors="replace"))
    data = parser.values
    date = (data.get("citation_publication_date") or data.get("citation_date") or [""])[0]
    records[key] = {
        "source": url, "doi": None,
        "title": data.get("citation_title", [""])[0],
        "authors": data.get("citation_author", []),
        "year": int(date[:4]) if date[:4].isdigit() else None,
        "venue": (data.get("citation_conference_title") or
                  data.get("citation_journal_title") or ["preprint"])[0],
    }
payload = {"retrieved_utc": datetime.now(timezone.utc).isoformat(),
           "records": records,
           "note": "SWIM Crossref issued year missing; 2002 corroborated by the linked OpenAlex DOI record."}
out = Path(__file__).with_name("literature-verification.json")
out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
for key, item in records.items():
    print(key, item["year"], item["title"], len(item["authors"]))
