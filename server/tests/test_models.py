from fastapi.testclient import TestClient

from tests.conftest import FakeOllama


def test_lists_the_downloaded_models(client: TestClient, ollama: FakeOllama) -> None:
    ollama.models = {"llama3.2:3b", "qwen2.5:7b", "nomic-embed-text:latest"}

    body = client.get("/api/models").json()

    assert body["chat_model"] == "llama3.2:3b"
    assert body["embed_model"] == "nomic-embed-text:latest"
    assert (body["answer_passages"], body["chat_context"]) == (6, 8192)
    assert [(m["name"], m["chat"]) for m in body["models"]] == [
        ("llama3.2:3b", True),
        ("nomic-embed-text:latest", False),
        ("qwen2.5:7b", True),
    ]
    assert body["models"][0]["parameter_size"] == "3B"


def test_ollama_down(client: TestClient, ollama: FakeOllama) -> None:
    ollama.up = False

    response = client.get("/api/models")

    assert response.status_code == 502
    assert response.json() == {"detail": "Ollama is unreachable"}
