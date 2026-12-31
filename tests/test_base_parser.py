"""Kontrakt BaseDocumentParser (base_parser.py) — klasa abstrakcyjna,
sygnatura i anotacje parse() zgodne z umową (str/bytes/BytesIO -> List[Document],
opcjonalny kontrakt obrazów w metadata["images"])."""
import io
import inspect
import typing
from typing import List

import pytest
from langchain_core.documents import Document

from base_parser import BaseDocumentParser


class _Concrete(BaseDocumentParser):
    def parse(self, file_source, **kwargs):
        return [Document(page_content=str(file_source))]


def test_base_parser_cannot_be_instantiated():
    with pytest.raises(TypeError):
        BaseDocumentParser()


def test_subclass_without_parse_cannot_be_instantiated():
    class Incomplete(BaseDocumentParser):
        pass

    with pytest.raises(TypeError):
        Incomplete()


def test_concrete_subclass_implements_parse():
    parser = _Concrete()
    docs = parser.parse("content.pdf")
    assert [d.page_content for d in docs] == ["content.pdf"]


def test_parse_is_abstract_method():
    assert getattr(BaseDocumentParser.parse, "__isabstractmethod__", False) is True


def test_parse_signature_contract():
    params = list(inspect.signature(BaseDocumentParser.parse).parameters.values())
    assert params[0].name == "self"
    assert params[1].name == "file_source"
    assert params[-1].name == "kwargs"
    assert params[-1].kind is inspect.Parameter.VAR_KEYWORD


def test_parse_annotations_allow_str_bytes_bytesio():
    hints = typing.get_type_hints(BaseDocumentParser.parse)
    assert hints["return"] == List[Document]
    assert set(typing.get_args(hints["file_source"])) == {str, bytes, io.BytesIO}
