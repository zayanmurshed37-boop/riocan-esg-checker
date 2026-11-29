"""Shows how keyword, embedding and hybrid search pick different RioCan report passages.

Run:  python compare_retrieval.py   -> data/retrieval_comparison.txt
"""
from riocan_docs import find_relevant

QUERIES = [
    "Company must disclose carbon emissions from tenants' electricity use",   # different words, same meaning as Scope 3
    "CSDS 2 climate disclosure standard adoption",                             # exact standard name
    "Who on the board oversees climate risk?",
    "Landlords and tenants agree to share energy data in leases",              # green leases, different words
    "Flooding and extreme heat could damage shopping centres",                 # physical climate risk
]

lines = []
for q in QUERIES:
    lines.append("=" * 100)
    lines.append(f"QUERY: {q}")
    for method in ("keyword", "embedding", "hybrid"):
        lines.append(f"\n  -- {method.upper()} --")
        for p in find_relevant(q, top_k=3, method=method):
            lines.append(f"  {p.get('doc', '')[:28]:<28} p.{p['page'] or '-':>3}  {p['text'][:130]}...")
    lines.append("")

with open("data/retrieval_comparison.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("\n".join(lines))
print("\nSaved data/retrieval_comparison.txt")
