from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import mean
from typing import Any


class CalculadorClimatico:
    """Calcula médias, acumulados e extremos determinísticos para INMET e meteoblue."""

    FATOR_MS_PARA_KMH = 3.6
    LIMIAR_DIA_CHUVA_MM = 1.0

    def __init__(self, utc_offset_horas: int = -3) -> None:
        """
        Args:
            utc_offset_horas: Diferença em relação ao UTC para agrupar datas locais
                do INMET (-3 para Brasília/Goiás, -4 para Mato Grosso).
        """
        self._tz_local = timezone(timedelta(hours=utc_offset_horas))

    @staticmethod
    def _media(valores: list[float | None], casas: int = 1) -> float | None:
        validos = [v for v in valores if v is not None]
        return round(mean(validos), casas) if validos else None

    @staticmethod
    def _extremo_com_data(
        pares: list[tuple[float | None, str | None]],
        modo: str = "max",
        casas: int = 1,
    ) -> dict[str, Any]:
        validos = [(v, d) for v, d in pares if v is not None]
        if not validos:
            return {"valor": None, "data": None}
        valor, data = max(validos, key=lambda x: x[0]) if modo == "max" else min(validos, key=lambda x: x[0])
        return {"valor": round(valor, casas), "data": data}

    @classmethod
    def _ms_para_kmh(cls, valor_ms: float | None) -> float | None:
        return round(valor_ms * cls.FATOR_MS_PARA_KMH, 1) if valor_ms is not None else None

    def _data_local_inmet(self, data_str: str | None, hora_utc: str | None) -> str | None:
        """Converte DT_MEDICAO + HR_MEDICAO (UTC) para a data no fuso horário local."""
        if not data_str:
            return None
        if not hora_utc:
            return data_str

        hora_limpa = str(hora_utc).replace(":", "").strip().zfill(4)
        try:
            dt_utc = datetime.strptime(
                f"{data_str} {hora_limpa[:2]}:{hora_limpa[2:4]}",
                "%Y-%m-%d %H:%M",
            ).replace(tzinfo=timezone.utc)
            return dt_utc.astimezone(self._tz_local).strftime("%Y-%m-%d")
        except ValueError:
            return data_str

    def calcular_inmet(self, observado: dict[str, Any]) -> dict[str, Any]:
        """Calcula médias, acumulados e extremos dos últimos 7 dias (INMET)."""
        registros = observado.get("registros", [])

        temps_inst: list[float | None] = []
        temps_max: list[tuple[float | None, str | None]] = []
        temps_min: list[tuple[float | None, str | None]] = []

        umids_inst: list[float | None] = []
        umids_min: list[tuple[float | None, str | None]] = []

        ventos_ms: list[float | None] = []
        rajadas_ms: list[tuple[float | None, str | None]] = []

        chuva_por_dia: dict[str, float] = defaultdict(float)
        radiacao_mj_por_dia: dict[str, float] = defaultdict(float)

        for r in registros:
            data_local = self._data_local_inmet(r.get("data"), r.get("hora_utc"))

            t_inst = r.get("temp_inst_c")
            t_max = r.get("temp_max_c") if r.get("temp_max_c") is not None else t_inst
            t_min = r.get("temp_min_c") if r.get("temp_min_c") is not None else t_inst

            temps_inst.append(t_inst)
            temps_max.append((t_max, data_local))
            temps_min.append((t_min, data_local))

            u_inst = r.get("umidade_inst_pct")
            u_min = r.get("umidade_min_pct") if r.get("umidade_min_pct") is not None else u_inst

            umids_inst.append(u_inst)
            umids_min.append((u_min, data_local))

            ventos_ms.append(r.get("vento_vel_ms"))
            rajadas_ms.append((r.get("vento_rajada_ms"), data_local))

            if data_local:
                # Garante que o dia apareça no agrupamento mesmo sem chuva
                chuva_por_dia.setdefault(data_local, 0.0)
                if r.get("chuva_mm") is not None:
                    chuva_por_dia[data_local] += r["chuva_mm"]

                # Descarta ruído negativo noturno do piranômetro e converte kJ/m² -> MJ/m²
                rad = r.get("radiacao_kj_m2")
                if rad is not None and rad > 0:
                    radiacao_mj_por_dia[data_local] += rad / 1000.0

        chuva_total_mm = round(sum(chuva_por_dia.values()), 1) if chuva_por_dia else 0.0
        dias_com_chuva = sum(1 for v in chuva_por_dia.values() if v >= self.LIMIAR_DIA_CHUVA_MM)

        maior_chuva_dia = {"valor": 0.0, "data": None}
        if chuva_por_dia:
            data_pico, vol_pico = max(chuva_por_dia.items(), key=lambda x: x[1])
            if vol_pico > 0:
                maior_chuva_dia = {"valor": round(vol_pico, 1), "data": data_pico}

        vento_medio_ms = self._media(ventos_ms)
        rajada_max = self._extremo_com_data(rajadas_ms, modo="max")

        return {
            "estacao_id": observado.get("estacao_id"),
            "periodo_inicio": observado.get("periodo_inicio"),
            "periodo_fim": observado.get("periodo_fim"),
            "cobertura_valida_pct": observado.get("cobertura_valida_pct"),
            "temperatura_c": {
                "media": self._media(temps_inst),
                "maxima": self._extremo_com_data(temps_max, modo="max"),
                "minima": self._extremo_com_data(temps_min, modo="min"),
            },
            "umidade_pct": {
                "media": self._media(umids_inst),
                "minima": self._extremo_com_data(umids_min, modo="min"),
            },
            "precipitacao_mm": {
                "total": chuva_total_mm,
                "dias_com_chuva": dias_com_chuva,
                "maior_acumulado_diario": maior_chuva_dia,
            },
            "vento": {
                "medio_ms": vento_medio_ms,
                "medio_kmh": self._ms_para_kmh(vento_medio_ms),
                "rajada_max_ms": rajada_max["valor"],
                "rajada_max_kmh": self._ms_para_kmh(rajada_max["valor"]),
                "rajada_max_data": rajada_max["data"],
            },
            "radiacao_mj_m2_dia_media": self._media(list(radiacao_mj_por_dia.values()), casas=2),
        }

    def calcular_meteoblue(self, previsao: dict[str, Any]) -> dict[str, Any]:
        """Calcula médias, acumulados e extremos previstos para os próximos 7 dias (meteoblue)."""
        dias = previsao.get("dias", [])

        temps_media = [d.get("temp_media_c") for d in dias]
        temps_max = [(d.get("temp_max_c"), d.get("data")) for d in dias]
        temps_min = [(d.get("temp_min_c"), d.get("data")) for d in dias]

        umids_media = [d.get("umidade_media_pct") for d in dias]
        umids_min = [(d.get("umidade_min_pct"), d.get("data")) for d in dias]

        chuvas = [(d.get("chuva_mm") or 0.0, d.get("data")) for d in dias]
        probs = [d.get("probabilidade_chuva_pct") for d in dias]

        ventos_med = [d.get("vento_medio_ms") for d in dias]
        ventos_max = [(d.get("vento_max_ms"), d.get("data")) for d in dias]

        chuva_total_mm = round(sum(v for v, _ in chuvas), 1)
        dias_com_chuva = sum(1 for v, _ in chuvas if v >= self.LIMIAR_DIA_CHUVA_MM)
        datas_com_chuva = [
            data for vol, data in chuvas
            if vol >= self.LIMIAR_DIA_CHUVA_MM and data is not None
        ]
        maior_chuva = self._extremo_com_data(chuvas, modo="max")
        if maior_chuva["valor"] == 0:
            maior_chuva = {"valor": 0.0, "data": None}

        vento_medio_ms = self._media(ventos_med)
        vento_max = self._extremo_com_data(ventos_max, modo="max")

        return {
            "periodo_inicio": previsao.get("periodo_inicio"),
            "periodo_fim": previsao.get("periodo_fim"),
            "temperatura_c": {
                "media": self._media(temps_media),
                "maxima": self._extremo_com_data(temps_max, modo="max"),
                "minima": self._extremo_com_data(temps_min, modo="min"),
            },
            "umidade_pct": {
                "media": self._media(umids_media),
                "minima": self._extremo_com_data(umids_min, modo="min"),
            },
            "precipitacao_mm": {
                "total": chuva_total_mm,
                "dias_com_chuva": dias_com_chuva,
                "datas_com_chuva": datas_com_chuva,
                "maior_volume_diario": maior_chuva,
                "probabilidade_max_pct": max((p for p in probs if p is not None), default=None),
            },
            "vento": {
                "medio_ms": vento_medio_ms,
                "medio_kmh": self._ms_para_kmh(vento_medio_ms),
                "max_ms": vento_max["valor"],
                "max_kmh": self._ms_para_kmh(vento_max["valor"]),
                "max_data": vento_max["data"],
            },
        }

    def calcular_tudo(
        self,
        observado: dict[str, Any],
        previsao: dict[str, Any],
    ) -> dict[str, Any]:
        """Executa o cálculo completo dos dados observados e previstos."""
        return {
            "observado_7d": self.calcular_inmet(observado),
            "previsto_7d": self.calcular_meteoblue(previsao),
        }

class VisualizadorClimatico:
    def exibir_resumo(self, metricas: dict[str, Any]) -> None:
        """Exibe no terminal as médias, acumulados e extremos calculados."""
        obs = metricas["observado_7d"]
        prev = metricas["previsto_7d"]

        def fmt_ext(ext: dict[str, Any], sufixo: str) -> str:
            if ext["valor"] is None:
                return "--"
            data = f" ({ext['data']})" if ext["data"] else ""
            return f"{ext['valor']:.1f}{sufixo}{data}"

        print("\n" + "=" * self.largura)
        print(f"RESUMO OBSERVADO (INMET {obs['estacao_id']}) | {obs['periodo_inicio']} a {obs['periodo_fim']}")
        print("=" * self.largura)
        print(f"Temperatura : Média {self._fmt(obs['temperatura_c']['media'], '°C')} | "
              f"Mín {fmt_ext(obs['temperatura_c']['minima'], '°C')} | "
              f"Máx {fmt_ext(obs['temperatura_c']['maxima'], '°C')}")
        print(f"Umidade     : Média {self._fmt(obs['umidade_pct']['media'], '%')} | "
              f"Mín {fmt_ext(obs['umidade_pct']['minima'], '%')}")
        print(f"Chuva       : Total {self._fmt(obs['precipitacao_mm']['total'], ' mm')} | "
              f"Dias >= 1mm: {obs['precipitacao_mm']['dias_com_chuva']} | "
              f"Pico diário: {fmt_ext(obs['precipitacao_mm']['maior_acumulado_diario'], ' mm')}")
        print(f"Vento       : Médio {self._fmt(obs['vento']['medio_kmh'], ' km/h')} | "
              f"Rajada máx: {self._fmt(obs['vento']['rajada_max_kmh'], ' km/h')} ({obs['vento']['rajada_max_data'] or '--'})")
        print(f"Radiação    : Média diária {self._fmt(obs['radiacao_mj_m2_dia_media'], ' MJ/m²/dia')}")

        print("\n" + "=" * self.largura)
        print(f"RESUMO PREVISTO (METEOBLUE) | {prev['periodo_inicio']} a {prev['periodo_fim']}")
        print("=" * self.largura)
        print(f"Temperatura : Média {self._fmt(prev['temperatura_c']['media'], '°C')} | "
              f"Mín {fmt_ext(prev['temperatura_c']['minima'], '°C')} | "
              f"Máx {fmt_ext(prev['temperatura_c']['maxima'], '°C')}")
        print(f"Umidade     : Média {self._fmt(prev['umidade_pct']['media'], '%')} | "
              f"Mín {fmt_ext(prev['umidade_pct']['minima'], '%')}")
        print(f"Chuva       : Total {self._fmt(prev['precipitacao_mm']['total'], ' mm')} | "
              f"Dias >= 1mm: {prev['precipitacao_mm']['dias_com_chuva']} | "
              f"Pico diário: {fmt_ext(prev['precipitacao_mm']['maior_volume_diario'], ' mm')}")
        print(f"Vento       : Médio {self._fmt(prev['vento']['medio_kmh'], ' km/h')} | "
              f"Máx: {self._fmt(prev['vento']['max_kmh'], ' km/h')} ({prev['vento']['max_data'] or '--'})")

