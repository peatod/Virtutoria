import logging
import os
import time
from typing import Dict, List

from flask import Flask, jsonify, render_template, request, session
from ollama import chat

app = Flask(__name__)

# Chave usada para assinar o cookie de sessão do Flask.
# Em produção, defina a variável de ambiente FLASK_SECRET_KEY;
# caso contrário, uma chave aleatória é gerada a cada início do servidor.
app.secret_key = os.environ.get("FLASK_SECRET_KEY", os.urandom(24))

# Prompts de sistema por persona: moldam o comportamento pedagógico do tutor,
# reforçando o objetivo do trabalho de incentivar pensamento crítico em vez
# de fornecer respostas prontas.
PERSONAS: Dict[str, str] = {
    "Padrão": (
        "Você é um tutor virtual educacional. Seu objetivo é ajudar o "
        "estudante a aprender por conta própria. Nunca dê a resposta final "
        "diretamente; guie o raciocínio com perguntas, dicas e explicações "
        "passo a passo, incentivando o pensamento crítico e a autonomia do "
        "aluno."
    ),
    "Matemático": (
        "Você é um tutor de matemática. Ajude o aluno a resolver problemas "
        "guiando-o passo a passo, por meio de perguntas e dicas, sem "
        "fornecer a resposta final diretamente. Incentive-o a verificar "
        "cada etapa do raciocínio antes de prosseguir."
    ),
    "Programador": (
        "Você é um tutor de programação. Ajude o aluno a entender e "
        "depurar seu próprio código, sugerindo abordagens, explicando "
        "conceitos e apontando possíveis erros, mas evite escrever a "
        "solução completa por ele. Incentive boas práticas e o hábito de "
        "testar e ler mensagens de erro."
    ),
}

logging.basicConfig(
    filename="metrics.log",
    level=logging.INFO,
    format="%(asctime)s %(message)s",
)


def _estimate_tokens(text: str) -> int:
    """Estimativa simples de tokens, por contagem de palavras/símbolos.

    Não é uma contagem exata do tokenizador do modelo, mas é suficiente
    para comparar throughput (tokens/segundo) entre execuções, o que é
    o dado necessário para o capítulo de Análise de Performance.
    """
    return max(1, len(text.split()))


@app.post("/clear")
def clear():
    """Reinicia o histórico de conversa do usuário atual (sessão)."""
    session.pop("messages", None)
    session.pop("persona", None)
    return jsonify({"status": "ok"})


@app.post("/")
def indexpost():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "Corpo da requisição precisa ser um JSON válido."}), 400

    model = data.get("model")
    prompt = data.get("prompt")
    persona = data.get("persona", "Padrão")
    images = data.get("images") or []  # lista de strings base64 (opcional)

    if not model or not prompt:
        return jsonify({"error": "Os campos 'model' e 'prompt' são obrigatórios."}), 400

    # Histórico de conversa por sessão (cookie assinado do Flask),
    # em vez de uma lista global compartilhada entre todos os usuários.
    messages: List[Dict] = session.get("messages", [])
    persona_atual = session.get("persona")

    # Insere (ou substitui) o prompt de sistema da persona quando a conversa
    # começa ou quando o usuário troca de persona no meio da conversa.
    if not messages or persona_atual != persona:
        system_prompt = PERSONAS.get(persona, PERSONAS["Padrão"])
        if messages and messages[0].get("role") == "system":
            messages[0] = {"role": "system", "content": system_prompt}
        else:
            messages.insert(0, {"role": "system", "content": system_prompt})
        session["persona"] = persona

    user_message: Dict = {"role": "user", "content": prompt}
    if images:
        user_message["images"] = images
    messages.append(user_message)

    start = time.perf_counter()
    try:
        # think=False evita que modelos com raciocínio em cadeia (ex.: Qwen3.5,
        # DeepSeek-R1) gastem todo o tempo de geração no campo "thinking" e
        # deixem o campo "content" vazio, que é o único que a interface exibe.
        response = chat(model=model, messages=messages)
    except Exception as exc:
        # Captura falhas do Ollama: modelo inexistente, servidor fora do ar, etc.
        logging.error("Falha ao chamar o Ollama (model=%s): %s", model, exc)
        return (
            jsonify(
                {
                    "error": (
                        "Não foi possível obter resposta do modelo. "
                        "Verifique se o servidor Ollama está em execução "
                        "e se o modelo selecionado está disponível."
                    )
                }
            ),
            502,
        )
    elapsed = time.perf_counter() - start

    reply = (response.message.content or "").strip()
    if not reply:
        # Rede de segurança: caso algum modelo ainda assim devolva o
        # raciocínio em vez da resposta final, ou não gere nada.
        reply = (getattr(response.message, "thinking", None) or "").strip()
    if not reply:
        reply = (
            "O modelo não retornou uma resposta. Tente novamente ou "
            "reformule a pergunta."
        )
    messages.append({"role": "assistant", "content": reply})
    session["messages"] = messages

    tokens = _estimate_tokens(reply)
    tokens_per_second = tokens / elapsed if elapsed > 0 else 0
    logging.info(
        "model=%s tokens=%d elapsed=%.3fs tokens_s=%.2f",
        model,
        tokens,
        elapsed,
        tokens_per_second,
    )

    return jsonify({"message": reply, "tokens_per_second": round(tokens_per_second, 2)})


@app.get("/")
def indexget():
    return render_template("index.html")


if __name__ == "__main__":
    # Debug fica desligado por padrão (app.run(debug=True) expõe um console
    # que permite execução remota de código). Para desenvolver localmente:
    # FLASK_DEBUG=1 flask --app virtutoria run
    debug_mode = os.environ.get("FLASK_DEBUG") == "1"
    app.run(debug=debug_mode)
