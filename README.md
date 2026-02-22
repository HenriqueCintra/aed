# Motor Educacional

Este repositório combina um backend FastAPI com um frontend React/Vite para transformar material de aula em resumos, quizzes e recursos gamificados para o aluno.

## Arquitetura

- **Backend** (`main.py`): expõe os endpoints _multimodais_ (`imagem`, `PDF`, `áudio`, `YouTube`), registra prioridades e sofre um pequeno hub analítico. Tudo está agrupado sob o prefixo `/api`, facilitando a separação entre API e assets.
- **Frontend** (`frontend/`): SPA desenvolvida em React que consome as APIs, permite ao professor editar resumos/quizzes e oferece cards, mini-games e cartões de repetição espaçada para os alunos. O build final (`frontend/dist/`) é servido diretamente pelo FastAPI em `/app`.

## Rodando o projeto

1. **Backend**
   ```bash
   source venv/bin/activate
   uvicorn main:app --reload
   ```
2. **Frontend (desenvolvimento)**
   ```bash
   cd frontend
   npm install
   npm run dev -- --host 0.0.0.0 --port 5173
   ```
3. **Build e entrega**
   - Gere o build com `npm run build`.
   - O FastAPI monta os arquivos estáticos sob `/app`. Acesse `http://localhost:8000/app/` para abrir a SPA em produção local.

⚠️ A variável `VITE_API_BASE_URL` pode ser ajustada para apontar para um backend remoto, mas o padrão é `http://localhost:8000/api`.

> O backend agora depende de `google-genai` (substitui `google-generativeai`). Execute `pip install -r requirements.txt` antes de subir o servidor para carregar o cliente atual do Gemini.

## Endpoints principais

| Método | Endpoint | Descrição |
| --- | --- | --- |
| `GET` | `/` | Health-check rápido que confirma se o motor está online. |
| `POST` | `/api/gerar-da-imagem/` | Envia a foto da lousa (imagem). |
| `POST` | `/api/gerar-do-pdf/` | Recebe um PDF e retorna o resumo/quiz. |
| `POST` | `/api/gerar-do-audio/` | Recebe arquivo de áudio e devolve JSON com conteúdos. |
| `POST` | `/api/gerar-do-youtube/` | Stub com respostas simuladas a partir de um link do YouTube. |
| `POST` | `/api/prioridades/` | Registra os tópicos “vai cair na prova” e alimenta o fluxo analítico. |
| `GET` | `/api/analytics/termometro/` | Termômetro de aprendizagem com percentual de acertos. |
| `POST` | `/api/analytics/gerar-reforco/` | Gera texto de reforço focado no tópico sinalizado. |

## Fluxos principais

- **Captação Inteligente**: o professor envia multimodal (imagem, PDF, áudio ou link) e recebe um JSON com resumo e quiz já formatados para revisão.
- **Estúdio de Curadoria**: dentro do React, o professor pode editar cada tópico, marcar prioridades e ajustar as questões antes de liberar aos alunos.
- **Experiência do Aluno**: cards didáticos coloridos, duelo de quizzes, flashcards swipe e repetição espaçada tornam o estudo viciante.
- **Analytics como Coração**: o termômetro mostra a performance da turma e gera reforços com um clique, fechando o ciclo entre captação, curadoria e revisão.

## Deploy

1. Gere o build (`npm run build`).
2. Suba o backend (`uvicorn main:app --host 0.0.0.0 --port 8000`).
3. A SPA estará disponível em `/app`.

Para ambientes com domínios diferentes, ajuste o CORS listado em `main.py`.
