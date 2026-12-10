from typing import Any


class VisualizadorClimatico:
    """Exibe no terminal os dados coletados do INMET e do meteoblue em formato tabular."""

    def __init__(self, largura: int = 88) -> None:
        self.largura = largura

    @staticmethod
    def _fmt(valor: float | None, sufixo: str = "") -> str:
        return f"{valor:.1f}{sufixo}" if valor is not None else "--"

    def exibir_inmet(self, observado: dict[str, Any], limite: int | None = 24) -> None:
        """Imprime a tabela horária do INMET. Passe limite=None para listar todos os registros."""
        print("=" * self.largura)
        print(
            f"INMET | Estação: {observado['estacao_id']} | "
            f"Período: {observado['periodo_inicio']} a {observado['periodo_fim']} | "
            f"Cobertura: {observado['cobertura_valida_pct']}% ({observado['total_registros']} registros)"
        )
        print("=" * self.largura)
        print(
            f"{'Data':<12} {'UTC':<6} {'Temp':<8} {'Umid':<8} "
            f"{'Chuva':<9} {'Vento':<9} {'Rad(kJ/m²)':<10}"
        )
        print("-" * self.largura)

        registros = observado.get("registros", [])
        if limite is not None:
            registros = registros[:limite]

        for r in registros:
            print(
                f"{str(r['data']):<12} "
                f"{str(r['hora_utc']):<6} "
                f"{self._fmt(r['temp_inst_c'], '°C'):<8} "
                f"{self._fmt(r['umidade_inst_pct'], '%'):<8} "
                f"{self._fmt(r['chuva_mm'], 'mm'):<9} "
                f"{self._fmt(r['vento_vel_ms'], 'm/s'):<9} "
                f"{self._fmt(r['radiacao_kj_m2']):<10}"
            )

    def exibir_meteoblue(self, previsao: dict[str, Any]) -> None:
        """Imprime a tabela diária de previsão de 7 dias do meteoblue."""
        coords = previsao["coordenadas"]
        print("\n" + "=" * self.largura)
        print(
            f"METEOBLUE | Previsão: {previsao['periodo_inicio']} a {previsao['periodo_fim']} | "
            f"Coords: ({coords['lat']}, {coords['lon']})"
        )
        print("=" * self.largura)
        print(
            f"{'Data':<12} {'T.Min':<8} {'T.Max':<8} {'Umid.Min':<10} "
            f"{'Chuva':<9} {'Prob.':<8} {'Vento Max':<10}"
        )
        print("-" * self.largura)

        for d in previsao.get("dias", []):
            print(
                f"{str(d['data']):<12} "
                f"{self._fmt(d['temp_min_c'], '°C'):<8} "
                f"{self._fmt(d['temp_max_c'], '°C'):<8} "
                f"{self._fmt(d['umidade_min_pct'], '%'):<10} "
                f"{self._fmt(d['chuva_mm'], 'mm'):<9} "
                f"{self._fmt(d['probabilidade_chuva_pct'], '%'):<8} "
                f"{self._fmt(d['vento_max_ms'], 'm/s'):<10}"
            )

    def exibir_tudo(
        self,
        observado: dict[str, Any],
        previsao: dict[str, Any],
        limite_inmet: int | None = 24,
    ) -> None:
        """Exibe os dados observados e previstos em sequência."""
        self.exibir_inmet(observado, limite=limite_inmet)
        self.exibir_meteoblue(previsao)

    def exibir_resumo(self, metricas: dict[str, Any]) -> None:
        """Imprime o resumo das métricas consolidadas (observado e previsto)."""
        obs = metricas.get("observado_7d")
        prev = metricas.get("previsto_7d")

        if obs:
            temp = obs["temperatura_c"]
            umid = obs["umidade_pct"]
            chuva = obs["precipitacao_mm"]
            vento = obs["vento"]
            rad = obs.get("radiacao_mj_m2_dia_media")

            print("\n" + "=" * 80)
            print(
                f"RESUMO OBSERVADO (INMET {obs['estacao_id']}) | "
                f"{obs['periodo_inicio']} a {obs['periodo_fim']} | "
                f"Cobertura: {self._fmt(obs['cobertura_valida_pct'], '%')}"
            )
            print("=" * 80)
            print(
                f"Temperatura : Média {self._fmt(temp['media'], '°C')} | "
                f"Máx {self._fmt(temp['maxima']['valor'], '°C')} ({temp['maxima']['data']}) | "
                f"Mín {self._fmt(temp['minima']['valor'], '°C')} ({temp['minima']['data']})"
            )
            print(
                f"Umidade     : Média {self._fmt(umid['media'], '%')} | "
                f"Mín {self._fmt(umid['minima']['valor'], '%')} ({umid['minima']['data']})"
            )
            print(
                f"Precipitação: Total {self._fmt(chuva['total'], 'mm')} | "
                f"Dias c/ chuva: {chuva['dias_com_chuva']} | "
                f"Maior dia: {self._fmt(chuva['maior_acumulado_diario']['valor'], 'mm')} "
                f"({chuva['maior_acumulado_diario']['data']})"
            )
            print(
                f"Vento       : Médio {self._fmt(vento['medio_ms'], ' m/s')} "
                f"({self._fmt(vento['medio_kmh'], ' km/h')}) | "
                f"Rajada máx: {self._fmt(vento['rajada_max_ms'], ' m/s')} "
                f"({self._fmt(vento['rajada_max_kmh'], ' km/h')} em {vento['rajada_max_data']})"
            )
            rad_txt = f"{rad:.2f} MJ/m²/dia" if rad is not None else "--"
            print(f"Radiação    : Média diária {rad_txt}")

        if prev:
            temp = prev["temperatura_c"]
            umid = prev["umidade_pct"]
            chuva = prev["precipitacao_mm"]
            vento = prev["vento"]

            print("\n" + "=" * 80)
            print(
                f"RESUMO PREVISTO (METEOBLUE) | "
                f"{prev['periodo_inicio']} a {prev['periodo_fim']}"
            )
            print("=" * 80)
            print(
                f"Temperatura : Média {self._fmt(temp['media'], '°C')} | "
                f"Máx {self._fmt(temp['maxima']['valor'], '°C')} ({temp['maxima']['data']}) | "
                f"Mín {self._fmt(temp['minima']['valor'], '°C')} ({temp['minima']['data']})"
            )
            print(
                f"Umidade     : Média {self._fmt(umid['media'], '%')} | "
                f"Mín {self._fmt(umid['minima']['valor'], '%')} ({umid['minima']['data']})"
            )
            print(
                f"Precipitação: Total {self._fmt(chuva['total'], 'mm')} | "
                f"Dias c/ chuva: {chuva['dias_com_chuva']} | "
                f"Maior dia: {self._fmt(chuva['maior_volume_diario']['valor'], 'mm')} "
                f"({chuva['maior_volume_diario']['data']}) | "
                f"Prob. máx: {self._fmt(chuva['probabilidade_max_pct'], '%')}"
            )
            print(
                f"Vento       : Médio {self._fmt(vento['medio_ms'], ' m/s')} "
                f"({self._fmt(vento['medio_kmh'], ' km/h')}) | "
                f"Máx: {self._fmt(vento['max_ms'], ' m/s')} "
                f"({self._fmt(vento['max_kmh'], ' km/h')} em {vento['max_data']})"
            )
    