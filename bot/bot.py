import os
from datetime import datetime
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_groq import ChatGroq

load_dotenv()

os.environ["GROQ_API_KEY"] = os.getenv("GROQ_API_KEY", "")


class BoletimClimatologicoBot:
    """Gera boletins climatológicos semanais separados (INMET e meteoblue) usando LangChain + Groq."""

    def __init__(
        self,
        model_name: str = "openai/gpt-oss-20b",
        temperature: float = 0.2,
    ) -> None:
        self.model_name = model_name
        self.__chat = ChatGroq(model=model_name, temperature=temperature)

    @staticmethod
    def _fmt_num(valor: float | None, casas: int = 1) -> str:
        if valor is None:
            return "Não informado"
        return f"{valor:.{casas}f}".replace(".", ",")

    @staticmethod
    def _fmt_dia(data_iso: str | None) -> str:
        if not data_iso:
            return "Não informado"
        try:
            return datetime.strptime(data_iso, "%Y-%m-%d").strftime("%d/%m")
        except ValueError:
            return data_iso

    @staticmethod
    def _fmt_periodo(inicio_iso: str | None, fim_iso: str | None) -> str:
        if not inicio_iso or not fim_iso:
            return "Período não informado"
        try:
            dt_ini = datetime.strptime(inicio_iso, "%Y-%m-%d")
            dt_fim = datetime.strptime(fim_iso, "%Y-%m-%d")
            return f"{dt_ini.strftime('%d/%m')} a {dt_fim.strftime('%d/%m/%Y')}"
        except ValueError:
            return f"{inicio_iso} a {fim_iso}"

    def __build_messages(self, history_messages: list | None, question: str) -> list:
        messages = []
        if history_messages:
            for message in history_messages:
                if "role" in message:
                    role = message.get("role")
                    content = message.get("content")
                else:
                    role = "assistant" if message.get("fromMe") else "user"
                    content = message.get("body")

                if not content or not str(content).strip():
                    continue

                if role == "user":
                    messages.append(HumanMessage(content=str(content).strip()))
                else:
                    messages.append(AIMessage(content=str(content).strip()))

        if question:
            messages.append(HumanMessage(content=question))

        return messages

    def gerar_boletim_inmet(
        self,
        metricas_inmet: dict[str, Any],
        contexto: dict[str, Any] | None = None,
        question: str | None = None,
        history_messages: list | None = None,
    ) -> str:
        """Gera apenas o boletim dos últimos 7 dias observados (INMET)."""
        obs = metricas_inmet.get("observado_7d", metricas_inmet)
        ctx = contexto or {}

        obs_temp = obs.get("temperatura_c", {})
        obs_umid = obs.get("umidade_pct", {})
        obs_chuva = obs.get("precipitacao_mm", {})
        obs_vento = obs.get("vento", {})

        demanda = ctx.get("demanda_hidrica_mm")
        demanda_txt = f"{self._fmt_num(demanda)} mm" if demanda is not None else "Não informado"

        balanco = ctx.get("balanco_hidrico_mm")
        if balanco is None:
            balanco_txt = "Não informado"
        elif balanco >= 0:
            balanco_txt = f"Excedente hídrico de {self._fmt_num(balanco)} mm"
        else:
            balanco_txt = f"Déficit hídrico de {self._fmt_num(abs(balanco))} mm"

        historico = ctx.get("historico_regiao")
        historico_txt = str(historico) if historico else "Não informado"

        SYSTEM_TEMPLATE = """
Você é um Engenheiro Agrônomo e especialista em agrometeorologia.
Redija exclusivamente o parágrafo de dados observados do **Boletim climatológico semanal** com base nos números abaixo.

<dados_observados>
Localidade / Estação: {localidade} ({estacao_id})
Período: {obs_periodo}
Temperatura Média: {obs_temp_media} °C | Máxima: {obs_temp_max} °C (dia {obs_temp_max_dia}) | Mínima: {obs_temp_min} °C (dia {obs_temp_min_dia})
Umidade Relativa Média: {obs_umid_media}% | Mínima: {obs_umid_min}% (dia {obs_umid_min_dia})
Vento Médio: {obs_vento_medio_ms} m/s | Maior Rajada: {obs_vento_rajada_ms} m/s ({obs_vento_rajada_kmh} km/h) no dia {obs_vento_rajada_dia}
Precipitação Acumulada: {obs_chuva_total} mm | Maior acumulado diário: {obs_chuva_maior_dia_mm} mm (dia {obs_chuva_maior_dia})
Radiação Global Média Diária: {obs_radiacao_mj} MJ/m²/dia
Demanda Hídrica da Cultura: {demanda_hidrica}
Balanço Hídrico da Semana: {balanco_hidrico}
Referência Histórica / Acumulado do Mês: {historico_regiao}
</dados_observados>

## Formato Obrigatório
Escreva apenas um parágrafo corrido (sem título extra, sem previsão futura e sem listas):

{obs_periodo} – Durante a semana, a temperatura média do ar foi de {obs_temp_media} °C, com temperatura máxima de {obs_temp_max} °C, registrada no dia {obs_temp_max_dia}, e temperatura mínima de {obs_temp_min} °C, observada no dia {obs_temp_min_dia}. A umidade relativa do ar apresentou média de {obs_umid_media}%, com valor mínimo de {obs_umid_min}%, registrado no dia {obs_umid_min_dia}. A velocidade média do vento foi de {obs_vento_medio_ms} m/s, enquanto a maior rajada atingiu {obs_vento_rajada_ms} m/s ({obs_vento_rajada_kmh} km/h), no dia {obs_vento_rajada_dia}. [Incluir precipitação e, somente se informados, demanda hídrica, balanço hídrico e comparação histórica.]

## Regras Rigorosas
1. Se a precipitação acumulada for 0,0 mm, escreva: "Não houve registro de precipitação durante o período." Caso contrário, informe o acumulado e o maior volume diário com a data.
2. NÃO invente valores: omita totalmente demanda hídrica, balanço hídrico e comparação histórica quando constar "Não informado".
3. Não inclua previsão para a próxima semana neste texto.
"""

        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", SYSTEM_TEMPLATE),
                MessagesPlaceholder(variable_name="messages"),
            ]
        )

        chain = prompt | self.__chat | StrOutputParser()

        return chain.invoke(
            {
                "localidade": ctx.get("localidade", f"Estação {obs.get('estacao_id', 'N/A')}"),
                "estacao_id": obs.get("estacao_id", "N/A"),
                "obs_periodo": self._fmt_periodo(obs.get("periodo_inicio"), obs.get("periodo_fim")),
                "obs_temp_media": self._fmt_num(obs_temp.get("media")),
                "obs_temp_max": self._fmt_num(obs_temp.get("maxima", {}).get("valor")),
                "obs_temp_max_dia": self._fmt_dia(obs_temp.get("maxima", {}).get("data")),
                "obs_temp_min": self._fmt_num(obs_temp.get("minima", {}).get("valor")),
                "obs_temp_min_dia": self._fmt_dia(obs_temp.get("minima", {}).get("data")),
                "obs_umid_media": self._fmt_num(obs_umid.get("media")),
                "obs_umid_min": self._fmt_num(obs_umid.get("minima", {}).get("valor")),
                "obs_umid_min_dia": self._fmt_dia(obs_umid.get("minima", {}).get("data")),
                "obs_vento_medio_ms": self._fmt_num(obs_vento.get("medio_ms")),
                "obs_vento_rajada_ms": self._fmt_num(obs_vento.get("rajada_max_ms")),
                "obs_vento_rajada_kmh": self._fmt_num(obs_vento.get("rajada_max_kmh")),
                "obs_vento_rajada_dia": self._fmt_dia(obs_vento.get("rajada_max_data")),
                "obs_chuva_total": self._fmt_num(obs_chuva.get("total")),
                "obs_chuva_maior_dia_mm": self._fmt_num(obs_chuva.get("maior_acumulado_diario", {}).get("valor")),
                "obs_chuva_maior_dia": self._fmt_dia(obs_chuva.get("maior_acumulado_diario", {}).get("data")),
                "obs_radiacao_mj": self._fmt_num(obs.get("radiacao_mj_m2_dia_media"), casas=2),
                "demanda_hidrica": demanda_txt,
                "balanco_hidrico": balanco_txt,
                "historico_regiao": historico_txt,
                "messages": self.__build_messages(
                    history_messages,
                    question or "Gere o parágrafo observado do boletim climatológico semanal.",
                ),
            }
        )

    def gerar_boletim_meteoblue(
        self,
        metricas_meteoblue: dict[str, Any],
        contexto: dict[str, Any] | None = None,
        question: str | None = None,
        history_messages: list | None = None,
    ) -> str:
        """Gera apenas o boletim de previsão dos próximos 7 dias (meteoblue)."""
        prev = metricas_meteoblue.get("previsto_7d", metricas_meteoblue)
        ctx = contexto or {}

        prev_temp = prev.get("temperatura_c", {})
        prev_umid = prev.get("umidade_pct", {})
        prev_chuva = prev.get("precipitacao_mm", {})
        prev_vento = prev.get("vento", {})

        datas_prev_chuva = prev_chuva.get("datas_com_chuva", [])
        if datas_prev_chuva:
            prev_dias_chuva_txt = ", ".join(self._fmt_dia(d) for d in datas_prev_chuva)
        elif (prev_chuva.get("total") or 0) > 0:
            qtd = prev_chuva.get("dias_com_chuva", 0)
            prev_dias_chuva_txt = f"{qtd} dia(s) da semana"
        else:
            prev_dias_chuva_txt = "Sem previsão de chuva para o período"

        SYSTEM_TEMPLATE = """
Você é um Engenheiro Agrônomo e especialista em agrometeorologia.
Redija exclusivamente o parágrafo de previsão semanal e destaque meteorológico com base nos números abaixo.

<dados_previsao>
Localidade: {localidade}
Período: {prev_periodo}
Temperatura: entre {prev_temp_min} °C e {prev_temp_max} °C
Umidade Relativa Mínima: {prev_umid_min}%
Dias com previsão de chuva: {prev_dias_chuva}
Volume esperado na semana: {prev_chuva_total} mm (Probabilidade máxima: {prev_prob_max}%)
Vento máximo previsto: {prev_vento_max_kmh} km/h
</dados_previsao>

## Formato Obrigatório
Escreva apenas um parágrafo corrido (sem título extra, sem dados passados e sem listas):

{prev_periodo} – A previsão sinaliza condição de temperatura variando entre {prev_temp_min} °C e {prev_temp_max} °C, com umidade relativa do ar mínima de {prev_umid_min}% e [informar previsão de chuva com os dias e o volume esperado em mm, ou informar que não há previsão de chuva para o período]. O destaque meteorológico da semana é [redigir de forma sucinta informativos agronômicos e orientações úteis para toda a população de acordo com o cenário previsto].

## Regras Rigorosas
1. Adapte o destaque meteorológico ao cenário real previsto em 2 a 3 frases curtas (cenário chuvoso: atenção a alagamentos, janelas de pulverização/mecanização e doenças fúngicas; cenário seco: risco de queimadas, aceiros nas fazendas, manejo da irrigação e hidratação da população).
2. Não inclua o rótulo "cenário chuvoso/seco/intermediário" no texto final — escreva diretamente a orientação de forma natural.
3. Não invente dados que não foram fornecidos.
"""

        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", SYSTEM_TEMPLATE),
                MessagesPlaceholder(variable_name="messages"),
            ]
        )

        chain = prompt | self.__chat | StrOutputParser()

        return chain.invoke(
            {
                "localidade": ctx.get("localidade", "Região monitorada"),
                "prev_periodo": self._fmt_periodo(prev.get("periodo_inicio"), prev.get("periodo_fim")),
                "prev_temp_min": self._fmt_num(prev_temp.get("minima", {}).get("valor")),
                "prev_temp_max": self._fmt_num(prev_temp.get("maxima", {}).get("valor")),
                "prev_umid_min": self._fmt_num(prev_umid.get("minima", {}).get("valor")),
                "prev_chuva_total": self._fmt_num(prev_chuva.get("total")),
                "prev_dias_chuva": prev_dias_chuva_txt,
                "prev_prob_max": self._fmt_num(prev_chuva.get("probabilidade_max_pct"), casas=0),
                "prev_vento_max_kmh": self._fmt_num(prev_vento.get("max_kmh")),
                "messages": self.__build_messages(
                    history_messages,
                    question or "Gere o parágrafo de previsão do boletim climatológico semanal.",
                ),
            }
        )