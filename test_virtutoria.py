from unittest.mock import MagicMock, patch

import pytest

from virtutoria import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.secret_key = "test-secret"
    with app.test_client() as test_client:
        yield test_client


def test_index_get_returns_page(client):
    response = client.get("/")
    assert response.status_code == 200


def test_post_missing_body_returns_400(client):
    response = client.post("/", data="isso nao e json", content_type="application/json")
    assert response.status_code == 400


def test_post_missing_fields_returns_400(client):
    response = client.post("/", json={"model": "granite4.1:8b"})
    assert response.status_code == 400


@patch("virtutoria.chat")
def test_post_success_returns_message_and_metrics(mock_chat, client):
    mock_response = MagicMock()
    mock_response.message.content = "Resposta de teste"
    mock_chat.return_value = mock_response

    response = client.post("/", json={"model": "granite4.1:8b", "prompt": "Olá"})

    assert response.status_code == 200
    body = response.get_json()
    assert body["message"] == "Resposta de teste"
    assert "tokens_per_second" in body


@patch("virtutoria.chat", side_effect=ConnectionError("Ollama indisponível"))
def test_post_ollama_failure_returns_502(mock_chat, client):
    response = client.post("/", json={"model": "granite4.1:8b", "prompt": "Olá"})
    assert response.status_code == 502


@patch("virtutoria.chat")
def test_post_sends_think_false(mock_chat, client):
    """Garante que o modo 'thinking' do Ollama é desligado na chamada."""
    mock_response = MagicMock()
    mock_response.message.content = "ok"
    mock_chat.return_value = mock_response

    client.post("/", json={"model": "granite4.1:8b", "prompt": "Olá"})

    assert mock_chat.call_args.kwargs.get("think") is False


@patch("virtutoria.chat")
def test_post_falls_back_when_content_is_empty(mock_chat, client):
    """Modelos 'thinking' (ex.: Qwen3.5) podem devolver o campo content vazio
    e colocar tudo em message.thinking. A rota deve usar esse conteúdo como
    reserva em vez de devolver uma resposta em branco para o usuário."""
    mock_response = MagicMock()
    mock_response.message.content = ""
    mock_response.message.thinking = "raciocínio do modelo"
    mock_chat.return_value = mock_response

    response = client.post("/", json={"model": "granite4.1:8b", "prompt": "Olá"})

    assert response.status_code == 200
    assert response.get_json()["message"] == "raciocínio do modelo"


@patch("virtutoria.chat")
def test_post_returns_friendly_message_when_totally_empty(mock_chat, client):
    """Se nem content nem thinking vierem preenchidos, mostra um aviso
    amigável em vez de uma bolha de mensagem vazia."""
    mock_response = MagicMock()
    mock_response.message.content = ""
    mock_response.message.thinking = ""
    mock_chat.return_value = mock_response

    response = client.post("/", json={"model": "granite4.1:8b", "prompt": "Olá"})

    assert response.status_code == 200
    assert "não retornou uma resposta" in response.get_json()["message"]


def test_clear_resets_session(client):
    with client.session_transaction() as sess:
        sess["messages"] = [{"role": "user", "content": "oi"}]
        sess["persona"] = "Padrão"

    response = client.post("/clear")

    assert response.status_code == 200
    with client.session_transaction() as sess:
        assert "messages" not in sess
        assert "persona" not in sess
