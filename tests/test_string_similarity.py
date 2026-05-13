"""Tests for shared string similarity utilities."""

from utils.string_similarity import levenshtein, name_similarity, tokenize


def test_levenshtein_identical():
    assert levenshtein("hello", "hello") == 0


def test_levenshtein_one_edit():
    assert levenshtein("cat", "hat") == 1


def test_levenshtein_empty():
    assert levenshtein("hello", "") == 5
    assert levenshtein("", "world") == 5


def test_levenshtein_symmetric():
    assert levenshtein("abc", "xyz") == levenshtein("xyz", "abc")


def test_name_similarity_identical():
    score = name_similarity("John Smith", "John Smith")
    assert score > 0.99


def test_name_similarity_partial():
    score = name_similarity("John Smith", "John Smyth")
    assert 0.5 < score < 1.0


def test_name_similarity_different():
    score = name_similarity("Alice Johnson", "Bob Williams")
    assert score < 0.4


def test_name_similarity_empty():
    assert name_similarity("", "John") == 0.0
    assert name_similarity("John", "") == 0.0


def test_tokenize():
    tokens = tokenize("Hello World 123")
    assert tokens == {"hello", "world", "123"}
