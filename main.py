import os
from dotenv import load_dotenv

load_dotenv()

from banco.banco import BancoBoletins
from bot.bot import BoletimClimatologicoBot
from calculador import CalculadorClimatico
from coletores import ColetorClimatico
from visualizador import VisualizadorClimatico

calc = CalculadorClimatico(utc_offset_horas=-3)  # Use -4 para estações em Mato Grosso
vis = VisualizadorClimatico()
bot = BoletimClimatologicoBot()

# ================== COLETOR CLIMÁTICO ==================

with ColetorClimatico(
    inmet_token=os.getenv("INMET_TOKEN", ""),
    meteoblue_api_key=os.getenv("METEOBLUE_API_KEY", ""),
) as coletor:
    observado = coletor.buscar_inmet_7_dias(codigo_estacao="A025")
    previsao = coletor.buscar_meteoblue_7_dias(
        latitude=-17.7923,
        longitude=-50.9192,
        altitude_m=748,
    )

print(f"INMET: {observado['total_registros']} leituras ({observado['cobertura_valida_pct']}%)")
print(f"meteoblue: {previsao['periodo_inicio']} até {previsao['periodo_fim']}")

# ================== MOTOR DE MÉDIAS ==================

metricas_inmet = calc.calcular_inmet(observado)
metricas_meteoblue = calc.calcular_meteoblue(previsao)

vis.exibir_resumo(metricas_inmet)
print("\n" + "=" * 80)
vis.exibir_resumo(metricas_meteoblue)

# =================== GERADOR DE BOLETIM ==================

contexto = {"localidade": "Rio Verde - GO"}
boletim_inmet = bot.gerar_boletim_inmet(metricas_inmet, contexto=contexto)
boletim_meteoblue = bot.gerar_boletim_meteoblue(metricas_meteoblue, contexto=contexto)

print("\n--- BOLETIM INMET ---")
print(boletim_inmet)
print("\n--- BOLETIM METEOBLUE ---")
print(boletim_meteoblue)

# ================== BANCO DE DADOS DIÁRIO ==================

banco = BancoBoletins("dados/climagro.db")
registro = banco.salvar_boletim(
    estacao_id=observado["estacao_id"],
    data_inicio_inmet=observado["periodo_inicio"],
    data_fim_inmet=observado["periodo_fim"],
    data_inicio_meteoblue=previsao["periodo_inicio"],
    data_fim_meteoblue=previsao["periodo_fim"],
    boletim_inmet=boletim_inmet,
    boletim_meteoblue=boletim_meteoblue,
    metricas_inmet=metricas_inmet,
    metricas_meteoblue=metricas_meteoblue,
    observado=observado,
    previsao=previsao,
    modelo_ia=bot.model_name,
)

print(f"\nSalvo no SQLite: data de referência {registro['data_referencia']}")