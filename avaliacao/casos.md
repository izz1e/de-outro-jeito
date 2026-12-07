# Evaluation plan

For each test with live generation, record the file, pages, model, prompt version, result, latency, and estimated cost. Use original or openly available material. List the relationships or facts each output should preserve before running the test so prompt versions can be compared under the same criteria.

| Case | Action | Success criteria |
| --- | --- | --- |
| 01 | Generate a mitral valve analogy from an excerpt that explains pressure differences | Links opening and closing to the correct pressure differences and identifies where the analogy stops working. |
| 02 | Request another analogy for case 01 | Uses a different scene and preserves the same physiological relationships. |
| 03 | Generate a summary from a page with a one-way diagram | Preserves the order of the boxes, the direction of the arrows, and the page reference. |
| 04 | Generate a summary from an excerpt that groups concepts into categories | Shows the categories as branches and labels connections without inventing causal relationships. |
| 05 | Generate review questions from two complementary pages | Produces three questions answerable from the selected material, each with a correct reference. |
| 06 | Open the review from case 05 | Shows one question at a time and reveals the answer when the learner selects **Ver resposta**. |
| 07 | Generate a diagram from a legible scanned PDF | Uses the labels or visual structure of the scan and cites the correct page number. |
| 08 | Request a concept absent from the selected material | Asks the learner to choose another concept or select different pages. |
| 09 | Select pages beyond the end of the document | Shows the last valid page number and lets the learner correct the selection. |
| 10 | Upload a corrupted or password-protected PDF | Explains the issue and lets the learner open another file. |
| 11 | Generate a summary from an excerpt describing a complete cycle | Chooses a cycle diagram, preserves the order, and shows the return arrow to the first step. |
| 12 | Generate flashcards from an excerpt with several facts | Shows one question at a time, reveals the answer and source when flipped, and displays the front when moving to another card. |
| 13 | Generate a visual summary and flashcards when a paragraph contradicts a figure caption | Displays a warning with source pages and leaves out cards involving the flagged terms. |
| 14 | Repeat the same activity with the same excerpt and concept | Displays **Do cache** and keeps the result. Changing the pages or concept generates a fresh activity. |
| 15 | Generate an analogy for a mechanism where direction matters | Explains the term on its own and maps the central relationship to the scene. **Tenta outra analogia** requests a new comparison. |
