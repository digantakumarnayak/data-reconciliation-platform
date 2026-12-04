from pathlib import Path

p = Path(".bob/tmp/v4/content.py")
s = p.read_text(encoding="utf-8")

edits = [
    ('each run gets its own file.", 0)', 'each run gets its own file.", 1)'),
    ('one hundred and five rows across twenty seven columns.", 0)', 'one hundred and five rows across twenty seven columns.", 2)'),
    ('Let us look at each part in Excel.", 0)', 'Let us look at each part in Excel.", 3)'),
    ("Then, on the results sheet, filter the match flag column to N, to list only the records that need attention.",
     "Then, on the results sheet, switch on an Excel filter and set the match flag column to N, to list only the records that need attention."),
]
for old, new in edits:
    assert old in s, old
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("patched")
