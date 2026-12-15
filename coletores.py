from datetime import date, timedelta
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class ColetorClimatico:
    """Cliente unificado para coleta de dados observados (INMET) e previstos (meteoblue)."""

    INMET_BASE_URL = "https://apitempo.inmet.gov.br/token/estacao"
    METEOBLUE_BASE_URL = "https://my.meteoblue.com/packages/basic-day"

    def __init__(
        self,
        inmet_token: str,
        meteoblue_api_key: str,
        timeout: int = 30,
        total_retries: int = 3,
        backoff_factor: float = 1.5,
    ) -> None:
        if not inmet_token or not inmet_token.strip():
            raise ValueError("O token do INMET é obrigatório.")
        if not meteoblue_api_key or not meteoblue_api_key.strip():
            raise ValueError("A chave da API do meteoblue é obrigatória.")

        self._inmet_token = inmet_token.strip()
        self._meteoblue_api_key = meteoblue_api_key.strip()
        self.timeout = timeout
        self._sessao = self._criar_sessao(total_retries, backoff_factor)

    def __enter__(self) -> "ColetorClimatico":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.fechar()

    def fechar(self) -> None:
        """Fecha a sessão HTTP e libera as conexões abertas."""
        self._sessao.close()

    @staticmethod
    def _criar_sessao(total_retries: int, backoff_factor: float) -> requests.Session:
        sessao = requests.Session()
        estrategia_retry = Retry(
            total=total_retries,
            backoff_factor=backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
            raise_on_status=False,
        )
        adaptador = HTTPAdapter(max_retries=estrategia_retry)
        sessao.mount("https://", adaptador)
        sessao.mount("http://", adaptador)
        return sessao

    @staticmethod
    def _to_float(valor: Any) -> float | None:
        if valor is None or valor == "":
            return None
        try:
            return float(str(valor).replace(",", "."))
        except ValueError:
            return None

    def _mascarar_segredos(self, texto: str) -> str:
        """Remove tokens de mensagens de erro para evitar vazamento em logs."""
        texto = texto.replace(self._inmet_token, "***INMET_TOKEN***")
        texto = texto.replace(self._meteoblue_api_key, "***METEOBLUE_KEY***")
        return texto

    def buscar_inmet_7_dias(
        self,
        codigo_estacao: str,
        data_fim: date | None = None,
    ) -> dict[str, Any]:
        """Busca leituras horárias dos últimos 7 dias (de D-6 até D) na API do INMET."""
        if data_fim is None:
            data_fim = date.today()

        data_inicio = data_fim - timedelta(days=6)
        inicio_str = data_inicio.strftime("%Y-%m-%d")
        fim_str = data_fim.strftime("%Y-%m-%d")

        url = f"{self.INMET_BASE_URL}/{inicio_str}/{fim_str}/{codigo_estacao}/{self._inmet_token}"

        try:
            resposta = self._sessao.get(url, timeout=self.timeout)
            if resposta.status_code == 204 or not resposta.text.strip():
                registros_brutos = []
            else:
                resposta.raise_for_status()
                registros_brutos = resposta.json()
        except requests.RequestException as exc:
            raise RuntimeError(
                f"Falha ao consultar INMET ({codigo_estacao}): {self._mascarar_segredos(str(exc))}"
            ) from None

        registros = [
            {
                "data": item.get("DT_MEDICAO"),
                "hora_utc": item.get("HR_MEDICAO"),
                "temp_inst_c": self._to_float(item.get("TEM_INS")),
                "temp_max_c": self._to_float(item.get("TEM_MAX")),
                "temp_min_c": self._to_float(item.get("TEM_MIN")),
                "umidade_inst_pct": self._to_float(item.get("UMD_INS")),
                "umidade_max_pct": self._to_float(item.get("UMD_MAX")),
                "umidade_min_pct": self._to_float(item.get("UMD_MIN")),
                "vento_vel_ms": self._to_float(item.get("VEN_VEL")),
                "vento_rajada_ms": self._to_float(item.get("VEN_RAJ")),
                "chuva_mm": self._to_float(item.get("CHUVA")),
                "radiacao_kj_m2": self._to_float(item.get("RAD_GLO")),
                "pressao_hpa": self._to_float(item.get("PRE_INS")),
            }
            for item in registros_brutos
        ]

        horas_esperadas = 7 * 24
        leituras_validas = sum(1 for r in registros if r["temp_inst_c"] is not None)
        cobertura_pct = round((leituras_validas / horas_esperadas) * 100, 1)

        return {
            "fonte": "INMET",
            "estacao_id": codigo_estacao,
            "periodo_inicio": inicio_str,
            "periodo_fim": fim_str,
            "horas_esperadas": horas_esperadas,
            "total_registros": len(registros),
            "cobertura_valida_pct": cobertura_pct,
            "registros": registros,
        }

    def buscar_meteoblue_7_dias(
        self,
        latitude: float,
        longitude: float,
        altitude_m: int | None = None,
        timezone: str = "America/Sao_Paulo",
        data_base: date | None = None,
    ) -> dict[str, Any]:
        """Busca a previsão diária para os próximos 7 dias (de D+1 até D+7) no meteoblue."""
        if data_base is None:
            data_base = date.today()

        amanha_str = (data_base + timedelta(days=1)).isoformat()

        params: dict[str, Any] = {
            "lat": latitude,
            "lon": longitude,
            "apikey": self._meteoblue_api_key,
            "tz": timezone,
            "forecast_days": 8,
            "temperature": "C",
            "windspeed": "ms-1",
            "precipitationamount": "mm",
            "timeformat": "iso8601",
            "format": "json",
        }
        if altitude_m is not None:
            params["asl"] = altitude_m

        try:
            resposta = self._sessao.get(
                self.METEOBLUE_BASE_URL,
                params=params,
                timeout=self.timeout,
            )
            resposta.raise_for_status()
            dados = resposta.json()
        except requests.RequestException as exc:
            raise RuntimeError(
                f"Falha ao consultar meteoblue ({latitude}, {longitude}): "
                f"{self._mascarar_segredos(str(exc))}"
            ) from None

        bloco_diario = dados.get("data_day", {})
        datas_brutas = bloco_diario.get("time", [])

        def _pegar(chave: str, idx: int) -> float | None:
            lista = bloco_diario.get(chave, [])
            return self._to_float(lista[idx]) if idx < len(lista) else None

        indices_futuros = [
            i for i, dia in enumerate(datas_brutas) if dia >= amanha_str
        ][:7]

        dias = [
            {
                "data": datas_brutas[i],
                "temp_max_c": _pegar("temperature_max", i),
                "temp_min_c": _pegar("temperature_min", i),
                "temp_media_c": _pegar("temperature_mean", i),
                "umidade_min_pct": _pegar("relativehumidity_min", i),
                "umidade_media_pct": _pegar("relativehumidity_mean", i),
                "chuva_mm": _pegar("precipitation", i) or 0.0,
                "probabilidade_chuva_pct": _pegar("precipitation_probability", i),
                "vento_max_ms": _pegar("windspeed_max", i),
                "vento_medio_ms": _pegar("windspeed_mean", i),
            }
            for i in indices_futuros
        ]

        return {
            "fonte": "meteoblue",
            "coordenadas": {"lat": latitude, "lon": longitude},
            "periodo_inicio": dias[0]["data"] if dias else None,
            "periodo_fim": dias[-1]["data"] if dias else None,
            "dias": dias,
        }