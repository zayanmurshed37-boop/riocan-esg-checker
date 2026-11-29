"""RioCan's definition of relevance (MGOC50 Technical Implementation, section 2.1) and the prompts that use it.

Scale 0-3 (2 and 3 are shown as alerts):
  3 highly relevant - act on it      2 relevant - a clear effect
  1 mildly relevant - background     0 not relevant
"""

MAX_SCORE = 3
ALERT = 2  # scores of 2 and 3 are alerts

SCALE = {
    3: "Highly relevant: act on it (e.g. an anchor tenant's insolvency, a rezoning approved at a RioCan site)",
    2: "Relevant: a clear effect (e.g. tenant results with store counts or same-store sales, a new tenant in one unit)",
    1: "Mildly relevant: background (e.g. a competing landlord's quarterly results)",
    0: "Not relevant",
}

WAYS = {  # the six ways news reaches RioCan
    "tenant_health": "Tenant health: a tenant's insolvency, closures across a chain, results with store counts or same-store sales",
    "trade_area": "Trade area: a similar store opening or closing near a property, a large housing project, a new transit line",
    "property_change": "Change at a property: a new tenant's fit-out, an emptied unit, demolition, rezoning, a fire",
    "rules_costs": "Rules and costs: zoning, development charges, property tax, rent rules, ESG/securities rules for TSX-listed landlords",
    "capital_market": "Capital and market: a competing landlord adding large space in RioCan's cities, a merger, an interest-rate change",
    "riocan_itself": "RioCan itself: RioCan's announcements, joint ventures and officers",
}

NOT_RELEVANT = {  # the three reasons a record is not relevant
    "no_link": "No link: a place with no RioCan property, or a company that is neither a RioCan tenant nor a competitor",
    "no_effect": "A link with no effect: routine work at a RioCan site (HVAC, roofing), or tenant news that leaves its stores untouched (a product recall, a supplier deal)",
    "false_link": "A false link: a name that only looks like a match (a street called Winners Circle, another landlord's centre with the same name)",
}

DEFINITION = """RioCan is a Canadian real estate investment trust (TSX-listed). It owns about 170 properties,
mostly grocery-anchored shopping centres and mixed-use sites, 57.6% of its value in the Greater Toronto Area,
then Calgary, Ottawa, Edmonton, Vancouver and Montreal. It earns rent from tenants such as grocery stores,
pharmacies and discount stores (largest: Canadian Tire, TJX, Loblaws/Shoppers Drug Mart, Metro, Cineplex,
Dollarama, Sobeys, Walmart). A record is RELEVANT if it is about RioCan, one of its properties or tenants,
or could change RioCan's rent, the occupancy of its properties, their costs, or RioCan's rights."""


def _bullets(d):
    return "\n".join(f"- {k}: {v}" for k, v in d.items())


EXTRACT_PROMPT = """Extract the facts of this record into a fixed format. Do not judge relevance yet.

SOURCE: {source}
TITLE: {title}
DATE: {date}
TEXT:
{text}

Return ONLY a JSON object:
{{"event": "one sentence: what happened, with the record's own numbers, place and date",
  "event_type": "store_opening | store_closing | expansion | results | insolvency | merger_acquisition | new_rule | proposed_rule | consultation | development | policy_incentive | commentary | other",
  "companies": ["company or brand names in the record"],
  "places": ["cities, provinces or addresses in the record"],
  "numbers": ["amounts, counts, percentages or dates stated in the record"],
  "official_or_final": true or false}}"""

GATE_PROMPT = DEFINITION + """

Answer one question: is this record relevant to RioCan? Use only the record and the FACTS looked up by code.

Relevant if any one of these is true:
- It names RioCan, one of its properties or one of its tenants (and the news touches that tenant's stores or business).
- It is about a site near a RioCan property: a permit, a rezoning, a store opening or closing, a large housing project, a transit line.
- It affects a tenant's whole chain: insolvency, closures or openings, a takeover, results with store counts or same-store sales.
- It changes rules or costs where RioCan owns property: zoning, development charges, property tax, rent rules.
- It changes RioCan's market: a competing landlord adding large retail space in RioCan's cities, a merger, an interest-rate change.
- It is an ESG standard, securities rule or rating that applies to a landlord listed on the Toronto Stock Exchange.
Not relevant if any one of these is true:
""" + _bullets(NOT_RELEVANT) + """

RECORD (checker: {checker}; source: {source})
TITLE: {title}
EXTRACTED: {extracted}

FACTS LOOKED UP BY CODE:
{facts}

Return ONLY a JSON object:
{{"relevant": true or false, "reason": "one sentence", "not_relevant_reason": "no_link | no_effect | false_link | null"}}"""

SCORE_PROMPT = DEFINITION + """

News reaches RioCan in six ways:
""" + _bullets(WAYS) + """

Score from 0 to 3:
""" + "\n".join(f"- {k}: {v}" for k, v in SCALE.items()) + """

Worked examples (other records; scores follow RioCan's own examples of each level):
1. "Big-box retailer files for creditor protection, will close 40 of its 90 Canadian stores" (the retailer is a
   RioCan tenant) -> way tenant_health; touches: the retailer's units in RioCan centres; effect: lost rent and
   empty units; direction: bad; score 3.
2. "Competing REIT reports Q3 results; occupancy steady at 97%" -> way capital_market; touches: no specific
   property; effect: background on market conditions; direction: unclear; score 1.
3. "Standards board finalises climate disclosure standard; mandatory for TSX-listed issuers from 2027"
   -> way rules_costs; touches: RioCan's annual reporting; effect: new disclosure work and cost; direction:
   bad (cost) but expected; score 2.
4. "Top-10 RioCan tenant reports Q3 results: same-store sales up 3%, 12 stores opened" -> way tenant_health;
   touches: the tenant's stores in RioCan centres; effect: a healthier tenant supports rent and occupancy;
   direction: good; score 2 (RioCan's definition: results with store counts or same-store sales = 2).
5. "City approves rezoning of a site RioCan owns" -> way property_change; touches: that RioCan property;
   effect: changes what RioCan can build or lease there; direction: unclear; score 3.

RECORD (checker: {checker}; source: {source}; outlet: {outlet})
TITLE: {title}
DATE: {date}
TEXT:
{text}

EXTRACTED: {extracted}

FACTS LOOKED UP BY CODE (use these, do not guess other facts):
{facts}

PASSAGES FROM RIOCAN'S OWN DOCUMENTS (cite like (p. 12) if you use one):
{passages}

Write the explanation FIRST, then the score, so the score follows from the reasoning.
Use only numbers and property names that appear in the record or the facts.
Return ONLY a JSON object:
{{"what_happened": "what happened, with the record's numbers, place and date",
  "touches": "which RioCan property or tenant it touches, or 'none'",
  "effect": "how it changes rent, occupancy, costs or risk for RioCan",
  "direction": "good | bad | unclear",
  "way": "tenant_health | trade_area | property_change | rules_costs | capital_market | riocan_itself | none",
  "score": 0, 1, 2 or 3,
  "headline": "short plain-English headline",
  "summary": "2 sentences: what happened",
  "topic": "one or two words, e.g. Disclosure Standards, Store Closure, Expansion, Acquisition, Development, Zoning",
  "status": "Final | Proposed – not yet final | Consultation | Announcement | Commentary",
  "confirmed": true if official or an event that has happened, false for rumours, plans or opinion,
  "next_step": "one cautious suggested action for RioCan staff"}}"""

# Words that show a story is about the whole company, not one store (then the place rule is not used)
COMPANY_WIDE = ["million", "billion", "stores", "locations", "outlets", "format", "banner", "across canada",
                "nationwide", "chain-wide", "all of its"]


def place_rule(text, score):
    """Tenant news about ONE store in a place where RioCan has no property is 'no link' (score 0).
    Company-wide news is left to the model. Returns (new_score, reason or None)."""
    from regions import places_outside_riocan
    outside = places_outside_riocan(text)
    if outside and score > 0 and not any(w in (text or "").lower() for w in COMPANY_WIDE):
        return 0, f"Code check: the story is about one store in {', '.join(outside)}, where RioCan has no property (no link)."
    return score, None
