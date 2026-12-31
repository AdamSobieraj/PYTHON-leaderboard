"""save_document_images (basestartscript.py) — kontrakt zapisu obrazów
z Document.metadata["images"]: ścieżki WYŁĄCZNIE względne do base_dir,
ochrona przed ucieczką (../, ścieżki bezwzględne), licznik zapisanych
plików. Funkcja jest wyodrębniana z AST (zob. source_extract.py), bo import
modułu ciągnie parser marker (torch)."""
import os
from types import SimpleNamespace

import pytest

import source_extract


def _doc(*images):
    return SimpleNamespace(metadata={"images": list(images)})


@pytest.fixture()
def save_document_images():
    return source_extract.extract("save_document_images", os=os)


def test_saves_image_into_nested_folder(save_document_images, tmp_path):
    doc = _doc({"path": "images/doc_1/fig.png", "data": b"PNGDATA"})
    saved = save_document_images([doc], str(tmp_path))
    assert saved == 1
    target = tmp_path / "images" / "doc_1" / "fig.png"
    assert target.read_bytes() == b"PNGDATA"


def test_counts_images_across_documents(save_document_images, tmp_path):
    docs = [
        _doc({"path": "a/1.png", "data": b"x"}, {"path": "b/2.png", "data": b"y"}),
        _doc({"path": "c/3.png", "data": b"z"}),
    ]
    assert save_document_images(docs, str(tmp_path)) == 3
    assert (tmp_path / "c" / "3.png").read_bytes() == b"z"


def test_entry_without_path_or_data_is_skipped(save_document_images, tmp_path):
    docs = [
        _doc({"data": b"x"}),
        _doc({"path": "a/1.png"}),
        _doc({"path": None, "data": b"x"}),
    ]
    assert save_document_images(docs, str(tmp_path)) == 0
    assert list(tmp_path.iterdir()) == []


def test_absolute_path_is_skipped(save_document_images, tmp_path):
    doc = _doc({"path": "/etc/evil.png", "data": b"x"})
    assert save_document_images([doc], str(tmp_path)) == 0
    assert list(tmp_path.iterdir()) == []


def test_traversal_escape_is_skipped(save_document_images, tmp_path):
    doc = _doc({"path": "../escape.png", "data": b"x"})
    assert save_document_images([doc], str(tmp_path)) == 0
    assert not (tmp_path.parent / "escape.png").exists()


def test_traversal_landing_on_base_itself_is_skipped(save_document_images, tmp_path):
    # normpath(base + "a/../..") == parent — cel równy/leżący nad base → brak zapisu
    doc = _doc({"path": "subdir/../../outside.bin", "data": b"x"})
    assert save_document_images([doc], str(tmp_path)) == 0
    assert not (tmp_path.parent / "outside.bin").exists()


def test_none_metadata_and_missing_images_key_return_zero(save_document_images, tmp_path):
    docs = [SimpleNamespace(metadata=None), SimpleNamespace(metadata={}), _doc()]
    assert save_document_images(docs, str(tmp_path)) == 0
    assert list(tmp_path.iterdir()) == []
