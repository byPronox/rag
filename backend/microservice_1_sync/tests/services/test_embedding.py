from unittest.mock import patch

import torch

from services import embedding_service


def test_vector_is_a_list_of_numbers():
    with patch.object(embedding_service, "SentenceTransformer") as transformer:
        transformer.return_value.encode.return_value.tolist.return_value = [0.1, 0.2]
        service = embedding_service.EmbeddingService()
        assert service.generate_vector("text") == [0.1, 0.2]
    transformer.return_value.encode.assert_called_once_with("text", show_progress_bar=False)


def test_regression_torch_uses_few_threads():
    assert torch.get_num_threads() <= 2
