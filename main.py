import os
from dotenv import load_dotenv

from coletores import ColetorClimatico
from calculador import CalculadorClimatico
from visualizador import VisualizadorClimatico
from bot.bot import BoletimClimatologicoBot
from salvar import Salvar

calc = CalculadorClimatico(utc_offset_horas=-3)  # Use -4 para estações em Mato Grosso
vis = VisualizadorClimatico()
bot = BoletimClimatologicoBot()

load_dotenv()

#================== COLETOR CLIMÁTICO ==================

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

# Exibe ambos (primeiras 24 horas do INMET + 7 dias do meteoblue)
#vis.exibir_tudo(observado, previsao)

# Ou separadamente, mostrando todas as 168 horas do INMET:
#vis.exibir_inmet(observado, limite=None)
#vis.exibir_meteoblue(previsao)

#================== MOTOR DE MÉDIAS ==================

#metricas = calc.calcular_tudo(observado, previsao)
metricas_inmet = calc.calcular_inmet(observado)
metricas_meteoblue = calc.calcular_meteoblue(previsao)
#print ("\nMÉTRICAS:", metricas)
vis.exibir_resumo(metricas_inmet)
print("\n" + "=" * 80)
vis.exibir_resumo(metricas_meteoblue)

#=================== GERADOR DE BOLETIM ==================


contexto = {"localidade": "Rio Verde - GO"}
boletim_inmet = bot.gerar_boletim_inmet(metricas_inmet)
boletim_meteoblue = bot.gerar_boletim_meteoblue(metricas_meteoblue)

print("\n--- BOLETIM INMET ---")
print(boletim_inmet)
print("\n--- BOLETIM METEOBLUE ---")
print(boletim_meteoblue)

#================== SALVANDO EM ARQUIVO ==================
# Cria o arquivo dentro da pasta "saidas/" (ex: saidas/relatorio_A025_2026-12-03_23-40-10.txt)
#arquivo = Salvar(pasta_saida="saidas", estacao_id=observado["estacao_id"])

#arquivo.salvar_dados(observado, previsao)
#arquivo.salvar_metricas(metricas)
#arquivo.salvar_boletim(boletim)

#print(f"Relatório completo salvo em: {arquivo.caminho_arquivo}")

# criar o banco de dados por semana 

from banco.banco import BancoBoletins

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

print(f"Salvo no SQLite: semana {registro['semana_iso']}/{registro['ano']}")

