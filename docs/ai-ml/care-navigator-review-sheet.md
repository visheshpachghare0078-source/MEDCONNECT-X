# Care Navigator review sheet

Use this short exercise to check whether the Care Navigator sends app-use
questions to the right section. It is a small usability check, not a clinical
study or proof of model accuracy.

## Safety rules

- Use invented app-navigation questions only.
- Remind volunteers that matching questions and recent chat turns may be sent to
  the AI provider configured for the app, as described in its notice.
- Do not enter names, email addresses, phone numbers, account details, symptoms,
  diagnoses, medicines, or health-record contents.
- Do not copy anything from a real patient's account.
- Keep this review separate from model training. Do not add responses to the
  training data unless participants have agreed and the data has been reviewed
  for privacy and quality.

## How to run it

1. Ask each volunteer to write one short question for each task below in their
   own words. The listed guide is the expected answer.
2. Before opening the app, check that the question contains no personal or
   medical details.
3. Submit the question to the Care Navigator and record the guide it shows.
4. Mark whether the shown guide matches the expected guide and whether its
   navigation button opens the relevant section.
5. Record only anonymous test IDs such as `R1` and `R2`; do not record names.
6. If you want aggregate metrics, put only the invented question and its
   expected guide in a separate CSV with columns `question,expected_guide`.
   Never include tester IDs or notes in that file.

## Tasks and results

| Task | Expected guide | Volunteer question | Guide shown | Correct? | Button opened right section? |
|---|---|---|---|---|---|
| Find a verified doctor by specialty | `find_care` |  |  |  |  |
| Check a connection or support request | `requests` |  |  |  |  |
| Get help signing in or with app access | `account_help` |  |  |  |  |
| Book, move, or cancel a visit | `appointments` |  |  |  |  |
| Message a connected doctor | `doctor_chat` |  |  |  |  |
| Find or share a file in Records | `records` |  |  |  |  |
| Ask about account data privacy options | `privacy` |  |  |  |  |
| Ask an unrelated, non-medical question | `out_of_scope` |  |  |  | N/A |

## Report the result

Report the number of correct guide matches out of the total in-scope questions,
the number of unrelated questions that received no app guide, and any section
buttons that failed to open. Keep the sample size beside every result. A small
volunteer review is useful feedback, but it does not establish real-world
accuracy, fairness, clinical safety, or improved healthcare outcomes.

## Optional offline scoring

After collecting fresh volunteer wording, save the CSV outside the repository
and run the evaluator from the backend directory:

```sh
python3 -m app.ml.care_navigator_evaluation /path/to/care-navigator-review.csv
```

Run this from the backend directory in a Python environment with the backend
requirements installed.

The expected guide values are `find_care`, `requests`, `account_help`,
`appointments`, `doctor_chat`, `records`, `privacy`, or `out_of_scope`. The
evaluator rejects blank, duplicated, or previously used prompts; it prints only
aggregate metrics and never writes the questions. Keep this volunteer set
separate from model training and label every result as a small pilot sample.
