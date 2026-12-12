# Follow a question through CampusIQ

Open the project in VS Code. Press **Ctrl + Shift + P** and choose **Tasks: Run Task**. Select **CampusIQ: Explain retrieval and generation** to watch the pipeline run in the terminal. The task uses the project environment created by [run.ps1](run.ps1).

To trace your own questions, paste this command into the terminal.

```powershell
.\.venv\Scripts\python.exe -u -m src.demo "Where can I see my class timetable?" "What is the price of a campus tour?" "Who won the FIFA World Cup in 2014?"
```

## 1. Start with a paraphrase

Open [the CSV](data/faq_data_cleaned.csv) and find *Where can I view my timetable?* It is data record 233. The header is excluded from the numbering.

Now ask **Where can I see my class timetable?** in the app. Expand **How the answer was found**.

| Candidate | Cosine similarity in the example run | Decision |
| --- | ---: | --- |
| 233 · Timetable | 0.847 | Sent to the model |
| 238 · Schedule | 0.691 | Filtered out |
| 118 · Exam schedule | 0.664 | Filtered out |

The closest match scored 0.847. Subtracting the allowed gap of 0.12 gives 0.727. That is above the 0.46 minimum, so 0.727 is the effective cutoff for this question. Only the timetable record qualifies. Similarity is a ranking signal. A score of 0.847 does not mean an 84.7% chance that the answer is correct.

The answer is **Your timetable can be viewed on Self-Service Banner.** Open **Source** and compare it with record 233.

## 2. Trace the files in VS Code

| Open this file | Look for | What happens |
| --- | --- | --- |
| [app.py](app.py) | `st.chat_input`, `get_bot` | Streamlit accepts a question and reuses the loaded models. |
| [src/data_loader.py](src/data_loader.py) | `load_records`, `documents` | Pandas cleans the rows. The tokenizer splits long answers and keeps the original row IDs. |
| [src/retriever.py](src/retriever.py) | `Search.encode`, `Search.find` | MiniLM turns text into a 384-dimensional vector. FAISS ranks the nearest records. |
| [src/chatbot.py](src/chatbot.py) | `Chatbot.ask` | Topic, similarity and detail checks decide which facts are available. |
| [src/llm.py](src/llm.py) | `messages`, `grammar_for`, `generate` | The local Qwen model generates an answer constrained to source sentences or the exact refusal. |
| [src/chatbot.py](src/chatbot.py) | `supported_excerpt` | A second check verifies complete, consecutive sentences against the cited row. |
| [tests/evaluate.py](tests/evaluate.py) | `CASES`, `run` | The test runner compares actual replies and row IDs with reference facts. |

**Why are there 516 vectors for 250 records?** Each FAQ has one vector for the question and at least one for the question joined with answer text. Long answers need extra chunks. Several winning chunks may refer to the same FAQ, so the retriever groups them by source ID.

**Why use two models?** MiniLM is good at comparing meanings. Qwen generates a readable extract from the selected evidence. The campus data lives in the CSV and index. To update a fact, edit the CSV and refresh the app so the index is rebuilt. No fine-tuning is required.

## 3. Demonstrate two different refusals

1. Ask **Who won the FIFA World Cup in 2014?** In the example run, the best similarity was 0.170. All rows fell below 0.46, so the app skipped generation.
2. Ask **What is the price of a campus tour?** The tour record describes how to book a visit. It gives no price. The detail check prevents a booking instruction from being passed off as a price.

The required response in both cases is *I could not find this information in the provided dataset.*

## 4. Explain a bug and the fix

The first evaluation passed 23 of 25 cases. The question *When is it?* retrieved an exam date even though it named no event. A request to guess a student's ID retrieved general instructions for university accounts. Both responses quoted real text but missed the question.

The fix added a public-topic check before retrieval. Requests without a topic, guesses and personal record lookups are declined. A public process question such as *Where do I get my student ID?* is still allowed. The same 25 cases passed after the change. The [report](test_report.md) records the final outputs.

## 5. Practice a short interview explanation

> CampusIQ answers university questions from a fixed FAQ dataset. Pandas cleans 250 records. MiniLM embeds the text, and FAISS retrieves the three closest records for a new question. I check whether the records are relevant and contain the requested type of detail. The local Qwen model generates a constrained extract. The app verifies that extract against the source and shows the FAQ number. If the evidence is insufficient, it returns a fixed refusal. The local path runs without API keys.

For a follow-up on limitations, explain that exact copying prevents invented wording, but a real sentence can still be irrelevant. A larger evaluation should use unseen questions and human reviewers. Thresholds should be tuned on a separate validation set. The current app deliberately handles each question independently, so a follow-up must name the subject again.
