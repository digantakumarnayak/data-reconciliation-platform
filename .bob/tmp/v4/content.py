"""Narration beats for the rebuilt tail of the demo video (v4).

Each beat is (text, k): k is the reveal state the slide moves to when the beat starts.
"""

ORDER = ["overview", "runcols", "sources", "details", "missing", "summary", "review", "closing"]

BEATS = {
    "overview": [
        ("Every run exports an Excel audit workbook. It is named with the matching strategy and a timestamp, so each run gets its own file.", 1),
        ("The workbook has two sheets. The Reconciliation Results sheet has one row per reconciled record, and its size follows your data. In this demo run that is one hundred and five rows across twenty seven columns.", 2),
        ("The columns fall into five bands: the run result, then the values from each of the three sources, and finally the discrepancy details. The Summary sheet adds the headline numbers for the run. Let us look at each part in Excel.", 3),
    ],
    "runcols": [
        ("Here is the Reconciliation Results sheet, exactly as it appears in Excel. The first six columns describe the outcome for each record.", 0),
        ("Record number and reconciliation date identify the row, and the run it came from.", 1),
        ("The match flag is Y when every compared field agrees, and N when anything differs. Cells marked N are shaded red, so problems stand out at once.", 2),
        ("The confidence score shows how closely the sources agree. Record one scores seventy point eight three percent, while record six, where only the merchant name differs, scores ninety seven point three seven percent.", 3),
        ("Match status puts the result in words, such as value mismatch, and key values shows the field that links the three records, here the account number.", 4),
    ],
    "sources": [
        ("Columns G to Z hold the evidence. Source one comes first, in columns G to M, with its original column names kept and a source one prefix.", 1),
        ("Source two follows in columns N to S. It calls the identifier T X N ID, where source one says transaction ID.", 2),
        ("Source three fills columns T to Z, and calls the same identifier trans ID.", 3),
        ("Because all three sources sit on the same row, you can compare what each system holds for the same record, without opening any other file.", 4),
        ("In record one, source one says completed, source two says success, and source three says complete. That difference is exactly why the record is flagged.", 5),
    ],
    "details": [
        ("The last column, A A, holds the discrepancy details. It names each field that differs, and lists what every source holds, in source order.", 1),
        ("Record one differs on status, and on merchant.", 2),
        ("Record three differs on amount, where source two reads seventy five thirty against seventy five twenty five elsewhere, and on merchant, where source two says Target Corp.", 3),
        ("Record six differs only on the merchant name, Best Buy against Best Buy Co.", 4),
        ("So a reviewer sees the evidence in the row itself, and does not need to go back to the source files.", 5),
    ],
    "missing": [
        ("Not every row is a mismatch. Record sixty three matched in all three sources, so its flag is Y, shaded green, and its confidence is one hundred percent.", 1),
        ("Records one hundred and one and one hundred and five are missing records. Record one hundred and one exists only in source one, and record one hundred and five only in source three, so the other source columns stay empty and the confidence is zero percent.", 2),
        ("Across the whole run, four records matched, ninety six show a value mismatch, and five are missing from one or more sources. That makes one hundred and five records in total.", 3),
    ],
    "summary": [
        ("The Summary sheet gives the run at a glance. The first rows identify the run: the client, the matching strategy, and the date and time of execution, so every workbook carries its own audit stamp.", 1),
        ("Next come the headline numbers: one hundred and five total records, four matched, one hundred and one discrepant, and a match rate of three point eight one percent.", 2),
        ("Then a breakdown by category: seventy multi field mismatches, fourteen that differ only on merchant, eleven only on status, one only on amount, four matched, and five missing records.", 3),
        ("The last block counts mismatches by field. Merchant appears eighty one times, status seventy seven, and amount nineteen, so the team knows exactly where to focus first.", 4),
    ],
    "review": [
        ("A typical review takes three steps. Start with the Summary sheet, to see how large the problem is and which fields cause most of it.", 1),
        ("Then, on the results sheet, switch on an Excel filter and set the match flag column to N, to list only the records that need attention.", 2),
        ("For each record, read the discrepancy details and compare the source columns side by side.", 3),
        ("The workbook is an ordinary Excel file, so it can be filtered, sorted, annotated and shared with reviewers and auditors without any special tool.", 4),
    ],
    "closing": [
        ("In conclusion, the Generic Data Reconciliation Platform provides a robust, autonomous and extensible approach to enterprise reconciliation.", 0),
        ("Multi agent matching, fuzzy matching, AI auto discovery and the Excel audit workbook turn a slow manual comparison into a result that is fast, explainable and auditable.", 0),
        ("Thank you for watching. The IBM Data Services Practice would love to explore how this platform can work with your data.", 1),
    ],
}
