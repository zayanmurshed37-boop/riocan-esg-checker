"""Source registry (sources.json) and source-reliability rules."""
import json
from urllib.parse import urlparse

CHECKERS = {  # id -> label shown on the dashboard
    "esg": "ESG & disclosure standards",
    "policy": "Policy & incentives",
    "industry": "Industry bodies",
    "peers": "Peer REITs",
    "tenants": "Tenants",
    "regional": "Regional retail & planning",
    "planning": "Planning applications & council",
    "municipal": "Municipal permits",
}

# Official bodies and company release wires -> primary source, High reliability
OFFICIAL_DOMAINS = [
    "gc.ca", "canada.ca", "ontario.ca", "alberta.ca", "quebec.ca", "gov.bc.ca", "toronto.ca", "ottawa.ca",
    "calgary.ca", "edmonton.ca", "vancouver.ca", "montreal.ca", "securities-administrators.ca", "osc.ca",
    "osc.gov.on.ca", "ifrs.org", "frascanada.ca", "gresb.com", "sciencebasedtargets.org", "cdp.net",
    "realpac.ca", "bomacanada.ca", "uli.org", "naiop.org", "saveonenergy.ca",
    "choicereit.ca", "smartcentres.com", "ctreit.com", "crombie.ca", "alliedreit.com", "kimcorealty.com",
    "federalrealty.com", "riocan.com", "corp.canadiantire.ca", "loblaw.ca", "sobeys.com", "dollarama.com",
    "newswire.ca", "globenewswire.com", "businesswire.com", "prnewswire.com",
]
# Established news outlets -> secondary source, Medium reliability (check against the original)
ESTABLISHED_MEDIA = [
    "theglobeandmail.com", "cbc.ca", "ctvnews.ca", "bnnbloomberg.ca", "financialpost.com", "nationalpost.com",
    "thestar.com", "cp24.com", "citynews.ca", "globalnews.ca", "reuters.com", "bloomberg.com", "apnews.com",
    "retail-insider.com", "renx.ca", "canadiangrocer.com", "calgaryherald.com", "edmontonjournal.com",
    "ottawacitizen.com", "vancouversun.com", "montrealgazette.com", "lapresse.ca", "ledevoir.com",
    "thecanadianpressnews.ca", "dailyhive.com", "storeys.com", "biv.com", "yahoo.com",
]


def load_sources(enabled_only=True):
    with open("sources.json", encoding="utf-8") as f:
        srcs = json.load(f)["sources"]
    return [s for s in srcs if s.get("enabled")] if enabled_only else srcs


def _domain_in(domain, domains):
    return any(domain == d or domain.endswith("." + d) for d in domains)


def classify(url):
    """Return (is_primary, reliability) for an article's original website."""
    domain = urlparse(url or "").netloc.lower().removeprefix("www.")
    if _domain_in(domain, OFFICIAL_DOMAINS):
        return True, "High"
    if _domain_in(domain, ESTABLISHED_MEDIA):
        return False, "Medium"
    return False, "Low"
