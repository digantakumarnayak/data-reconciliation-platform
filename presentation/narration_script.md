# Narration script

## Slide 1

Welcome. This session introduces the Data Reconciliation Platform, an IBM asset that reconciles records across up to three source systems, even when those systems do not share the same identifiers, formats, or field names. We will cover the problem it solves, the reconciliation scenarios it supports, a walkthrough of the workbench using real input and output data, and the value for you and for IBM.

## Slide 2

The problem is common to many organisations. One business event, such as an expense claim or a payment, is recorded in several systems. The identifiers do not match: the same employee may appear with three slightly different email addresses. Field names differ in every system. Teams fall back on spreadsheets, which are slow, hard to repeat, and leave no audit trail. Exceptions such as missing records or amount differences are easy to miss. And because every client is different, hard-coded scripts do not travel from one engagement to the next.

## Slide 3

Here is how it works. You upload up to three source files, plus an input layout that describes each file and an output layout that defines the columns you want back. You configure the strategy, the matching keys and the comparison fields in the web workbench. A set of specialised agents then does the work: schema discovery, matching, discrepancy detection, resolution recommendations and reporting. Finally, you download an Excel workbook in your own column layout. Everything is driven by configuration, so there is no client-specific code.

## Slide 4

The platform supports five reconciliation scenarios. Hierarchical is for systems that share an identifier, tried as primary key first and then secondary. Composite is for when there is no shared identifier, so records are matched on a combination of fields such as date and amount. Fuzzy is for identifiers that are similar but not identical, such as email addresses. Hybrid applies rules first and then uses a large language model for one-to-many and many-to-one cases; its rules phase runs on its own if no model is configured. And the LLM option lets the model decide when there is no common key at all, which requires a provider such as Groq, Ollama, watsonx, or OpenAI. Today we run the fuzzy scenario end to end; the hybrid and LLM scenarios are not shown live.

## Slide 5

Here is the input. Three systems, HR, Finance and Payroll, each hold the same expenses. Notice that the column names differ in every file, and the email addresses differ by domain and punctuation. For example, John Doe appears as john dot doe at acme dot com, john dot doe at acme dot co dot uk, and johndoe at acme dot com. There are also spelling differences, such as Johanson and Johnson, and some deliberate exceptions: a different person on the same row, and records that exist in only one system. The input and output layouts are supplied as simple text files.

## Slide 6

This is the workbench, running in the browser. On the first tab you upload the three source files, then load the input layout, from which the platform reads each source's field list. You then load the output layout, which defines the columns of the result workbook. You can deselect any column you do not need. Three system columns are always added: the reconciliation date, a match flag, and the match status and reason.

## Slide 7

On the configuration tab we choose the fuzzy strategy. We map the matching key across the three sources: employee email, staff email, and user email, set as a fuzzy primary key. Then we add comparison fields: amount as numeric, date, category as fuzzy, and department as exact. The dropdowns are filled from the layout file, so no code is needed. We save, and the configuration is stored as a client file that can be reused.

## Slide 8

Back on the first tab we click Start processing. The workbench reports that it matched 9 of 14 records and offers the result workbook for download. Let us look at what is inside.

## Slide 9

This is the real output. Each row is one reconciled record, with the identifiers from each source side by side, a match flag, and a plain-language reason. Green rows matched across all three systems, even though the emails differ. Red rows are exceptions, each with its reason: for example, a record only in source one, a record only in source two, or a pair that matched in sources two and three but is missing from source one. The workbook also carries every source field for each record, in the layout the client defined.

## Slide 10

The run reconciled 14 records. 9 matched across all three systems and 5 are exceptions for review. Let us look at the exceptions. Fredrick Wilson in source one and Sarah Wilson in sources two and three share a date, amount, and category, but their emails are too different to pair, so they are reported as separate rows for a reviewer to confirm. Three webcam claims by different people on different dates are each reported on their own. Near-identical emails for the same person, such as Johanson and Johnson, still match. On our composite test files, the platform grouped the twelve records by date and amount. None counted as matched, because the status vocabulary differs between systems, completed versus success versus posted. It reported this and recommended a synonym map. So reconciliation explains why records differ, not only that they differ.

## Slide 11

For the client, the benefits are practical. Fuzzy and composite matching find records that exact lookups miss. Reviewers focus on the exceptions, each with a stated reason. The output follows your own layout, so there is no post-processing. New sources and fields are mapped in the workbench without code. Saved configurations and a reconciliation date on every row make the process repeatable and auditable. And resolution recommendations tell the team what to change. We would confirm the quantified savings in a pilot on your own data.

## Slide 12

For IBM, this is a strong reusable asset. The matching logic is configuration, not code, so one asset can be configured for different clients and industries. Layout-driven setup shortens onboarding. The LLM client already supports watsonx, alongside Groq, Ollama, and OpenAI. A common adapter interface and a modular agent design make it extensible, and it combines true three-way matching with fuzzy, composite, and LLM-assisted strategies in one tool. Improvements from each engagement can be folded back into the asset.

## Slide 13

To close, we propose four next steps. Share a representative sample of your three source systems and their layouts. We configure and run it in the workbench. We review matches and exceptions together and agree measurable success criteria. Then we plan the rollout, including connectors, scheduling, LLM options such as watsonx, and security requirements. Thank you.
