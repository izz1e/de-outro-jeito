# De Outro Jeito

De Outro Jeito is a Gradio study app for adults who want to explore photos or selected PDF pages through analogies, diagrams, review questions, or flashcards. Learners can switch activities while keeping the source material visible. The interface and generated activities use Brazilian Portuguese.

![Physiology page and flowchart in the built-in demo](docs/exemplo.png)

## Run locally

Use Python 3.11 or later. The pinned dependencies were tested with Python 3.11. On macOS or Linux, run these commands from the project folder.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

On Windows, activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell.

Open the local app and select **Ver exemplo** in the top right to open an original study page with prepared responses for all four activities. The demo works offline without an API key. [Open the local app](http://127.0.0.1:7860).

To generate activities from your own material, set `OPENAI_API_KEY` or `GEMINI_API_KEY` in the environment, or copy `.env.example` to `.env` and add the key there. The app chooses OpenAI when both keys are available. In the original course directory, the app can also read `GEMINI_API_KEY` from the parent folder's `.env` when the local keys are empty.

The default models are `gemini-3.1-flash-lite` and `gpt-5.4-mini`. If you change models, set the provider's input and output rates per million tokens. Estimates use standard paid rates regardless of the project's quota. [Gemini pricing](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite), [OpenAI model and pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini).

## How an activity is generated

Gradio keeps the material, the result, and the review progress in each session. **Abrir fotos** accepts up to three JPG, PNG, or WebP images. In **Abrir PDF**, choose up to three pages using a list or range such as `12, 15–16`. Page numbers are positions in the PDF viewer, including the cover and table of contents. Uploads can be up to 100 MB.

The preview is rendered locally. To generate an activity, the client sends the photos or the selected PDF page images and their extracted text, along with the requested concept, to the configured API. The app validates the response structure and references. Links in the result point to the uploaded photo or the selected PDF page.

- **Analogia** starts with a plain-language explanation. A second request checks up to two comparisons and verifies that the scene preserves the relationship from the source and contains each claimed correspondence. If neither candidate passes, the app shows the explanation on its own. **Tenta outra analogia** requests a fresh comparison for the same excerpt.
- **Resumo visual** displays a flowchart for a process, a mind map for ideas connected to a central topic, or a cycle for steps that return to the beginning. The app validates the diagram, renders it in HTML and CSS, and provides a text version of its relationships.
- **Revisão** presents three questions, each with a hint, answer, and reference.
- **Flashcards** generates up to six question-and-answer cards. Learners can flip a card, check the reference on the back, and move between cards.

When the model flags a conflict between text, tables, or captions, the activity displays a warning with source references and omits conflicting details. The app also removes flashcards that mention the flagged terms.

For demos, use your own or publicly available teaching material without personal data. Keep credentials out of code, screenshots, and reports.

## Local cache and usage logs

`cache/resultados.sqlite3` stores up to 256 validated activities across app restarts. Cache keys depend on the selected content, concept, activity, model, prompts, and response schema. Changes to prompts or schemas regenerate affected results. The app displays **Do cache** for reused results and records zero tokens for those requests. **Tenta outra analogia** generates a fresh result. The cache stores the result and its lookup key.

`logs/uso.csv` records the activity, model, latency, token counts, status, and estimated cost, including the analogy check when one runs. Estimates use the full input rate, including calls served by the provider's cache. The offline demo incurs no API cost.

## Reproduce the evaluation

The evaluation script builds synthetic PDFs and photos at runtime. The local cases work without an API key. Use `--online` to run the multimodal cases and compare two prompt versions with the configured API provider.

```sh
python -m avaliacao.executar
python -m avaliacao.executar --online --output results.json
```

The December 6, 2026 evaluation passed all 14 automated cases. [Evaluation criteria](avaliacao/casos.md), [recorded results](avaliacao/resultados-entrega.json), [AI usage log](REGISTRO_IA.md).

## Project structure

- `app.py` and `interface/` contain the Gradio controls and activity views.
- `src/` contains the material reader, response schemas, generation client, and cache.
- `prompts/` contains versioned model instructions.
- `avaliacao/` contains the evaluation plan, runnable script, and recorded results.

If you are starting from the submission ZIP, extract the `de-outro-jeito` folder and use it as the Git repository root.
