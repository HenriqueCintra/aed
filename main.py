import os
import json
import io
import shutil
import logging
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException, APIRouter
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv
import google.generativeai as genai
import PIL.Image

# 1. Configurações iniciais
load_dotenv()
CHAVE_API = os.getenv("GEMINI_API_KEY")

if not CHAVE_API:
    raise ValueError("A chave GEMINI_API_KEY não foi encontrada no arquivo .env")

genai.configure(api_key=CHAVE_API)
modelo = genai.GenerativeModel('gemini-1.5-flash')

logger = logging.getLogger("motor_educacional")
app = FastAPI(title="Motor Educacional - API", version="1.1")
api_router = APIRouter()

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


def resposta_stub(tipo: str, detalhe: str | None = None):
    dados = {
        "imagem": {
            "resumo": [
                "Três tópicos automáticos extraídos da lousa simulada.",
                "Conexão entre os blocos de conteúdo e a disciplina.",
                "Observações rápidas para revisar em sala."
            ],
            "quiz": [
                {
                    "pergunta": "Qual é o foco principal do conteúdo?",
                    "alternativas": ["A) Processo", "B) Definição", "C) Resultado", "D) Contexto"],
                    "resposta_correta": "A) Processo"
                }
            ],
            "contexto": "Educação geral",
        },
        "pdf": {
            "resumo": [
                "Resumo orientado por tópicos do PDF enviado.",
                "Conexões rápidas com conceitos que caem na prova.",
                "Checklist para revisar antes da aula."
            ],
            "quiz": [
                {
                    "pergunta": "Qual seção mereceu maior atenção?",
                    "alternativas": ["A) Introdução", "B) Conceitos", "C) Aplicações", "D) Exemplos"],
                    "resposta_correta": "B) Conceitos"
                }
            ],
            "contexto": "Sessão de leitura guiada"
        },
        "audio": {
            "resumo": [
                "Transcrição resumida das falas.",
                "Highlights sobre o que foi explicado.",
                "Pontos que merecem revisão oral."
            ],
            "quiz": [
                {
                    "pergunta": "Qual foi o estímulo principal da fala?",
                    "alternativas": ["A) Definição", "B) Exemplo", "C) Comparação", "D) Demonstrativo"],
                    "resposta_correta": "C) Comparação"
                }
            ],
            "contexto": "Áudio da aula"
        }
    }

    retorno = dados.get(tipo, dados["pdf"])
    if detalhe:
        retorno["erro_stub"] = detalhe
    return retorno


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
        imagem = PIL.Image.open(io.BytesIO(conteudo))
        resposta = modelo.generate_content([PROMPT_EDUCACIONAL, imagem])
        return extrair_json(resposta.text)
    except Exception as e:
        logger.exception("Falha ao processar imagem")
        return resposta_stub("imagem", str(e))


# ROTA 2: ARQUIVO PDF (Texto da Aula)
@api_router.post("/gerar-do-pdf/")
async def gerar_do_pdf(arquivo: UploadFile = File(...)):
    caminho_temp = f"temp_{arquivo.filename}"
    with open(caminho_temp, "wb") as buffer:
        shutil.copyfileobj(arquivo.file, buffer)

    try:
        arquivo_gemini = genai.upload_file(caminho_temp, mime_type="application/pdf")
        resposta = modelo.generate_content([PROMPT_EDUCACIONAL, arquivo_gemini])
        genai.delete_file(arquivo_gemini.name)
        return extrair_json(resposta.text)
    except Exception as e:
        logger.exception("Falha ao processar PDF")
        return resposta_stub("pdf", str(e))
    finally:
        if os.path.exists(caminho_temp):
            os.remove(caminho_temp)


# ROTA 3: ÁUDIO (Gravação da Aula)
@api_router.post("/gerar-do-audio/")
async def gerar_do_audio(arquivo: UploadFile = File(...)):
    caminho_temp = f"temp_{arquivo.filename}"
    with open(caminho_temp, "wb") as buffer:
        shutil.copyfileobj(arquivo.file, buffer)

    try:
        arquivo_gemini = genai.upload_file(caminho_temp)
        resposta = modelo.generate_content([PROMPT_EDUCACIONAL, arquivo_gemini])
        genai.delete_file(arquivo_gemini.name)
        return extrair_json(resposta.text)
    except Exception as e:
        logger.exception("Falha ao processar áudio")
        return resposta_stub("audio", str(e))
    finally:
        if os.path.exists(caminho_temp):
            os.remove(caminho_temp)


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
        raise HTTPException(status_code=500, detail=f"Erro ao processar o link do YouTube: {str(e)}")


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