"""Watch a question travel through the real pipeline from a terminal."""
import sys
import time

from .chatbot import Chatbot
from .config import MIN_SCORE, PROVIDER
from .retriever import Search


def demo(questions):
    print("1. Loading the CSV and the sentence embedding model...")
    search = Search()
    print(f"   {len(search.records)} FAQs -> {search.index.ntotal} vectors "
          f"with {search.index.d} numbers each.")
    print(f"2. Loading the {PROVIDER} answer model...")
    bot = Chatbot(search)
    for question in questions:
        start = time.perf_counter()
        print("\n3. Question:", question)
        print(f"4. FAISS top matches (minimum cosine similarity {MIN_SCORE}):")
        for hit in search.find(question):
            print(f"   FAQ {hit.record.id:03d}  {hit.score:.3f}  {hit.record.question[:88]}")
        result = bot.ask(question)
        print("5. Generation:", "called the LLM" if result.used_model else "skipped for weak evidence")
        print("6. Answer:", result.text)
        print("   Cited IDs:", [h.record.id for h in result.sources])
        print(f"   Elapsed: {time.perf_counter()-start:.2f}s")


if __name__ == "__main__":
    demo(sys.argv[1:] or ["Where is the exam schedule posted?",
                          "Where can I see my class timetable?",
                          "Who won the FIFA World Cup in 2014?"])
