import json
from unittest.mock import MagicMock, patch

import groq
import pytest

from config.settings import Config
from services import keyword_service
from services.keyword_service import InvalidAnswer, ProviderUnavailable, RateLimited


@pytest.fixture
def llm():
    with patch.object(keyword_service, "Groq") as client:
        create = client.return_value.chat.completions.create
        create.answer = lambda content: setattr(create, "return_value", MagicMock(
            choices=[MagicMock(message=MagicMock(content=content))]))
        yield create


def _error(kind):
    if issubclass(kind, groq.APIStatusError):
        return kind("error", response=MagicMock(), body=None)
    return kind(request=MagicMock())


def test_keywords_are_cleaned_and_limited():
    raw = ["Basurero", "basurero ", "Cubo", "", 3, "a" * 50, "uno dos tres cuatro cinco", "123", "papelera", "tacho"]
    assert keyword_service.clean_keywords(raw, "cubo", limit=2) == ["basurero", "papelera"]
    assert keyword_service.clean_keywords("not a list", None) == []


def test_batch_returns_keywords_by_position(llm):
    llm.answer(json.dumps({"products": [
        {"id": "0", "synonyms_es": ["basurero"], "synonyms_en": ["trash can"], "uses": ["tirar basura"]},
        {"id": "1", "synonyms_es": []}, {"id": "9", "synonyms_es": ["out of range"]}, {"id": "x"}, "text",
    ]}))
    products = [{"name": "Cubo", "category": "Hogar", "description": ""}, {"name": "Otro"}]
    with patch.object(Config, "KEYWORDS_LLM_MODEL", "openai/gpt-oss-120b"):
        assert keyword_service.generate_keywords_batch(products, "key") == {
            0: ["basurero", "trash can", "tirar basura"]}
    assert llm.call_args.kwargs["extra_body"]["include_reasoning"] is False


def test_other_models_do_not_receive_reasoning_options(llm):
    llm.answer('{"products": {}}')
    with patch.object(Config, "KEYWORDS_LLM_MODEL", "other-model"):
        assert keyword_service.generate_keywords_batch([{"name": "A"}], "key") == {}
    assert "extra_body" not in llm.call_args.kwargs


def test_rate_limit(llm):
    llm.side_effect = _error(groq.RateLimitError)
    with pytest.raises(RateLimited):
        keyword_service.generate_keywords_batch([{"name": "A"}], "key")


@pytest.mark.parametrize("kind", [groq.APIConnectionError, groq.APITimeoutError, groq.AuthenticationError,
                                  groq.PermissionDeniedError, groq.NotFoundError, groq.InternalServerError])
def test_regression_provider_down_is_not_the_fault_of_the_product(kind, llm):
    llm.side_effect = _error(kind)
    with pytest.raises(ProviderUnavailable):
        keyword_service.generate_keywords_batch([{"name": "A"}], "key")


@pytest.mark.parametrize("answer", ["not json", "[]"])
def test_unreadable_answer(answer, llm):
    llm.answer(answer)
    with pytest.raises(InvalidAnswer):
        keyword_service.generate_keywords_batch([{"name": "A"}], "key")


def test_rejected_request_counts_as_an_invalid_answer(llm):
    llm.side_effect = _error(groq.BadRequestError)
    with pytest.raises(InvalidAnswer):
        keyword_service.generate_keywords_batch([{"name": "A"}], "key")
