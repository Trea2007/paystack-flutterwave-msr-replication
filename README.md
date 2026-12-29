# Replication package: Security practices in Paystack and Flutterwave integrations (MSR study)

| File | What it is |
|---|---|
| collect_data.py | Searches GitHub, removes duplicates, orders projects at random (seed 20261221) and records each project's commit |
| run_info.json | Settings of the run: collection date 21 Dec 2026, minimum stars 1, pushed since 21 Dec 2025, seed |
| search_log.csv | Every GitHub search query, its result count and time |
| screening_decisions.csv | Include or exclude decision and exclusion code (E1 to E7) for the 120 screened projects |
| coding_results.csv | Codes for checks P1 to P5 and the main risk outcome for the 33 included projects |
| analysis.py | Computes the percentages and 95% Wilson confidence intervals from coding_results.csv |
| results_summary.json | Output of analysis.py |
| coding_second_pass_check.json | Second line-by-line review of 12 sampled projects: first and second codes, agreement and kappa |

Projects are identified only by study number (R0001 to R0402). The list linking study numbers to repository
names is withheld so that projects with weaknesses are not named; it is available from the authors on request.
Running collect_data.py on a later date will return different repositories, because GitHub changes over time.
