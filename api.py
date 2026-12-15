from datetime import date
from typing import Any

from fastapi import FastAPI, HTTPException, Query

from banco.banco import BancoBoletins

app = FastAPI(
    title="ClimAgro API",
    description="API de consulta de boletins agrometeorológicos diários (INMET + meteoblue).",
    version="2.0.0",
)

banco = BancoBoletins("dados/climagro.db")


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/boletins/ultimo")
def obter_ultimo_boletim(
    estacao: str = Query(default="A025", description="Código da estação INMET (ex.: A025)"),
    incluir_dados_brutos: bool = Query(default=False),
) -> dict[str, Any]:
    registro = banco.buscar_ultimo(estacao, incluir_dados_brutos=incluir_dados_brutos)
    if registro is None:
        raise HTTPException(
            status_code=404,
            detail=f"Nenhum boletim encontrado para a estação {estacao.upper()}.",
        )
    return registro


@app.get("/boletins/data/{data_referencia}")
def obter_boletim_por_data(
    data_referencia: date,
    estacao: str = Query(default="A025", description="Código da estação INMET (ex.: A025)"),
    incluir_dados_brutos: bool = Query(default=False),
) -> dict[str, Any]:
    """Busca o boletim diário pela data no formato ISO (YYYY-MM-DD)."""
    registro = banco.buscar_por_data(
        estacao_id=estacao,
        data_referencia=data_referencia.isoformat(),
        incluir_dados_brutos=incluir_dados_brutos,
    )
    if registro is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Nenhum boletim encontrado para a estação {estacao.upper()} "
                f"na data {data_referencia.isoformat()}."
            ),
        )
    return registro


@app.get("/boletins/historico")
def listar_historico_boletins(
    estacao: str = Query(default="A025", description="Código da estação INMET (ex.: A025)"),
    limite: int = Query(default=30, ge=1, le=365),
) -> list[dict[str, Any]]:
    return banco.listar_historico(estacao_id=estacao, limite=limite)