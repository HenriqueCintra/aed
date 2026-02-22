import logging
import os
import json
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, APIRouter
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv
from google.genai import client as genai_client
from google.genai import models as genai_models

# 1. Configurações iniciais
load_dotenv()
CHAVE_API = os.getenv("GEMINI_API_KEY")

if not CHAVE_API:
    raise ValueError("A chave GEMINI_API_KEY não foi encontrada no arquivo .env")

genai_client.configure(api_key=CHAVE_API)
text_client = genai_client.TextGenerationClient()
modelo = genai_models.TextGenerationModel.from_pretrained("gemini-1.0")

app = FastAPI(title="Motor Educacional - API", version="1.1")
api_router = APIRouter()
logger = logging.getLogger("motor")
logger.setLevel(logging.INFO)
logger.addHandler(logging.StreamHandler())

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "https://localhost:5173",
        "http://127.0.0.1:5173",
        "https://127.0.0.1:5173",
        "http://localhost:4173",
        "https://localhost:4173",
        "http://127.0.0.1:4173",
        "https://127.0.0.1:4173"
    ],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True
)

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"

# 2. Prompt principal do motor
PROMPT_EDUCACIONAL = """
Você é um assistente educacional. Analise o material em anexo (imagem, documento ou áudio).
Extraia o conteúdo principal e crie um material de estudo focado nos pontos mais importantes.

Você DEVE retornar EXATAMENTE um formato JSON com a seguinte estrutura, sem nenhum texto adicional:
{
    "resumo": ["tópico 1", "tópico 2", "tópico 3"],
    "quiz": [
        {
            "pergunta": "Texto da pergunta?",
            "alternativas": ["A) ...", "B) ...", "C) ...", "D) ..."],
            "resposta_correta": "A) ..."
        }
    ]
}
Gere pelo menos 3 tópicos de resumo e 3 perguntas para o quiz.
"""


def extrair_json(texto):
    texto = texto.strip()
    if texto.startswith("```json"):
        texto = texto[7:-3]
    elif texto.startswith("```"):
        texto = texto[3:-3]
    return json.loads(texto)


def fallback_result(source, reason):
    logger.warning("Fallback acionado para %s: %s", source, reason)
    return {
        "resumo": [
            "Revisite os pontos destacados na aula.",
            "Identifique os termos que apareceram nas últimas avaliações.",
            "Use o quiz abaixo para validar o conhecimento."
        ],
        "quiz": [
            {
                "pergunta": "Qual atitude ajuda mais a fixar a revisão?",
                "alternativas": [
                    "A) Ignorar os destaques",
                    "B) Estudar apenas o material novo",
                    "C) Revisar os pontos marcados como prioritários",
                    "D) Depender só de resumos antigos"
                ],
                "resposta_correta": "C) Revisar os pontos marcados como prioritários"
            }
        ],
        "contexto": "Assistente em modo de fallback",
        "meta": {"erro": reason, "fluxo": source}
    }


def extrair_resposta(response):
    candidate = response.candidates[0] if response.candidates else None
    if not candidate:
        raise ValueError("Resposta vazia do modelo")
    return getattr(candidate, "content", None) or getattr(candidate, "output", None) or ""


def gerar_texto_do_modelo(contexto):
    prompt_text = f"{PROMPT_EDUCACIONAL}\n{contexto}"
    prompt = genai_client.TextPrompt(text=prompt_text)
    response = text_client.generate_text(
        model=modelo,
        prompt=prompt,
        temperature=0.2,
        candidate_count=1
    )
    texto = extrair_resposta(response)
    if not texto:
        raise ValueError("Resposta em branco do modelo")
    return texto


def construir_contexto(tipo, detalhes):
    return f"Origem: {tipo}\n{detalhes}"


class YoutubePayload(BaseModel):
    link: str


class PriorityPayload(BaseModel):
    topic: str
    priority: str


class ReinforcementPayload(BaseModel):
    topic: str


@app.get("/")
def ler_raiz():
    return {"mensagem": "API rodando! O motor educacional está online."}


# ROTA 1: FOTO DA LOUSA (Mantida e otimizada)
@api_router.post("/gerar-da-imagem/")
async def gerar_da_imagem(arquivo: UploadFile = File(...)):
    try:
        conteudo = await arquivo.read()
        detalhes = f"Arquivo {arquivo.filename} ({len(conteudo)} bytes, formato {arquivo.content_type})"
        texto = gerar_texto_do_modelo(construir_contexto("imagem", detalhes))
        return extrair_json(texto)
    except Exception as e:
        return fallback_result("imagem", str(e))


# ROTA 2: ARQUIVO PDF (Texto da Aula)
@api_router.post("/gerar-do-pdf/")
async def gerar_do_pdf(arquivo: UploadFile = File(...)):
    conteudo = await arquivo.read()
    texto_preview = conteudo.decode(errors="ignore")[:4000]
    detalhes = (
        f"PDF {arquivo.filename} ({len(conteudo)} bytes, tipo {arquivo.content_type}).\n"
        f"Trecho: {texto_preview}"
    )
    try:
        texto = gerar_texto_do_modelo(construir_contexto("pdf", detalhes))
        return extrair_json(texto)
    except Exception as e:
        return fallback_result("pdf", str(e))


# ROTA 3: ÁUDIO (Gravação da Aula)
@api_router.post("/gerar-do-audio/")
async def gerar_do_audio(arquivo: UploadFile = File(...)):
    conteudo = await arquivo.read()
    detalhes = (
        f"Áudio {arquivo.filename} ({len(conteudo)} bytes, tipo {arquivo.content_type}).\n"
        f"Trecho base64: {conteudo[:120].hex()}..."
    )
    try:
        texto = gerar_texto_do_modelo(construir_contexto("audio", detalhes))
        return extrair_json(texto)
    except Exception as e:
        return fallback_result("audio", str(e))


@api_router.post("/gerar-do-youtube/")
async def gerar_do_youtube(payload: YoutubePayload):
    try:
        resumo = [
            "Sequência das fases da mitose com foco em cromossomos e carioteca.",
            "Esquema de como a célula prepara o alinhamento e a separação das cromátides.",
            "Frases que conectam a teoria com imagens microscópicas e questões de prova."
        ]
        quiz = [
            {
                "pergunta": "Em que fase os cromossomos se alinham no plano equatorial?",
                "alternativas": ["A) Prófase", "B) Metáfase", "C) Anáfase", "D) Telófase"],
                "resposta_correta": "B) Metáfase"
            },
            {
                "pergunta": "Qual é a consequência direta da anáfase?",
                "alternativas": [
                    "A) Separação das cromátides-irmãs",
                    "B) Desaparecimento da carioteca",
                    "C) Compactação cromossômica",
                    "D) Formação do fuso mitótico"
                ],
                "resposta_correta": "A) Separação das cromátides-irmãs"
            }
        ]
        return {
            "resumo": resumo,
            "quiz": quiz,
            "contexto": "Biologia • Mitose",
            "link": payload.link
        }
    except Exception as e:
        return fallback_result("youtube", str(e))


@api_router.post("/prioridades/")
async def registrar_prioridade(payload: PriorityPayload):
    return {"status": "ok", "topic": payload.topic, "priority": payload.priority}


@api_router.get("/analytics/termometro/")
async def termometro_aprendizagem():
    return {
        "topic": "Anáfase",
        "correctRate": 0.38,
        "incorrectShare": 62,
        "insight": "70% da turma errou perguntas que citavam o encurtamento das fibras do fuso."
    }


@api_router.post("/analytics/gerar-reforco/")
async def gerar_material_reforco(payload: ReinforcementPayload):
    texto = (
        f"Material complementar sobre {payload.topic}: mapas mentais, imagens em destaque e "
        "um mini-quiz com foco em repetir os conceitos mais difíceis."
    )
    return {"topic": payload.topic, "message": texto}


app.include_router(api_router, prefix="/api")

if FRONTEND_DIST.exists():
    app.mount("/app", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")