# Virtutoria

Aplicação web para conversa com modelos de linguagem pequenos (SLMs) via
[Ollama](https://github.com/ollama/ollama), com foco em uso educacional:
o objetivo é guiar o raciocínio do estudante em vez de entregar respostas
prontas.

## Pré-requisitos

- Python 3.9 ou superior
- [Ollama](https://ollama.com) instalado, com pelo menos um modelo baixado, por exemplo:
  ```bash
  ollama pull granite4.1:3b
  ```
  (ajuste o nome do modelo em `virtutoria.py` / `index.html` conforme o que você baixou)

## Instalação

```bash
python3 -m venv .venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Executando

**1. Deixe o Ollama rodando** (em outro terminal, ou como serviço/aplicativo já aberto):
```bash
ollama serve
```

**2. Rode o Flask:**
```bash
flask --app virtutoria run
```

Você deve ver algo como:
```
 * Serving Flask app 'virtutoria'
 * Debug mode: off
WARNING: This is a development server. Do not use it in a production deployment.
 * Running on http://127.0.0.1:5000
Press CTRL+C to quit
```

**3. Acesse no navegador:** http://127.0.0.1:5000

## Variáveis de ambiente (opcionais)

| Variável | Efeito | Padrão |
|---|---|---|
| `FLASK_SECRET_KEY` | Chave para assinar o cookie de sessão. Defina um valor fixo se quiser manter conversas entre reinícios do servidor. | Gerada aleatoriamente a cada início |
| `FLASK_DEBUG` | Defina como `1` para ativar o modo debug durante desenvolvimento (nunca em produção). | `0` (desligado) |

## Solução de problemas

### O terminal trava em "Debug mode: off" e o endereço nunca aparece
Não é um bug da aplicação — é um comportamento conhecido do servidor de
desenvolvimento do Flask (Werkzeug), causado por lentidão do sistema para
resolver o hostname da própria máquina antes de exibir a URL. O servidor
geralmente já está de pé mesmo sem a mensagem aparecer. Passos, em ordem:

1. Tente acessar `http://127.0.0.1:5000` no navegador mesmo sem ver a
   linha "Running on".
2. Force o host explicitamente, o que evita a resolução de hostname:
   ```bash
   flask --app virtutoria run --host=127.0.0.1 --port=5000
   ```
3. Confira se `/etc/hosts` tem a linha `127.0.0.1 localhost`. Em alguns
   sistemas Linux, adicionar o nome da própria máquina também resolve:
   ```bash
   sudo sh -c 'echo "127.0.0.1 $(hostname)" >> /etc/hosts'
   ```
4. Alternativamente, rode direto com Python em vez do CLI do Flask:
   ```bash
   python virtutoria.py
   ```

### "Address already in use"
A porta 5000 já está sendo usada por outro processo (no macOS, costuma
ser o AirPlay Receiver). Use outra porta:
```bash
flask --app virtutoria run --port=5001
```

### O Ollama não responde / erro 502 na página
Confirme que o Ollama está rodando (`ollama serve` ou o aplicativo aberto)
e que o modelo usado no código foi baixado com `ollama pull <modelo>`.
O tempo de resposta e uma estimativa de tokens/segundo ficam registrados
em `metrics.log`, útil para diagnosticar lentidão.

### As conversas somem quando reinicio o servidor
Esperado: o histórico é mantido por sessão (cookie), assinado com uma
chave gerada aleatoriamente a cada início do servidor por padrão. Defina
`FLASK_SECRET_KEY` com um valor fixo se quiser preservar sessões entre
reinícios.

## Testes automatizados

```bash
pytest
```

## Estrutura do projeto

```
virtutoria/
├── virtutoria.py          # back-end Flask
├── templates/
│   └── index.html         # front-end (HTML + CSS + JS)
├── requirements.txt
└── test_virtutoria.py     # testes automatizados
```
