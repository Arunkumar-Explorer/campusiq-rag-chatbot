# CampusIQ

Ask a question about Saint Mary's University and inspect the FAQ that supports the answer. CampusIQ runs on a CPU with a local Hugging Face model by default. It requires no API key or paid service. The FAQ data is a historical snapshot and may differ from current university guidance.

![CampusIQ home screen](screenshots/01-home.png)

## Run on Windows

Use 64-bit Python 3.10 or 3.11. Open the extracted or cloned project folder in VS Code. In its PowerShell terminal, run the following command.

```powershell
.\run.ps1
```

The script creates a virtual environment, installs the pinned packages when needed and starts the Streamlit app. Open the local URL printed in the terminal. To stop the server, press Ctrl+C in that terminal. If PowerShell script execution is restricted, use the equivalent commands below.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The first question loads [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and the [Qwen2.5 Coder 1.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF) Q4_K_M file from the local Hugging Face cache. If either is missing, the app needs internet access to download the models, about 1.2 GB in total. Allow extra disk space for Python packages. The `llama-cpp-python` dependency uses a prebuilt [CPU wheel](https://abetlen.github.io/llama-cpp-python/whl/cpu/llama-cpp-python/). Once cached, the default application can run offline.

## Try these questions

| Question | Expected behavior |
| --- | --- |
| Where is the exam schedule posted? | Cite FAQ 118, Self Service Banner. |
| Where can I see my class timetable? | Match the paraphrase to FAQ 233. |
| What is the price of a campus tour? | Decline because the tour FAQ contains no price. |
| What is the capital of Japan? | Decline a general knowledge question. |

Expand **Source** for the original record, or **How the answer was found** for the ranked matches, similarity scores and filtering decision. **New chat** clears the session history. Each question should stand on its own.

![The three retrieval results for a timetable question](screenshots/06-retrieval.png)

## Architecture

```mermaid
flowchart TD
  A[Public FAQ CSV] --> B[Pandas cleaning and chunking]
  B --> C[MiniLM normalized embeddings]
  C --> D[FAISS index and row IDs]
  E[Streamlit question] --> F{Public topic?}
  F -->|Yes| G[MiniLM query vector]
  G --> D
  D --> H[Top three distinct FAQ records]
  H --> I{Sufficient evidence?}
  I -->|Yes| J[LLM using only the selected context]
  J --> K{Whole sentences verified?}
  K -->|Yes| L[Answer and source]
  K -->|No| M[Exact refusal]
  F -->|No| M
  I -->|No| M
```

1. **Ingestion.** [Pandas loader](src/data_loader.py) preserves the original row ID, normalizes whitespace and removes incomplete or duplicate records. The [source CSV](data/README.md) contains 250 records.
2. **Indexing.** Each question gets its own vector. Another vector represents the question with its answer. Long answers use overlapping chunks with 24 tokens of overlap. This produces 516 vectors with 384 dimensions each. [FAISS](src/retriever.py) stores them locally. Changes to the CSV invalidate the cached index.
3. **Search.** The same Sentence Transformer embeds the question. Normalized vectors make inner product equal to cosine similarity. The top three distinct FAQ records become candidates. A score below 0.46, a gap greater than 0.12 from the best hit or a failed evidence check removes a candidate. These are dataset-specific heuristics.
4. **Generation.** The [model adapter](src/llm.py) sends the question and selected FAQ records to one model. The local decoder restricts output to consecutive source sentences or the required refusal. The [validator](src/chatbot.py) checks the generated extract against the original answer before attaching its citation. No chat history is passed as evidence.
5. **Display.** [Streamlit](app.py) keeps session history, handles provider errors separately and lets the reader inspect the search results.

When evidence is insufficient, the exact reply is **I could not find this information in the provided dataset.**

## Optional Groq provider

Local mode needs no configuration. To use Groq instead, copy `.env.example` to `.env` and set `CAMPUSIQ_PROVIDER=groq`, `GROQ_API_KEY` and `GROQ_MODEL=openai/gpt-oss-20b`. Restart the app. This sends the question and selected FAQ context to Groq. Provider limits and charges depend on your account. Never commit the key. The published evaluation uses the local model.

## Tests and demonstration

Run from the project root after installation. The demonstration prints the ranked records, model decision and final answer. The final command regenerates [the test report](test_report.md) with the selected model.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -u -m src.demo
.\.venv\Scripts\python.exe -u -m tests.evaluate
```

See the [walkthrough](WALKTHROUGH.md) for a worked example and the [screenshots](screenshots/) for real UI captures.

## Limitations

The FAQ can be incomplete or outdated. A quote may be factually present yet answer a different question. Similarity scores measure semantic proximity and do not represent probabilities. Rules for requested details, personal records and ambiguity cannot cover every phrasing. Extractive answers trade flexibility for traceability. The tests are regression examples, so their score does not estimate accuracy on new traffic. This app does not access live student records.
