from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
import os

from banco.banco import BancoBoletins

app = FastAPI(title="CLIMAGRO - API de Boletins Semanais", version="1.0.0")
banco = BancoBoletins("dados/climagro.db")


@app.get("/boletins")
def buscar_por_semana(
    estacao: str = Query(..., description="Código da estação INMET, ex: A025"),
    ano: int = Query(..., ge=2020, le=2100, description="Ano ISO, ex: 2026"),
    semana: int = Query(..., ge=1, le=53, description="Número da semana ISO (1 a 53)"),
    incluir_dados_brutos: bool = Query(False, description="Inclui dados coletados brutos"),
):
    boletim = banco.buscar_por_semana(estacao, ano, semana, incluir_dados_brutos)
    if not boletim:
        raise HTTPException(
            status_code=404,
            detail=f"Boletim não encontrado para estação {estacao}, ano {ano}, semana {semana}.",
        )
    return boletim


@app.get("/boletins/ultimo")
def buscar_ultimo(
    estacao: str = Query(..., description="Código da estação INMET, ex: A025"),
    incluir_dados_brutos: bool = Query(False),
):
    boletim = banco.buscar_ultimo(estacao, incluir_dados_brutos)
    if not boletim:
        raise HTTPException(
            status_code=404,
            detail=f"Nenhum boletim encontrado para a estação {estacao}.",
        )
    return boletim


@app.get("/boletins/por-data")
def buscar_por_data(
    estacao: str = Query(..., description="Código da estação INMET, ex: A025"),
    data: str = Query(..., description="Data dentro da semana (YYYY-MM-DD ou DD/MM/YYYY)"),
    incluir_dados_brutos: bool = Query(False),
):
    try:
        boletim = banco.buscar_por_data(estacao, data, incluir_dados_brutos)
    except ValueError as erro:
        raise HTTPException(status_code=400, detail=str(erro)) from erro

    if not boletim:
        raise HTTPException(
            status_code=404,
            detail=f"Nenhum boletim encontrado contendo a data {data} para a estação {estacao}.",
        )
    return boletim


@app.get("/boletins/historico")
def listar_historico(
    estacao: str = Query(..., description="Código da estação INMET, ex: A025"),
    limite: int = Query(12, ge=1, le=104, description="Quantidade de semanas retornadas"),
):
    return {
        "estacao_id": estacao.upper(),
        "semanas": banco.listar_historico(estacao, limite),
    }


def executar_tarefa_cron():
    # Coloque aqui a rotina que rodava no container climagro-cron
    pass


@app.get("/api/cron")
def cron_handler(request: Request):
    cron_secret = os.environ.get("CRON_SECRET")
    auth_header = request.headers.get("authorization")

    if not cron_secret or auth_header != f"Bearer {cron_secret}":
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})

    executar_tarefa_cron()
    return {"ok": True, "message": "Cron executado com sucesso"}