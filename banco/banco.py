from contextlib import contextmanager
from datetime import date, datetime
import json
from pathlib import Path
import sqlite3
from typing import Any, Iterator


class BancoBoletins:
    """Gerencia o armazenamento e a busca semanal de boletins climáticos em SQLite."""

    def __init__(self, caminho_banco: str = "dados/climagro.db") -> None:
        self.caminho_banco = Path(caminho_banco)
        self.caminho_banco.parent.mkdir(parents=True, exist_ok=True)
        self._inicializar_tabela()

    @contextmanager
    def _conexao(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.caminho_banco, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _inicializar_tabela(self) -> None:
        with self._conexao() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS boletins_semanais (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    estacao_id TEXT NOT NULL,
                    ano INTEGER NOT NULL,
                    semana_iso INTEGER NOT NULL,
                    data_inicio_inmet TEXT NOT NULL,
                    data_fim_inmet TEXT NOT NULL,
                    data_inicio_meteoblue TEXT NOT NULL,
                    data_fim_meteoblue TEXT NOT NULL,
                    boletim_inmet TEXT NOT NULL,
                    boletim_meteoblue TEXT NOT NULL,
                    metricas_json_inmet TEXT NOT NULL,
                    metricas_json_meteoblue TEXT NOT NULL,
                    observado_json TEXT,
                    previsao_json TEXT,
                    modelo_ia TEXT,
                    criado_em TEXT NOT NULL,
                    atualizado_em TEXT NOT NULL,
                    UNIQUE (estacao_id, ano, semana_iso)
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_boletins_busca_data
                ON boletins_semanais (estacao_id, data_inicio_inmet, data_fim_inmet)
                """
            )

    @staticmethod
    def _parse_data(valor: str) -> date:
        """Aceita datas nos formatos YYYY-MM-DD ou DD/MM/YYYY."""
        texto = valor.strip()
        for formato in ("%Y-%m-%d", "%d/%m/%Y"):
            try:
                return datetime.strptime(texto, formato).date()
            except ValueError:
                continue
        raise ValueError(f"Formato de data inválido: {valor!r}. Use YYYY-MM-DD ou DD/MM/YYYY.")

    @staticmethod
    def _serializar_linha(
        row: sqlite3.Row | None,
        incluir_dados_brutos: bool = False,
    ) -> dict[str, Any] | None:
        if row is None:
            return None

        resultado: dict[str, Any] = {
            "id": row["id"],
            "estacao_id": row["estacao_id"],
            "ano": row["ano"],
            "semana_iso": row["semana_iso"],
            "data_inicio_inmet": row["data_inicio_inmet"],
            "data_fim_inmet": row["data_fim_inmet"],
            "data_inicio_meteoblue": row["data_inicio_meteoblue"],
            "data_fim_meteoblue": row["data_fim_meteoblue"],
            "boletim_inmet": row["boletim_inmet"],
            "boletim_meteoblue": row["boletim_meteoblue"],
            "metricas_inmet": json.loads(row["metricas_json_inmet"]),
            "metricas_meteoblue": json.loads(row["metricas_json_meteoblue"]),
            "modelo_ia": row["modelo_ia"],
            "criado_em": row["criado_em"],
            "atualizado_em": row["atualizado_em"],
        }

        if incluir_dados_brutos:
            resultado["observado"] = (
                json.loads(row["observado_json"]) if row["observado_json"] else None
            )
            resultado["previsao"] = (
                json.loads(row["previsao_json"]) if row["previsao_json"] else None
            )

        return resultado

    def salvar_boletim(
        self,
        estacao_id: str,
        data_inicio_inmet: str,
        data_fim_inmet: str,
        data_inicio_meteoblue: str,
        data_fim_meteoblue: str,
        boletim_inmet: str,
        boletim_meteoblue: str,
        metricas_inmet: dict[str, Any],
        metricas_meteoblue: dict[str, Any],
        observado: dict[str, Any] | None = None,
        previsao: dict[str, Any] | None = None,
        modelo_ia: str | None = None,
    ) -> dict[str, Any]:
        """Salva ou atualiza os boletins (INMET e meteoblue) da semana de referência."""
        dt_ini_inmet = self._parse_data(data_inicio_inmet)
        dt_fim_inmet = self._parse_data(data_fim_inmet)
        dt_ini_mb = self._parse_data(data_inicio_meteoblue)
        dt_fim_mb = self._parse_data(data_fim_meteoblue)

        iso = dt_fim_inmet.isocalendar()
        ano = iso.year
        semana_iso = iso.week
        agora = datetime.now().isoformat(timespec="seconds")

        with self._conexao() as conn:
            conn.execute(
                """
                INSERT INTO boletins_semanais (
                    estacao_id, ano, semana_iso,
                    data_inicio_inmet, data_fim_inmet,
                    data_inicio_meteoblue, data_fim_meteoblue,
                    boletim_inmet, boletim_meteoblue,
                    metricas_json_inmet, metricas_json_meteoblue,
                    observado_json, previsao_json,
                    modelo_ia, criado_em, atualizado_em
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(estacao_id, ano, semana_iso) DO UPDATE SET
                    data_inicio_inmet = excluded.data_inicio_inmet,
                    data_fim_inmet = excluded.data_fim_inmet,
                    data_inicio_meteoblue = excluded.data_inicio_meteoblue,
                    data_fim_meteoblue = excluded.data_fim_meteoblue,
                    boletim_inmet = excluded.boletim_inmet,
                    boletim_meteoblue = excluded.boletim_meteoblue,
                    metricas_json_inmet = excluded.metricas_json_inmet,
                    metricas_json_meteoblue = excluded.metricas_json_meteoblue,
                    observado_json = excluded.observado_json,
                    previsao_json = excluded.previsao_json,
                    modelo_ia = excluded.modelo_ia,
                    atualizado_em = excluded.atualizado_em
                """,
                (
                    estacao_id.upper(),
                    ano,
                    semana_iso,
                    dt_ini_inmet.isoformat(),
                    dt_fim_inmet.isoformat(),
                    dt_ini_mb.isoformat(),
                    dt_fim_mb.isoformat(),
                    boletim_inmet.strip(),
                    boletim_meteoblue.strip(),
                    json.dumps(metricas_inmet, ensure_ascii=False),
                    json.dumps(metricas_meteoblue, ensure_ascii=False),
                    json.dumps(observado, ensure_ascii=False) if observado is not None else None,
                    json.dumps(previsao, ensure_ascii=False) if previsao is not None else None,
                    modelo_ia,
                    agora,
                    agora,
                ),
            )

        salvo = self.buscar_por_semana(estacao_id, ano, semana_iso)
        assert salvo is not None
        return salvo

    def buscar_por_semana(
        self,
        estacao_id: str,
        ano: int,
        semana_iso: int,
        incluir_dados_brutos: bool = False,
    ) -> dict[str, Any] | None:
        with self._conexao() as conn:
            row = conn.execute(
                """
                SELECT * FROM boletins_semanais
                WHERE estacao_id = ? AND ano = ? AND semana_iso = ?
                """,
                (estacao_id.upper(), ano, semana_iso),
            ).fetchone()
        return self._serializar_linha(row, incluir_dados_brutos)

    def buscar_por_data(
        self,
        estacao_id: str,
        data_referencia: str,
        incluir_dados_brutos: bool = False,
    ) -> dict[str, Any] | None:
        """Busca a edição semanal cujo período observado (INMET) contém a data informada."""
        data_iso = self._parse_data(data_referencia).isoformat()
        with self._conexao() as conn:
            row = conn.execute(
                """
                SELECT * FROM boletins_semanais
                WHERE estacao_id = ?
                  AND ? BETWEEN data_inicio_inmet AND data_fim_inmet
                ORDER BY ano DESC, semana_iso DESC
                LIMIT 1
                """,
                (estacao_id.upper(), data_iso),
            ).fetchone()
        return self._serializar_linha(row, incluir_dados_brutos)

    def buscar_ultimo(
        self,
        estacao_id: str,
        incluir_dados_brutos: bool = False,
    ) -> dict[str, Any] | None:
        with self._conexao() as conn:
            row = conn.execute(
                """
                SELECT * FROM boletins_semanais
                WHERE estacao_id = ?
                ORDER BY ano DESC, semana_iso DESC
                LIMIT 1
                """,
                (estacao_id.upper(),),
            ).fetchone()
        return self._serializar_linha(row, incluir_dados_brutos)

    def listar_historico(
        self,
        estacao_id: str,
        limite: int = 12,
    ) -> list[dict[str, Any]]:
        with self._conexao() as conn:
            rows = conn.execute(
                """
                SELECT id, estacao_id, ano, semana_iso,
                       data_inicio_inmet, data_fim_inmet,
                       data_inicio_meteoblue, data_fim_meteoblue,
                       modelo_ia, criado_em, atualizado_em
                FROM boletins_semanais
                WHERE estacao_id = ?
                ORDER BY ano DESC, semana_iso DESC
                LIMIT ?
                """,
                (estacao_id.upper(), limite),
            ).fetchall()
        return [dict(row) for row in rows]

