from datetime import datetime
from pathlib import Path
from typing import Any


class Salvar:
    """Salva dados coletados, métricas calculadas e boletim final em um arquivo .txt organizado."""

    def __init__(
        self,
        pasta_saida: str = "saidas",
        nome_arquivo: str | None = None,
        estacao_id: str | None = None,
        largura: int = 88,
        sobrescrever: bool = True,
    ) -> None:
        self.largura = largura
        self.pasta = Path(pasta_saida)
        self.pasta.mkdir(parents=True, exist_ok=True)

        if nome_arquivo is None:
            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            prefixo = f"relatorio_{estacao_id}" if estacao_id else "relatorio_climatico"
            nome_arquivo = f"{prefixo}_{timestamp}.txt"
        elif not nome_arquivo.endswith(".txt"):
            nome_arquivo = f"{nome_arquivo}.txt"

        self.caminho_arquivo = self.pasta / nome_arquivo

        if sobrescrever or not self.caminho_arquivo.exists():
            self._iniciar_arquivo(estacao_id)

    @staticmethod
    def _fmt(valor: float | None, sufixo: str = "", casas: int = 1) -> str:
        return f"{valor:.{casas}f}{sufixo}" if valor is not None else "--"

    def _iniciar_arquivo(self, estacao_id: str | None = None) -> None:
        """Cria o arquivo .txt com o cabeçalho principal."""
        agora = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        linhas = [
            "=" * self.largura,
            "RELATÓRIO CLIMATOLÓGICO SEMANAL - CLIMAGRO".center(self.largura),
            f"Gerado em: {agora}" + (f" | Estação: {estacao_id}" if estacao_id else ""),
            "=" * self.largura,
            "",
        ]
        self.caminho_arquivo.write_text("\n".join(linhas), encoding="utf-8")

    def _adicionar_linhas(self, linhas: list[str]) -> Path:
        """Acrescenta linhas ao arquivo .txt em UTF-8."""
        with self.caminho_arquivo.open("a", encoding="utf-8") as arquivo:
            arquivo.write("\n".join(linhas) + "\n")
        return self.caminho_arquivo

    def salvar_dados(
        self,
        observado: dict[str, Any],
        previsao: dict[str, Any],
    ) -> Path:
        """Salva os dados brutos/normalizados do INMET e do meteoblue em formato tabular."""
        linhas: list[str] = [
            "#" * self.largura,
            "1. DADOS COLETADOS (INMET + METEOBLUE)",
            "#" * self.largura,
            "",
            f"INMET | Estação: {observado.get('estacao_id', '--')} | "
            f"Período: {observado.get('periodo_inicio', '--')} a {observado.get('periodo_fim', '--')} | "
            f"Cobertura: {self._fmt(observado.get('cobertura_valida_pct'), '%')} "
            f"({observado.get('total_registros', 0)} registros)",
            "-" * self.largura,
            f"{'Data':<12} {'UTC':<6} {'Temp':<8} {'Umid':<8} "
            f"{'Chuva':<9} {'Vento':<9} {'Rajada':<9} {'Rad(kJ/m²)':<10}",
            "-" * self.largura,
        ]

        for r in observado.get("registros", []):
            linhas.append(
                f"{str(r.get('data', '--')):<12} "
                f"{str(r.get('hora_utc', '--')):<6} "
                f"{self._fmt(r.get('temp_inst_c'), '°C'):<8} "
                f"{self._fmt(r.get('umidade_inst_pct'), '%'):<8} "
                f"{self._fmt(r.get('chuva_mm'), 'mm'):<9} "
                f"{self._fmt(r.get('vento_vel_ms'), 'm/s'):<9} "
                f"{self._fmt(r.get('vento_rajada_ms'), 'm/s'):<9} "
                f"{self._fmt(r.get('radiacao_kj_m2')):<10}"
            )

        coords = previsao.get("coordenadas", {})
        linhas.extend(
            [
                "",
                f"METEOBLUE | Previsão: {previsao.get('periodo_inicio', '--')} a {previsao.get('periodo_fim', '--')} | "
                f"Coords: ({coords.get('lat', '--')}, {coords.get('lon', '--')})",
                "-" * self.largura,
                f"{'Data':<12} {'T.Min':<8} {'T.Max':<8} {'Umid.Min':<10} "
                f"{'Chuva':<9} {'Prob.':<8} {'Vento Max':<10}",
                "-" * self.largura,
            ]
        )

        for d in previsao.get("dias", []):
            linhas.append(
                f"{str(d.get('data', '--')):<12} "
                f"{self._fmt(d.get('temp_min_c'), '°C'):<8} "
                f"{self._fmt(d.get('temp_max_c'), '°C'):<8} "
                f"{self._fmt(d.get('umidade_min_pct'), '%'):<10} "
                f"{self._fmt(d.get('chuva_mm'), 'mm'):<9} "
                f"{self._fmt(d.get('probabilidade_chuva_pct'), '%'):<8} "
                f"{self._fmt(d.get('vento_max_ms'), 'm/s'):<10}"
            )

        linhas.append("")
        return self._adicionar_linhas(linhas)

    def salvar_metricas(self, metricas: dict[str, Any]) -> Path:
        """Salva o resumo das métricas calculadas (observado 7d e previsto 7d)."""
        obs = metricas.get("observado_7d", {})
        prev = metricas.get("previsto_7d", {})

        linhas: list[str] = [
            "#" * self.largura,
            "2. MÉTRICAS CALCULADAS",
            "#" * self.largura,
            "",
        ]

        if obs:
            temp = obs.get("temperatura_c", {})
            umid = obs.get("umidade_pct", {})
            chuva = obs.get("precipitacao_mm", {})
            vento = obs.get("vento", {})
            pico_chuva = chuva.get("maior_acumulado_diario", {})

            linhas.extend(
                [
                    f"[OBSERVADO 7 DIAS - INMET {obs.get('estacao_id', '--')}] "
                    f"({obs.get('periodo_inicio', '--')} a {obs.get('periodo_fim', '--')})",
                    "-" * self.largura,
                    f"Cobertura   : {self._fmt(obs.get('cobertura_valida_pct'), '%')}",
                    f"Temperatura : Média {self._fmt(temp.get('media'), '°C')} | "
                    f"Máx {self._fmt(temp.get('maxima', {}).get('valor'), '°C')} "
                    f"({temp.get('maxima', {}).get('data') or '--'}) | "
                    f"Mín {self._fmt(temp.get('minima', {}).get('valor'), '°C')} "
                    f"({temp.get('minima', {}).get('data') or '--'})",
                    f"Umidade     : Média {self._fmt(umid.get('media'), '%')} | "
                    f"Mín {self._fmt(umid.get('minima', {}).get('valor'), '%')} "
                    f"({umid.get('minima', {}).get('data') or '--'})",
                    f"Precipitação: Total {self._fmt(chuva.get('total'), ' mm')} | "
                    f"Dias c/ chuva: {chuva.get('dias_com_chuva', 0)} | "
                    f"Maior dia: {self._fmt(pico_chuva.get('valor'), ' mm')} "
                    f"({pico_chuva.get('data') or '--'})",
                    f"Vento       : Médio {self._fmt(vento.get('medio_ms'), ' m/s')} "
                    f"({self._fmt(vento.get('medio_kmh'), ' km/h')}) | "
                    f"Rajada máx: {self._fmt(vento.get('rajada_max_ms'), ' m/s')} "
                    f"({self._fmt(vento.get('rajada_max_kmh'), ' km/h')} em {vento.get('rajada_max_data') or '--'})",
                    f"Radiação    : Média diária {self._fmt(obs.get('radiacao_mj_m2_dia_media'), ' MJ/m²/dia', casas=2)}",
                    "",
                ]
            )

        if prev:
            temp = prev.get("temperatura_c", {})
            umid = prev.get("umidade_pct", {})
            chuva = prev.get("precipitacao_mm", {})
            vento = prev.get("vento", {})
            pico_chuva = chuva.get("maior_volume_diario", {})
            datas_chuva = ", ".join(chuva.get("datas_com_chuva", [])) or "--"

            linhas.extend(
                [
                    f"[PREVISÃO 7 DIAS - METEOBLUE] "
                    f"({prev.get('periodo_inicio', '--')} a {prev.get('periodo_fim', '--')})",
                    "-" * self.largura,
                    f"Temperatura : Média {self._fmt(temp.get('media'), '°C')} | "
                    f"Máx {self._fmt(temp.get('maxima', {}).get('valor'), '°C')} "
                    f"({temp.get('maxima', {}).get('data') or '--'}) | "
                    f"Mín {self._fmt(temp.get('minima', {}).get('valor'), '°C')} "
                    f"({temp.get('minima', {}).get('data') or '--'})",
                    f"Umidade     : Média {self._fmt(umid.get('media'), '%')} | "
                    f"Mín {self._fmt(umid.get('minima', {}).get('valor'), '%')} "
                    f"({umid.get('minima', {}).get('data') or '--'})",
                    f"Precipitação: Total {self._fmt(chuva.get('total'), ' mm')} | "
                    f"Dias c/ chuva: {chuva.get('dias_com_chuva', 0)} ({datas_chuva}) | "
                    f"Maior dia: {self._fmt(pico_chuva.get('valor'), ' mm')} "
                    f"({pico_chuva.get('data') or '--'}) | "
                    f"Prob. máx: {self._fmt(chuva.get('probabilidade_max_pct'), '%', casas=0)}",
                    f"Vento       : Médio {self._fmt(vento.get('medio_ms'), ' m/s')} "
                    f"({self._fmt(vento.get('medio_kmh'), ' km/h')}) | "
                    f"Máx: {self._fmt(vento.get('max_ms'), ' m/s')} "
                    f"({self._fmt(vento.get('max_kmh'), ' km/h')} em {vento.get('max_data') or '--'})",
                    "",
                ]
            )

        return self._adicionar_linhas(linhas)

    def salvar_boletim(self, boletim: str) -> Path:
        """Salva o texto final do boletim gerado pela IA."""
        linhas = [
            "#" * self.largura,
            "3. BOLETIM CLIMATOLÓGICO SEMANAL (IA)",
            "#" * self.largura,
            "",
            boletim.strip(),
            "",
            "=" * self.largura,
        ]
        return self._adicionar_linhas(linhas)