"""run_parser_and_save (basestartscript.py) — orkiestracja jednego przebiegu:
zapis <out>/<parser>/<stem>.md z markerami <!-- ELEMENT n --> i separatorami
---, zliczanie znaków, obsługa pustego wyniku, pojedynczego (nie-listowego)
dokumentu, błędu parsera oraz zapisu obrazów gdy SAVE_IMAGES=true.
Funkcja wyodrębniana z AST (import modułu ciągnie parser marker/torch)."""
import os
import threading
import time
from types import SimpleNamespace

import psutil

import pytest

import source_extract


def _make_parser(documents, error=None):
    """Klasa parsera zgodna z kontraktem: parse(pdf_path) -> dokument(y)."""

    class FakeParser:
        def parse(self, pdf_path):
            if error is not None:
                raise error
            return documents

    return FakeParser


@pytest.fixture()
def make_run_parser_and_save():
    # __init__ ResourceMonitor w runtime tworzy threading.Thread i psutil.Process —
    # te nazwy muszą istnieć w namespace, w którym klasa została wykonana.
    resource_monitor = source_extract.extract(
        "ResourceMonitor", os=os, threading=threading, psutil=psutil, time=time, HAS_GPU=False
    )
    save_images = source_extract.extract("save_document_images", os=os)

    def _make(save_images_flag: bool):
        return source_extract.extract(
            "run_parser_and_save",
            os=os,
            time=time,
            SAVE_IMAGES=save_images_flag,
            ResourceMonitor=resource_monitor,
            save_document_images=save_images,
        )

    return _make


def test_writes_markdown_with_element_markers(make_run_parser_and_save, tmp_path):
    docs = [
        SimpleNamespace(metadata={"page_number": 1}, page_content="alpha"),
        SimpleNamespace(metadata={"page_number": 2}, page_content="beta"),
    ]
    run = make_run_parser_and_save(False)
    elapsed, elements, chars, stats = run(
        "fake", _make_parser(docs), str(tmp_path / "doc.pdf"), str(tmp_path / "out")
    )
    assert elements == 2
    assert chars == len("alpha") + len("beta")
    assert elapsed >= 0
    assert "ram_peak_mb" in stats and "cpu_avg_percent" in stats
    md = tmp_path / "out" / "fake" / "doc.md"
    assert md.read_text(encoding="utf-8") == (
        "<!-- ELEMENT 1 -->\nalpha\n\n---\n\n"
        "<!-- ELEMENT 2 -->\nbeta\n\n---\n\n"
    )


def test_empty_result_writes_no_markdown(make_run_parser_and_save, tmp_path):
    run = make_run_parser_and_save(False)
    _, elements, chars, _ = run(
        "fake", _make_parser([]), str(tmp_path / "doc.pdf"), str(tmp_path / "out")
    )
    assert elements == 0
    assert chars == 0
    out = tmp_path / "out" / "fake"
    if out.exists():
        assert list(out.iterdir()) == []


def test_single_document_without_metadata_is_wrapped(make_run_parser_and_save, tmp_path):
    doc = SimpleNamespace(page_content="solo")  # bez atrybutu metadata -> marker "?"
    run = make_run_parser_and_save(False)
    _, elements, chars, _ = run(
        "fake", _make_parser(doc), str(tmp_path / "doc.pdf"), str(tmp_path / "out")
    )
    assert elements == 1
    assert chars == len("solo")
    text = (tmp_path / "out" / "fake" / "doc.md").read_text(encoding="utf-8")
    assert text == "<!-- ELEMENT ? -->\nsolo\n\n---\n\n"


def test_parser_error_propagates(make_run_parser_and_save, tmp_path):
    run = make_run_parser_and_save(False)
    with pytest.raises(RuntimeError, match="boom"):
        run(
            "fake",
            _make_parser(None, error=RuntimeError("boom")),
            str(tmp_path / "doc.pdf"),
            str(tmp_path / "out"),
        )


def test_images_are_saved_when_flag_enabled(make_run_parser_and_save, tmp_path):
    doc = SimpleNamespace(
        metadata={
            "page_number": 1,
            "images": [{"path": "images/f.png", "data": b"IMG"}],
        },
        page_content="x",
    )
    run = make_run_parser_and_save(True)
    run("fake", _make_parser([doc]), str(tmp_path / "doc.pdf"), str(tmp_path / "out"))
    assert (tmp_path / "out" / "fake" / "images" / "f.png").read_bytes() == b"IMG"
