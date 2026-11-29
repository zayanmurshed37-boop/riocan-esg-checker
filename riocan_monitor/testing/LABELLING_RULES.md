# How the test set was labelled

Labels follow RioCan's definition (MGOC50 Technical Implementation, 2.1): a record is relevant if it is about RioCan,
one of its properties or tenants, or could change RioCan's rent, occupancy, costs or rights.
3 = act on it, 2 = a clear effect, 1 = background, 0 = not relevant. Labels were drafted with Claude (allowed by the
brief), then reviewed once for consistency with the rules below.

1. **Single store openings or closings** count only if the store is at or near a RioCan property (trade area).
   One store elsewhere is *no link* (0) — e.g. a Sobeys in Halifax, a FreshCo on Broadway in Vancouver.
   Chain-wide programs (dozens of stores, new formats, a $200M investment) are *tenant health* (2).
2. **Unconfirmed speculation and opinion pieces** (stock-tip sites, "why is X in focus") are at most background (1),
   and 0 if they add no new event.
3. **Planning records** (rezonings, site plans, large housing projects): at a RioCan property = 3; a large project
   within about 500 m = 2; within about 1-2 km = 1; otherwise 0. Administrative amendments = 0.
4. **Parent-company or stock-price news** without new facts about the tenant's stores = 0.
5. **Files from another city** that Toronto only comments on (City of Markham files) = 0.
6. **ESG standard setters**: a final rule for TSX-listed issuers = 2; a proposal, consultation or monthly decision
   summary = 1; staffing, event recaps and meeting-paper notices = 0.
7. **Building permits**: new tenant fit-out or a fire at a RioCan property = 2; major work near a property = 1-2
   depending on size and distance; routine sub-permits (HVAC, plumbing, alarms, signs) = 0.
8. **Council agenda items and by-laws** (Ottawa, Calgary, Mississauga eSCRIBE agendas): procedural items, ceremonies,
   audits, road names and closures, heritage listings and reserve transfers = 0; city-wide zoning, development-charge,
   levy or property-tax items in a RioCan city = 1 while still at report or update stage (2 once a final change sets
   new costs); a rezoning near a RioCan property follows rule 3.

Limitation: most news records only have a headline (Google News), so labels and models see the same limited text.
