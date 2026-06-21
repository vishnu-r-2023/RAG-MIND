from __future__ import annotations

from app.services.chunk_utils import extract_substantive_passage, is_boilerplate_chunk


def test_is_boilerplate_chunk_detects_table_of_contents():
    text = "\n".join(
        [
            "Unit 01: Business Analytics and Summarizing Business Data",
            "Contents",
            "Objectives",
            "Introduction",
            "1.1 Overview",
            "1.2 Scope",
        ]
    )

    assert is_boilerplate_chunk(text) is True


def test_is_boilerplate_chunk_accepts_prose():
    text = (
        "Business Analytics is the process of collecting, analyzing, and interpreting data "
        "to help organizations make informed business decisions and improve performance."
    )

    assert is_boilerplate_chunk(text) is False


def test_extract_substantive_passage_skips_toc():
    text = "\n".join(
        [
            "Contents",
            "Objectives",
            "Business Analytics is the process of collecting, analyzing, and interpreting data.",
        ]
    )

    assert extract_substantive_passage(text) == (
        "Business Analytics is the process of collecting, analyzing, and interpreting data."
    )
