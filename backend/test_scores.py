from rapidfuzz import fuzz

def localpart(email):
    return email.split("@")[0] if "@" in email else email

pairs = [
    ("fredrick.wilson@acme.com", "sarah.wilson@acme.co.uk",  "s1 vs s2 (should NOT match)"),
    ("fredrick.wilson@acme.com", "sarahwilson@acme.com",     "s1 vs s3 (should NOT match)"),
    ("sarah.wilson@acme.co.uk",  "sarahwilson@acme.com",     "s2 vs s3 (SHOULD match)"),
    ("john.doe@acme.com",        "john.doe@acme.co.uk",      "s1 vs s2 john (SHOULD match)"),
    ("john.doe@acme.com",        "johndoe@acme.com",         "s1 vs s3 john (SHOULD match)"),
    ("mich.brown@acme.com",      "michael.brown@acme.co.uk", "s1 vs s2 brown (SHOULD match)"),
    ("mich.brown@acme.com",      "michaelbrown@acme.com",    "s1 vs s3 brown (SHOULD match)"),
    ("robert.johanson@acme.com", "robert.johnson@acme.co.uk","s1 vs s2 robert (SHOULD match)"),
    ("robert.johanson@acme.com", "robertjohnson@acme.com",   "s1 vs s3 robert (SHOULD match)"),
]

threshold = 0.70
print(f"{'Pair':<50} {'lp1':<20} {'lp2':<20} {'ratio':>6} {'token':>6} {'weighted':>9} {'match?':>7}")
print("-" * 120)
for s1, s2, label in pairs:
    lp1 = localpart(s1.lower())
    lp2 = localpart(s2.lower())
    r = fuzz.ratio(lp1, lp2) / 100.0
    t = fuzz.token_set_ratio(lp1, lp2) / 100.0
    w = 0.7 * r + 0.3 * t
    result = "YES" if w >= threshold else "NO"
    print(f"{label:<50} {lp1:<20} {lp2:<20} {r:>6.2f} {t:>6.2f} {w:>9.2f} {result:>7}")
