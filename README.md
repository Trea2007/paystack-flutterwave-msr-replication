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
| human_checks/screening_check_round1.csv | First blind screening check by the first author (24 projects): their decision, the screening decision, agreement |
| human_checks/screening_round2_sample.json | Seed (20261228) and study numbers of the second screening sample |
| human_checks/screening_check_round2.json | Second blind screening check (24 projects): sample number, study number, first author's decision, screening decision |
| human_checks/coding_check_first_author.json | First author's blind coding of 12 projects (two could not be opened), the existing codes, agreement and kappa |

Percentages leave out projects coded not applicable (na) or unclear for a check, as the study protocol requires.

Projects are identified only by study number (R0001 to R0402). The list linking study numbers to repository
names and frozen commits is withheld so that projects with weaknesses are not named; it is available from the authors on request.
Running collect_data.py on a later date will return different repositories, because GitHub changes over time.
