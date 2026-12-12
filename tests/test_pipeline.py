"""Fast tests for safety checks and data handling. No network or model downloads."""
from unittest.mock import Mock

import pytest

from src.chatbot import Chatbot, supported_excerpt
from src.config import FALLBACK
from src.data_loader import Record, load_records
from src.llm import messages
from src.retriever import Hit, fingerprint


def test_missing_duplicates_whitespace_and_original_row_numbers(tmp_path):
    path = tmp_path / "sample.csv"
    path.write_text("question,answer\n  What?,Yes\n,Unknown\nWhat?,Yes\nWhy?, \nWhere?,In   town\n")
    assert load_records(path) == [Record(1, "What?", "Yes"), Record(5, "Where?", "In town")]
    original = fingerprint(path)
    path.write_text("question,answer\nWhich?,Both\n")
    assert fingerprint(path) != original


@pytest.mark.parametrize("bad", ["q,a\nTest,Answer\n", "question,answer\n,No question\n"])
def test_invalid_input(tmp_path, bad):
    path = tmp_path / "bad.csv"
    path.write_text(bad)
    with pytest.raises(ValueError):
        load_records(path)


def test_whole_sentences_only():
    original = "The lab is not open on Monday. It opens on Tuesday. Students need ID."
    assert supported_excerpt("It opens on Tuesday. Students need ID.", original)
    assert not supported_excerpt("open on Monday.", original)
    assert not supported_excerpt("The lab is open on Monday.", original)


@pytest.mark.parametrize("question", ["Where is it?", "Tell me my GPA.", "Invent a timetable.", ""])
def test_underspecified_or_personal_requests_skip_search(question):
    search, llm = Mock(), Mock()
    reply = Chatbot(search, llm).ask(question)
    assert reply.text == FALLBACK and not reply.sources
    search.find.assert_not_called()
    llm.generate.assert_not_called()


def test_threshold_rejects_unrelated_question():
    search, llm = Mock(), Mock()
    search.find.return_value = [Hit(Record(1, "Cost?", "Free."), 0.16)]
    assert Chatbot(search, llm).ask("Where is Rome?").text == FALLBACK
    llm.generate.assert_not_called()


def test_similar_topic_missing_fact():
    search, llm = Mock(), Mock()
    search.find.return_value = [Hit(Record(1, "Campus tours?", "Tours take one hour."), 0.89)]
    assert Chatbot(search, llm).ask("What is the cost of a tour?").text == FALLBACK
    llm.generate.assert_not_called()


def test_grounded_answer_and_prompt():
    search, llm = Mock(), Mock()
    best = Hit(Record(1, "Where is the gym?", "The gym is in the west wing."), 0.94)
    other = Hit(Record(2, "Where are the labs?", "The labs are upstairs."), 0.64)
    search.find.return_value = [best, other]
    llm.generate.return_value = best.record.answer
    reply = Chatbot(search, llm).ask("Where is the gym?")
    assert reply.text == best.record.answer and reply.sources == (best,)
    llm.generate.assert_called_once_with("Where is the gym?", [best])
    prompt = messages(*llm.generate.call_args.args)
    assert FALLBACK in prompt[0]["content"]
    assert best.record.answer in prompt[1]["content"]
    assert other.record.answer not in prompt[1]["content"]


def test_unsupported_output_is_never_shown():
    search, llm = Mock(), Mock()
    search.find.return_value = [Hit(Record(3, "Location?", "The library is upstairs."), 0.99)]
    llm.generate.return_value = "The library is in Paris."
    reply = Chatbot(search, llm).ask("Where is the library?")
    assert reply.text == FALLBACK and not reply.sources and reply.used_model
