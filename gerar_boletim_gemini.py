"""
=============================================================================
GERADOR DE BOLETIM DIÁRIO DA QUALIDADE DO AR COM GEMINI (NOVEMBRO DE 2026)
Exclusivo para a estação de monitoramento de Santarém (PA)
=============================================================================
"""

import os
import sys
import io
import base64
import argparse
import requests
import pandas as pd
from datetime import datetime, date, timedelta
from PIL import Image, ImageDraw
from dotenv import load_dotenv

# Carrega variáveis de ambiente (.env)
load_dotenv()

# Constantes e Diretórios
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "saida")
DELL_DIR = os.path.join(BASE_DIR, "Boletim da DELL")
MODELO_REF_PATH = os.path.join(BASE_DIR, "modelo_referencia.png")

# Configurações via ambiente / padrão
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
API_URL = os.getenv("API_URL", "").strip()
API_TOKEN = os.getenv("API_TOKEN", "").strip()
ESTACAO_ID = os.getenv("ESTACAO_ID", "fioares-santarem").strip()
CSV_FALLBACK_PATH = os.path.join(BASE_DIR, "dados.csv")
DRIVE_PATH = os.getenv("DRIVE_PATH", "").strip()

def sincronizar_com_drive(caminho_arquivo: str):
    """Copia o boletim gerado automaticamente para a pasta do Google Drive configurada."""
    if DRIVE_PATH and os.path.isdir(DRIVE_PATH):
        try:
            import shutil
            nome_arquivo = os.path.basename(caminho_arquivo)
            destino = os.path.join(DRIVE_PATH, nome_arquivo)
            shutil.copy2(caminho_arquivo, destino)
            print(f"[DRIVE] Sincronizado para Google Drive: {destino}")
        except Exception as e:
            print(f"[AVISO] Falha ao sincronizar com Google Drive ({e})")


# Trava estrita de data: Novembro de 2026
ANO_ALVO = 2026
MES_ALVO = 11
DATA_INICIO_NOVEMBRO = date(2026, 11, 1)
DATA_FIM_NOVEMBRO = date(2026, 11, 30)

# Data de início padrão para execução: 2026-11-17 (dias 01 a 16 já prontos em 'Boletim da DELL')
DATA_INICIO_EXECUCAO_ENV = os.getenv("DATA_INICIO_NOVEMBRO", "2026-11-17").strip()

NOMES_MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
]


def formatar_data_extenso(data_obj: date) -> str:
    """Retorna data no formato: DD de Novembro de YYYY."""
    mes = NOMES_MESES[data_obj.month - 1]
    return f"{data_obj.day:02d} de {mes} de {data_obj.year}"


def carregar_dados_estacao() -> pd.DataFrame:
    """
    Busca os dados na API_URL com headers de autorização se houver.
    Se a API_URL não estiver preenchida ou falhar, utiliza o CSV local como fallback.
    Filtra estritamente para a estação de Santarém (PA).
    """
    df = None

    if API_URL:
        print(f"[API] Consultando dados da API: {API_URL}...")
        try:
            headers = {}
            if API_TOKEN:
                headers["Authorization"] = f"Bearer {API_TOKEN}"
            
            resp = requests.get(API_URL, headers=headers, params={"estacao": ESTACAO_ID}, timeout=25)
            resp.raise_for_status()
            
            content_type = resp.headers.get("Content-Type", "")
            if "application/json" in content_type:
                json_data = resp.json()
                if isinstance(json_data, dict):
                    for key in ["data", "records", "leituras", "dados"]:
                        if key in json_data and isinstance(json_data[key], list):
                            df = pd.DataFrame(json_data[key])
                            break
                    if df is None:
                        df = pd.DataFrame([json_data])
                elif isinstance(json_data, list):
                    df = pd.DataFrame(json_data)
            else:
                df = pd.read_csv(io.StringIO(resp.text), sep=None, engine="python")
                
            print(f"[API] Sucesso! {len(df)} registros obtidos via API.")
        except Exception as e:
            print(f"[AVISO] Falha ao consultar API ({e}). Alternando para CSV local de fallback...")
            df = None

    if df is None:
        if not os.path.exists(CSV_FALLBACK_PATH):
            candidatos = [f for f in os.listdir(BASE_DIR) if f.endswith(".csv")]
            if candidatos:
                alt_path = os.path.join(BASE_DIR, candidatos[0])
                print(f"[CSV] Utilizando arquivo CSV alternativo: {alt_path}")
                df = pd.read_csv(alt_path, sep=";", encoding="utf-8-sig")
            else:
                raise FileNotFoundError(f"Nenhum arquivo CSV encontrado em {CSV_FALLBACK_PATH} para fallback.")
        else:
            print(f"[CSV] Carregando dados locais de: {CSV_FALLBACK_PATH}...")
            df = pd.read_csv(CSV_FALLBACK_PATH, sep=";", encoding="utf-8-sig")

    df.columns = [c.strip().replace("\ufeff", "") for c in df.columns]

    # FILTRO EXCLUSIVO PARA SANTARÉM (PA)
    if "ID_FioAres" in df.columns:
        df = df[df["ID_FioAres"].astype(str).str.lower() == ESTACAO_ID.lower()]
    elif "Municipio" in df.columns:
        df = df[df["Municipio"].astype(str).str.contains("Santarém|Santarem", case=False, na=False)]
    elif "Estacao" in df.columns:
        df = df[df["Estacao"].astype(str).str.contains("Campus Tapajós|Tapajos|Ufopa", case=False, na=False)]

    if df.empty:
        raise ValueError(f"Nenhum dado encontrado para a estação '{ESTACAO_ID}' em Santarém (PA).")

    for col in ["MP25_ugm3", "IQAr", "Temperatura_C", "Umidade_pct"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if "Data_ISO" in df.columns:
        df["Data_ISO"] = df["Data_ISO"].astype(str).str.strip()
    elif "Data" in df.columns:
        df["Data_ISO"] = pd.to_datetime(df["Data"], format="%d/%m/%Y", errors="coerce").dt.strftime("%Y-%m-%d")

    return df


def calcular_metricas_dia(df_dia: pd.DataFrame, df_historico: pd.DataFrame = None) -> dict:
    """
    Calcula as métricas diárias estritamente exigidas para Santarém:
    - Média diária de MP2,5 (µg/m³, 1 casa decimal com vírgula)
    - Temperatura máxima (°C, 1 casa decimal com vírgula)
    - IQAr mínimo, máximo e média arredondada
    - Status Geral: BOA (IQAr <= 40), MODERADA (41-80) ou RUIM (> 80)
    - Pico de MP2,5 (µg/m³) e horário exato (HH:00h)
    - Contagem e percentual de horas acima de 15 µg/m³
    - Lista com os 24 valores horários de MP2,5 (00h a 23h)
    """
    valid_mp = df_dia[(df_dia["MP25_ugm3"].notna()) & (df_dia["MP25_ugm3"] >= 0) & (df_dia["MP25_ugm3"] < 1000)]
    valid_iqar = df_dia[(df_dia["IQAr"].notna()) & (df_dia["IQAr"] >= 0) & (df_dia["IQAr"] < 1000)]
    valid_temp = df_dia[(df_dia["Temperatura_C"].notna()) & (df_dia["Temperatura_C"] >= 0) & (df_dia["Temperatura_C"] < 60)]
    valid_ur = df_dia[(df_dia["Umidade_pct"].notna()) & (df_dia["Umidade_pct"] >= 0) & (df_dia["Umidade_pct"] <= 100)] if "Umidade_pct" in df_dia.columns else pd.DataFrame()

    if valid_mp.empty:
        raise ValueError("Nenhum registro válido de MP2,5 para este dia.")

    # 1. Média diária de MP2,5
    media_mp25_val = float(valid_mp["MP25_ugm3"].mean())
    media_mp25_str = f"{media_mp25_val:.1f}".replace(".", ",")

    # 2. Temperatura máxima
    if not valid_temp.empty:
        temp_max_val = float(valid_temp["Temperatura_C"].max())
        temp_max_str = f"{temp_max_val:.1f}".replace(".", ",")
    else:
        temp_max_val = 34.0
        temp_max_str = "N/D"

    # Umidade mínima
    min_ur_str = f"{valid_ur['Umidade_pct'].min():.0f}" if not valid_ur.empty else "40"

    # 3. IQAr diário conforme CONAMA 506/2024 & Guia Técnico MMA 2026 (0–15 Boa)
    # Quando o dia em andamento tem <16h, usa a média móvel real das últimas 24h (histórico + dia)
    total_horas = len(valid_mp)
    media_para_iqar = media_mp25_val
    if total_horas < 16 and df_historico is not None and not df_historico.empty:
        hist_valid = df_historico[(df_historico["MP25_ugm3"].notna()) & (df_historico["MP25_ugm3"] >= 0) & (df_historico["MP25_ugm3"] < 1000)].copy()
        if "Data_ISO" in hist_valid.columns and "Data_ISO" in valid_mp.columns:
            dia_ref = str(valid_mp["Data_ISO"].iloc[-1])
            hist_ate_dia = hist_valid[hist_valid["Data_ISO"] <= dia_ref]
            if "Hora" in hist_ate_dia.columns:
                hist_ate_dia = hist_ate_dia.sort_values(["Data_ISO", "Hora"])
            else:
                hist_ate_dia = hist_ate_dia.sort_values(["Data_ISO"])
            ultimas_24 = hist_ate_dia.tail(24)
            if len(ultimas_24) >= 16:
                media_para_iqar = float(ultimas_24["MP25_ugm3"].mean())
                media_mp25_val = media_para_iqar
                media_mp25_str = f"{media_mp25_val:.1f}".replace(".", ",")

    c_int = round(media_para_iqar)
    if c_int <= 15: iqar_daily = round((c_int / 15.0) * 40.0)
    elif c_int <= 50: iqar_daily = round(41.0 + ((c_int - 16.0) / 34.0) * 39.0)
    elif c_int <= 75: iqar_daily = round(81.0 + ((c_int - 51.0) / 24.0) * 39.0)
    elif c_int <= 125: iqar_daily = round(121.0 + ((c_int - 76.0) / 49.0) * 79.0)
    elif c_int <= 300: iqar_daily = round(201.0 + ((c_int - 126.0) / 174.0) * 199.0)
    else: iqar_daily = min(500, round(400.0 + (c_int - 300.0)))

    iqar_medio = int(iqar_daily)
    if not valid_iqar.empty:
        iqar_min = int(round(valid_iqar["IQAr"].min()))
        iqar_max = int(round(valid_iqar["IQAr"].max()))
    else:
        iqar_min = iqar_medio
        iqar_max = iqar_medio

    # 4. Status Geral (IQAr 24h — desvinculado de episódios críticos CONAMA 518/2026 e sem falsa segurança)
    if iqar_medio <= 40:
        status = "BOA"
        cor_nome = "Verde"
        cor_hex = "#16a34a"
        descricao_saude = "Baixo risco à saúde para a maioria da população (compatível com o Padrão Final CONAMA 506/2024 e diretriz diária OMS). Pessoas muito sensíveis devem observar sintomas."
        rec1 = "Condições adequadas para atividades ao ar livre"
        rec2 = "Manter hidratação regular"
        rec3 = "Observar sintomas em pessoas muito sensíveis"
        term_level = 22
    elif iqar_medio <= 80:
        status = "MODERADA"
        cor_nome = "Âmbar"
        cor_hex = "#f59e0b"
        descricao_saude = "Pessoas de grupos sensíveis (crianças, idosos e cardiopatas) podem apresentar sintomas leves como tosse seca e cansaço."
        rec1 = "Grupos sensíveis: reduzir esforço físico prolongado"
        rec2 = "Manter-se bem hidratado ao longo do dia"
        rec3 = "Observar eventual desconforto em exercícios longos"
        term_level = 50
    elif iqar_medio <= 120:
        status = "RUIM"
        cor_nome = "Laranja"
        cor_hex = "#c2410c"
        descricao_saude = "Toda a população pode apresentar sintomas como tosse, ardência nos olhos e garganta seca, com efeitos mais intensos em grupos sensíveis."
        rec1 = "Reduzir esforço físico intenso ao ar livre"
        rec2 = "Reforçar hidratação constante"
        rec3 = "Grupos sensíveis: preferir ambientes internos"
        term_level = 70
    elif iqar_medio <= 200:
        status = "MUITO RUIM"
        cor_nome = "Vermelho"
        cor_hex = "#b91c1c"
        descricao_saude = "Agravamento de sintomas respiratórios em toda a população, com impactos mais severos em grupos sensíveis."
        rec1 = "Evitar atividades físicas ao ar livre"
        rec2 = "Considerar máscara PFF2/N95 em deslocamentos"
        rec3 = "Manter janelas fechadas nos picos de fumaça"
        term_level = 85
    else:
        status = "PÉSSIMA"
        cor_nome = "Roxo"
        cor_hex = "#6b21a8"
        descricao_saude = "Risco elevado de agravos respiratórios e cardiovasculares agudos em toda a população, especialmente em grupos sensíveis."
        rec1 = "Evitar atividades ao ar livre"
        rec2 = "Permanecer em ambiente interno protegido"
        rec3 = "Procurar atendimento de saúde em caso de falta de ar"
        term_level = 98

    # 5. Pico de MP2,5 e horário exato (HH:00h)
    idx_pico = valid_mp["MP25_ugm3"].idxmax()
    row_pico = valid_mp.loc[idx_pico]
    pico_val = float(row_pico["MP25_ugm3"])
    pico_val_str = f"{pico_val:.1f}".replace(".", ",")
    
    hora_raw = str(row_pico.get("Hora", "00:00")).strip()
    pico_hora = hora_raw.split(":")[0].zfill(2) + ":00h"

    # 6. Horas acima de 15 µg/m³
    horas_acima = int((valid_mp["MP25_ugm3"] > 15.0).sum())
    total_horas = len(valid_mp)
    pct_acima = (horas_acima / total_horas * 100.0) if total_horas > 0 else 0.0
    pct_acima_str = f"{pct_acima:.1f}".replace(".", ",")

    # 7. Valores horários de MP2,5 (00h a 23h)
    hours_data_chart = []
    horas_24 = {}
    for h in range(24):
        h_str = f"{h:02d}"
        sub_h = valid_mp[valid_mp["Hora"].astype(str).str.startswith(h_str)]
        if not sub_h.empty:
            val_h = float(sub_h["MP25_ugm3"].mean())
            horas_24[f"{h_str}h"] = val_h
            hours_data_chart.append({"hour": h, "val": val_h})
        else:
            horas_24[f"{h_str}h"] = None

    valores_horarios_texto = [
        f"{h}: {v:.1f}".replace(".", ",") + " µg/m³" if v is not None else f"{h}: N/D"
        for h, v in horas_24.items()
    ]

    return {
        "media_mp25": media_mp25_str,
        "media_mp25_num": media_mp25_val,
        "temp_max": temp_max_str,
        "min_ur": min_ur_str,
        "iqar_min": iqar_min,
        "iqar_max": iqar_max,
        "iqar_medio": iqar_medio,
        "status": status,
        "cor_nome": cor_nome,
        "cor_hex": cor_hex,
        "descricao_saude": descricao_saude,
        "pico_mp25": pico_val_str,
        "pico_hora": pico_hora,
        "horas_acima": horas_acima,
        "total_horas": total_horas,
        "pct_acima": pct_acima_str,
        "valores_horarios": horas_24,
        "valores_horarios_formatados": ", ".join(valores_horarios_texto),
        "hours_data_chart": hours_data_chart,
        "term_level": term_level,
        "rec1": rec1,
        "rec2": rec2,
        "rec3": rec3
    }


def gerar_imagem_com_gemini(client, ref_image: Image.Image, prompt_texto: str) -> Image.Image:
    """
    Chama client.models.generate_content usando gemini-2.5-flash-image
    com GenerateContentConfig(response_modalities=["IMAGE"], image_config=ImageConfig(aspect_ratio="3:4")).
    """
    from google.genai import types

    config = types.GenerateContentConfig(
        response_modalities=["IMAGE"],
        image_config=types.ImageConfig(
            aspect_ratio="3:4"
        )
    )

    response = client.models.generate_content(
        model="gemini-2.5-flash-image",
        contents=[ref_image, prompt_texto],
        config=config
    )

    if not response.candidates:
        raise RuntimeError("A API do Gemini não retornou candidatos.")

    for candidate in response.candidates:
        if not candidate.content or not candidate.content.parts:
            continue
        for part in candidate.content.parts:
            try:
                img = part.as_image()
                if img is not None:
                    return img
            except Exception:
                pass
            if getattr(part, "inline_data", None) and getattr(part.inline_data, "data", None):
                raw = part.inline_data.data
                if isinstance(raw, str):
                    raw = base64.b64decode(raw)
                return Image.open(io.BytesIO(raw))

    raise RuntimeError("Nenhum dado de imagem válido encontrado na resposta do modelo.")


# =============================================================================
# MOTOR DE RENDERIZAÇÃO DE ALTA FIDELIDADE LOCAL (CANVAS PLAYWRIGHT)
# Usado como fallback automático quando a cota do Gemini Free Tier está esgotada
# =============================================================================

def preparar_base_canvas_local():
    """Limpa os cards da imagem de referência para renderização pixel-perfect."""
    out_canvas = os.path.join(BASE_DIR, "base_canvas_clean.png")
    im = Image.open(MODELO_REF_PATH).convert("RGB")
    draw = ImageDraw.Draw(im)

    # Cor do céu no topo direito
    sky_color = im.getpixel((1400, 20))
    draw.rectangle([1100, 20, 1750, 110], fill=sky_color)

    # 4 cards principais limpos com branco puro (#ffffff)
    draw.rounded_rectangle([76, 435, 1716, 1060], radius=40, fill="#ffffff")
    draw.rounded_rectangle([76, 1085, 1045, 1920], radius=40, fill="#ffffff")
    draw.rounded_rectangle([1060, 1085, 1716, 1920], radius=40, fill="#ffffff")
    draw.rounded_rectangle([76, 1940, 1716, 2270], radius=40, fill="#ffffff")

    im.save(out_canvas, "PNG")
    return out_canvas


def build_svg_chart(hours_data):
    """Gera gráfico SVG com as 24 barras horárias de Santarém."""
    chart_w, chart_h = 880, 440
    pad_left, pad_right, pad_top, pad_bottom = 65, 25, 45, 55
    plot_w = chart_w - pad_left - pad_right
    plot_h = chart_h - pad_top - pad_bottom

    vals = [d["val"] for d in hours_data]
    max_val = max(vals) if vals else 50.0

    if max_val <= 45: max_scale = 50.0
    elif max_val <= 70: max_scale = 80.0
    elif max_val <= 110: max_scale = 120.0
    elif max_val <= 160: max_scale = 180.0
    elif max_val <= 210: max_scale = 230.0
    else: max_scale = max(250.0, ((int(max_val) // 50) + 1) * 50.0)

    steps = 4
    grid_lines = []
    for s in range(steps + 1):
        v = (max_scale / steps) * s
        y = pad_top + plot_h - ((v / max_scale) * plot_h)
        grid_lines.append(f'<line x1="{pad_left}" y1="{y:.1f}" x2="{chart_w - pad_right}" y2="{y:.1f}" stroke="#e2e8f0" stroke-width="1.5" />')
        grid_lines.append(f'<text x="{pad_left - 12}" y="{y + 6:.1f}" fill="#64748b" font-size="20" font-weight="700" text-anchor="end">{int(v)}</text>')

    legend_svg = f'''
    <g transform="translate({pad_left + 100}, 8)">
      <rect width="320" height="26" fill="#fef2f2" stroke="#ef4444" stroke-dasharray="5,3" stroke-width="1.5" rx="4" />
      <text x="160" y="18" fill="#dc2626" font-size="16" font-weight="700" text-anchor="middle">Limite Recomendado OMS (15 µg/m³)</text>
    </g>
    '''

    oms_y = pad_top + plot_h - ((15.0 / max_scale) * plot_h)
    oms_line = f'<line x1="{pad_left}" y1="{oms_y:.1f}" x2="{chart_w - pad_right}" y2="{oms_y:.1f}" stroke="#dc2626" stroke-width="2.2" stroke-dasharray="6,4" />'

    n_bars = len(hours_data)
    bar_slot = plot_w / max(1, n_bars)
    bar_width = max(14, bar_slot * 0.75)
    bars_svg = []
    
    sorted_vals = sorted(vals, reverse=True)
    top1 = sorted_vals[0] if len(sorted_vals) > 0 else -1

    for i, d in enumerate(hours_data):
        v = d["val"]
        bh = max(4.0, (v / max_scale) * plot_h)
        bx = pad_left + (i * bar_slot) + ((bar_slot - bar_width) / 2)
        by = pad_top + plot_h - bh
        center_x = bx + (bar_width / 2)

        if v <= 15: bar_color = "#16a34a"
        elif v <= 50: bar_color = "#eab308"
        elif v <= 75: bar_color = "#ea580c"
        elif v <= 125: bar_color = "#dc2626"
        else: bar_color = "#7c3aed"

        bars_svg.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_width:.1f}" height="{bh:.1f}" rx="5" fill="{bar_color}" />')

        if v == top1:
            val_str = f"{v:.1f}".replace(".", ",")
            bars_svg.append(f'<text x="{center_x:.1f}" y="{by - 8:.1f}" fill="#0f172a" font-size="17" font-weight="900" text-anchor="middle">{val_str}</text>')

        h_int = d["hour"]
        if h_int % 2 == 0:
            h_str = f"{h_int:02d}h"
            bars_svg.append(f'<text x="{center_x:.1f}" y="{pad_top + plot_h + 34:.1f}" fill="#1e293b" font-size="20" font-weight="700" text-anchor="middle">{h_str}</text>')

    return f'''
    <svg width="{chart_w}" height="{chart_h}" viewBox="0 0 {chart_w} {chart_h}" xmlns="http://www.w3.org/2000/svg">
      {legend_svg}
      {''.join(grid_lines)}
      {oms_line}
      {''.join(bars_svg)}
    </svg>
    '''


def renderizar_boletim_local(data_str: str, metricas: dict, caminho_saida: str):
    """Renderiza o boletim com fidelidade visual idêntica via Playwright e alpha compositing."""
    from playwright.sync_api import sync_playwright

    canvas_file = preparar_base_canvas_local()
    dt = datetime.strptime(data_str, "%Y-%m-%d").date()
    date_pt = formatar_data_extenso(dt)
    chart_svg = build_svg_chart(metricas["hours_data_chart"])

    term_pct = min(100, max(15, metricas["term_level"]))
    fluid_h = (term_pct / 100.0) * 150
    fluid_y = 175 - fluid_h

    html_content = f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <title>Boletim Santarém</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800;900&display=swap');
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      width: 1792px; height: 2400px; position: relative;
      background: transparent;
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
      color: #0f172a; overflow: hidden; -webkit-font-smoothing: antialiased;
    }}
    .top-date {{ position: absolute; right: 75px; top: 42px; font-size: 38px; font-weight: 700; color: #0f172a; letter-spacing: -0.5px; }}
    .card {{ position: absolute; background: #ffffff; border-radius: 40px; box-shadow: 0 16px 40px rgba(15, 23, 42, 0.08); border: 1px solid rgba(226, 232, 240, 0.9); }}
    .card-hero {{ left: 76px; top: 435px; width: 1640px; height: 625px; padding: 38px 48px; display: flex; flex-direction: column; justify-content: space-between; }}
    .hero-header {{ display: flex; align-items: center; gap: 12px; font-size: 40px; font-weight: 900; color: #0f172a; letter-spacing: -0.5px; }}
    .hero-body {{ display: flex; align-items: center; justify-content: space-between; height: 100%; margin-top: 15px; }}
    .hero-left {{ display: flex; align-items: center; gap: 28px; width: 53%; }}
    .status-content {{ display: flex; flex-direction: column; gap: 14px; }}
    .status-title {{ font-size: 32px; font-weight: 800; color: #0f172a; }}
    .badge-pill {{ display: inline-flex; align-items: center; justify-content: center; padding: 12px 34px; border-radius: 9999px; font-size: 34px; font-weight: 900; letter-spacing: 1px; color: #ffffff; background: {metricas['cor_hex']}; box-shadow: 0 8px 20px rgba(0,0,0,0.12); width: fit-content; }}
    .status-desc {{ font-size: 23px; line-height: 1.45; color: #475569; font-weight: 500; max-width: 650px; }}
    .hero-divider {{ width: 2px; height: 380px; background: #e2e8f0; }}
    .hero-right {{ width: 42%; display: flex; flex-direction: column; justify-content: center; gap: 28px; padding-left: 20px; }}
    .metric-row {{ display: flex; flex-direction: column; gap: 6px; }}
    .metric-label {{ font-size: 26px; font-weight: 700; color: #475569; }}
    .metric-val {{ font-size: 64px; font-weight: 900; color: #0f172a; line-height: 1; letter-spacing: -1.5px; }}
    .metric-val span {{ font-size: 30px; font-weight: 700; color: #64748b; margin-left: 6px; }}
    .metric-sub {{ font-size: 21px; font-weight: 600; color: #64748b; }}
    .card-chart {{ left: 76px; top: 1085px; width: 969px; height: 835px; padding: 32px 38px; display: flex; flex-direction: column; justify-content: space-between; }}
    .chart-title {{ font-size: 32px; font-weight: 900; color: #0f172a; }}
    .chart-sub {{ font-size: 23px; font-weight: 700; color: #64748b; margin-top: 4px; }}
    .chart-footer {{ font-size: 23px; color: #475569; font-weight: 600; background: #f8fafc; padding: 14px 20px; border-radius: 16px; border: 1px solid #e2e8f0; }}
    .card-info {{ left: 1060px; top: 1085px; width: 656px; height: 835px; padding: 36px 36px; display: flex; flex-direction: column; justify-content: space-between; }}
    .info-title {{ font-size: 30px; font-weight: 900; color: #0f172a; }}
    .info-card-box {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 20px; padding: 20px; display: flex; flex-direction: column; gap: 8px; }}
    .alert-header {{ font-size: 24px; font-weight: 900; color: #991b1b; display: flex; align-items: center; gap: 8px; }}
    .alert-desc {{ font-size: 21px; line-height: 1.45; color: #475569; font-weight: 600; margin-top: 6px; }}
    .card-rec {{ left: 76px; top: 1940px; width: 1640px; height: 330px; padding: 28px 48px; display: flex; flex-direction: column; justify-content: space-between; }}
    .rec-title {{ font-size: 30px; font-weight: 900; color: #0f172a; }}
    .rec-grid {{ display: flex; justify-content: space-between; gap: 28px; }}
    .rec-col {{ flex: 1; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 24px; padding: 20px 24px; display: flex; align-items: center; gap: 20px; font-size: 22px; font-weight: 700; color: #1e293b; line-height: 1.35; }}
    .footer-bar {{ position: absolute; left: 76px; bottom: 35px; width: 1640px; text-align: center; font-size: 26px; font-weight: 700; color: #000000; letter-spacing: 0.5px; }}
  </style>
</head>
<body>
  <div class="top-date">{date_pt}</div>
  <div class="card card-hero">
    <div class="hero-header">Santarém (PA) • Campus Tapajós Ufopa (RU)</div>
    <div class="hero-body">
      <div class="hero-left">
        <svg width="76" height="235" viewBox="0 0 76 235" fill="none"><rect x="22" y="10" width="32" height="170" rx="16" fill="#f8fafc" stroke="#94a3b8" stroke-width="4"/><circle cx="38" cy="192" r="30" fill="#f8fafc" stroke="#94a3b8" stroke-width="4"/><circle cx="38" cy="192" r="23" fill="{metricas['cor_hex']}"/><rect x="27" y="{fluid_y:.1f}" width="22" height="{fluid_h + 10:.1f}" rx="11" fill="{metricas['cor_hex']}"/><line x1="30" y1="25" x2="30" y2="150" stroke="#ffffff" stroke-width="3.5" stroke-linecap="round" opacity="0.6"/><circle cx="31" cy="186" r="7" fill="#ffffff" opacity="0.65"/></svg>
        <div class="status-content">
          <div class="status-title">Status da Qualidade do Ar</div>
          <div class="badge-pill">{metricas['status']}</div>
          <div class="status-desc">{metricas['descricao_saude']}</div>
        </div>
      </div>
      <div class="hero-divider"></div>
      <div class="hero-right">
        <div class="metric-row">
          <div class="metric-label">MÉDIA DIÁRIA DE MP2,5</div>
          <div class="metric-val">{metricas['media_mp25']} <span>µg/m³</span></div>
          <div class="metric-sub">{metricas['pct_acima']}% das horas acima da diretriz OMS (15 µg/m³)</div>
        </div>
        <div class="metric-row">
          <div class="metric-label">ÍNDICE DE QUALIDADE DO AR (IQAr)</div>
          <div class="metric-val">{metricas['iqar_medio']} <span>pts</span></div>
          <div class="metric-sub">Faixa diária registrada: {metricas['iqar_min']} a {metricas['iqar_max']} pts</div>
        </div>
      </div>
    </div>
  </div>
  <div class="card card-chart">
    <div>
      <div class="chart-title">Evolução Horária de MP2,5 (24h)</div>
      <div class="chart-sub">Concentração horária de 00h às 23h • Santarém</div>
    </div>
    <div style="display:flex; justify-content:center;">{chart_svg}</div>
    <div class="chart-footer">Horas acima de 15 µg/m³: <strong>{metricas['horas_acima']}h / {metricas['total_horas']}h</strong> ({metricas['pct_acima']}% do período analisado)</div>
  </div>
  <div class="card card-info">
    <div>
      <div class="info-title">Pico e Condições do Dia</div>
    </div>
    <div class="info-card-box">
      <div style="font-size:24px; font-weight:800; color:#dc2626;">PICO CRÍTICO DE FUMAÇA</div>
      <div style="font-size:48px; font-weight:900; color:#0f172a;">{metricas['pico_mp25']} <span style="font-size:26px; color:#64748b;">µg/m³</span></div>
      <div style="font-size:22px; font-weight:700; color:#dc2626;">Registrado às {metricas['pico_hora']}</div>
    </div>
    <div class="info-card-box">
      <div style="font-size:24px; font-weight:800; color:#0284c7;">TEMPERATURA MÁXIMA</div>
      <div style="font-size:48px; font-weight:900; color:#0f172a;">{metricas['temp_max']} <span style="font-size:26px; color:#64748b;">°C</span></div>
      <div style="font-size:22px; font-weight:600; color:#475569;">Umidade mínima: {metricas['min_ur']}%</div>
    </div>
    <div class="info-card-box" style="background:#fef2f2; border-color:#fecaca;">
      <div class="alert-header">ALERTA EMITIDO</div>
      <div class="alert-desc">{metricas['descricao_saude']}</div>
    </div>
  </div>
  <div class="card card-rec">
    <div class="rec-title">Recomendações Oficiais de Saúde</div>
    <div class="rec-grid">
      <div class="rec-col">🏃 {metricas['rec1']}</div>
      <div class="rec-col">💧 {metricas['rec2']}</div>
      <div class="rec-col">🏠 {metricas['rec3']}</div>
    </div>
  </div>
  <div class="footer-bar">Fonte: Monitoramento Automático / Ministério do Meio Ambiente (MMA)</div>
</body>
</html>'''

    chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    launch_kwargs = {"executable_path": chrome_path} if os.path.exists(chrome_path) else {}
    overlay_tmp = os.path.join(BASE_DIR, "overlay_temp.png")

    with sync_playwright() as p:
        browser = p.chromium.launch(**launch_kwargs)
        page = browser.new_page(viewport={"width": 1792, "height": 2400})
        page.set_content(html_content)
        page.wait_for_load_state("networkidle")
        page.screenshot(path=overlay_tmp, omit_background=True)
        page.close()
        browser.close()

    # Alpha composite: sobrepõe o conteúdo na base_canvas_clean (preservando céu e árvores originais)
    base_img = Image.open(canvas_file).convert("RGBA")
    overlay_img = Image.open(overlay_tmp).convert("RGBA")
    final_img = Image.alpha_composite(base_img, overlay_img).convert("RGB")
    final_img.save(caminho_saida, format="PNG")

    if os.path.exists(overlay_tmp):
        try:
            os.remove(overlay_tmp)
        except Exception:
            pass


def renderizar_consolidado_local(df_mes: pd.DataFrame, ultimo_dia_processado: str, caminho_saida: str):
    """Gera o boletim consolidado do mês acumulado (01 a DD de Novembro de 2026) preservando o fundo original."""
    from playwright.sync_api import sync_playwright

    canvas_file = preparar_base_canvas_local()
    dt_final = datetime.strptime(ultimo_dia_processado, "%Y-%m-%d").date()
    dia_final_num = dt_final.day

    df_acumulado = df_mes[df_mes["Data_ISO"] <= ultimo_dia_processado]
    valid_mp = df_acumulado[(df_acumulado["MP25_ugm3"].notna()) & (df_acumulado["MP25_ugm3"] >= 0) & (df_acumulado["MP25_ugm3"] < 1000)]
    valid_temp = df_acumulado[(df_acumulado["Temperatura_C"].notna()) & (df_acumulado["Temperatura_C"] >= 0) & (df_acumulado["Temperatura_C"] < 60)]
    valid_iqar = df_acumulado[(df_acumulado["IQAr"].notna()) & (df_acumulado["IQAr"] >= 0) & (df_acumulado["IQAr"] < 1000)]

    media_geral_mp = float(valid_mp["MP25_ugm3"].mean()) if not valid_mp.empty else 0.0
    temp_max_geral = float(valid_temp["Temperatura_C"].max()) if not valid_temp.empty else 0.0
    iqar_medio_geral = int(round(valid_iqar["IQAr"].mean())) if not valid_iqar.empty else 0

    if iqar_medio_geral <= 40:
        status_geral = "BOA"
        cor_hex = "#16a34a"
    elif iqar_medio_geral <= 80:
        status_geral = "MODERADA"
        cor_hex = "#f59e0b"
    else:
        status_geral = "RUIM"
        cor_hex = "#dc2626"

    # Médias diárias
    daily_chart_data = []
    for d in range(1, dia_final_num + 1):
        d_str = f"2026-11-{d:02d}"
        sub_d = valid_mp[valid_mp["Data_ISO"] == d_str]
        m_val = float(sub_d["MP25_ugm3"].mean()) if not sub_d.empty else 0.0
        daily_chart_data.append({"hour": d, "val": m_val})

    chart_svg = build_svg_chart(daily_chart_data)

    agrupado_dia = valid_mp.groupby("Data_ISO")["MP25_ugm3"].mean()
    dia_critico = agrupado_dia.idxmax() if not agrupado_dia.empty else "N/D"
    val_critico = agrupado_dia.max() if not agrupado_dia.empty else 0.0

    date_pt = f"01 a {dia_final_num:02d} de Novembro de 2026"
    media_geral_mp_str = f"{media_geral_mp:.1f}".replace(".", ",")
    val_critico_str = f"{val_critico:.1f}".replace(".", ",")
    temp_max_geral_str = f"{temp_max_geral:.1f}".replace(".", ",")

    html_content = f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <title>Boletim Consolidado Santarém</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800;900&display=swap');
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      width: 1792px; height: 2400px; position: relative;
      background: transparent;
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
      color: #0f172a; overflow: hidden; -webkit-font-smoothing: antialiased;
    }}
    .top-date {{ position: absolute; right: 75px; top: 42px; font-size: 38px; font-weight: 700; color: #0f172a; }}
    .card {{ position: absolute; background: #ffffff; border-radius: 40px; box-shadow: 0 16px 40px rgba(15, 23, 42, 0.08); border: 1px solid rgba(226, 232, 240, 0.9); }}
    .card-hero {{ left: 76px; top: 435px; width: 1640px; height: 625px; padding: 38px 48px; display: flex; flex-direction: column; justify-content: space-between; }}
    .hero-header {{ font-size: 40px; font-weight: 900; color: #0f172a; }}
    .hero-body {{ display: flex; align-items: center; justify-content: space-between; height: 100%; margin-top: 15px; }}
    .hero-left {{ display: flex; align-items: center; gap: 28px; width: 53%; }}
    .status-content {{ display: flex; flex-direction: column; gap: 14px; }}
    .status-title {{ font-size: 32px; font-weight: 800; color: #0f172a; }}
    .badge-pill {{ display: inline-flex; align-items: center; justify-content: center; padding: 12px 34px; border-radius: 9999px; font-size: 34px; font-weight: 900; color: #ffffff; background: {cor_hex}; }}
    .status-desc {{ font-size: 23px; line-height: 1.45; color: #475569; font-weight: 500; }}
    .hero-divider {{ width: 2px; height: 380px; background: #e2e8f0; }}
    .hero-right {{ width: 42%; display: flex; flex-direction: column; justify-content: center; gap: 28px; padding-left: 20px; }}
    .metric-row {{ display: flex; flex-direction: column; gap: 6px; }}
    .metric-label {{ font-size: 26px; font-weight: 700; color: #475569; }}
    .metric-val {{ font-size: 64px; font-weight: 900; color: #0f172a; line-height: 1; }}
    .metric-val span {{ font-size: 30px; font-weight: 700; color: #64748b; margin-left: 6px; }}
    .metric-sub {{ font-size: 21px; font-weight: 600; color: #64748b; }}
    .card-chart {{ left: 76px; top: 1085px; width: 969px; height: 835px; padding: 32px 38px; display: flex; flex-direction: column; justify-content: space-between; }}
    .chart-title {{ font-size: 32px; font-weight: 900; color: #0f172a; }}
    .chart-sub {{ font-size: 23px; font-weight: 700; color: #64748b; }}
    .card-info {{ left: 1060px; top: 1085px; width: 656px; height: 835px; padding: 36px 36px; display: flex; flex-direction: column; justify-content: space-between; }}
    .info-title {{ font-size: 30px; font-weight: 900; color: #0f172a; }}
    .info-card-box {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 20px; padding: 20px; }}
    .card-rec {{ left: 76px; top: 1940px; width: 1640px; height: 330px; padding: 28px 48px; display: flex; flex-direction: column; justify-content: space-between; }}
    .rec-title {{ font-size: 30px; font-weight: 900; color: #0f172a; }}
    .rec-grid {{ display: flex; justify-content: space-between; gap: 28px; }}
    .rec-col {{ flex: 1; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 24px; padding: 20px 24px; font-size: 22px; font-weight: 700; color: #1e293b; }}
    .footer-bar {{ position: absolute; left: 76px; bottom: 35px; width: 1640px; text-align: center; font-size: 26px; font-weight: 700; color: #000000; }}
  </style>
</head>
<body>
  <div class="top-date">{date_pt}</div>
  <div class="card card-hero">
    <div class="hero-header">BOLETIM MENSAL CONSOLIDADO • SANTARÉM (PA)</div>
    <div class="hero-body">
      <div class="hero-left">
        <div class="status-content">
          <div class="status-title">Status Acumulado do Mês</div>
          <div class="badge-pill">{status_geral}</div>
          <div class="status-desc">Consolidação de {dia_final_num} dias monitorados na estação Campus Tapajós Ufopa (RU) durante Novembro de 2026.</div>
        </div>
      </div>
      <div class="hero-divider"></div>
      <div class="hero-right">
        <div class="metric-row">
          <div class="metric-label">MÉDIA ACUMULADA DE MP2,5</div>
          <div class="metric-val">{media_geral_mp_str} <span>µg/m³</span></div>
          <div class="metric-sub">Série histórica de {dia_final_num} dias analisados</div>
        </div>
        <div class="metric-row">
          <div class="metric-label">IQAr MÉDIO ACUMULADO</div>
          <div class="metric-val">{iqar_medio_geral} <span>pts</span></div>
          <div class="metric-sub">Classificação geral CONAMA no período</div>
        </div>
      </div>
    </div>
  </div>
  <div class="card card-chart">
    <div>
      <div class="chart-title">Série Diária de MP2,5 no Mês</div>
      <div class="chart-sub">Médias diárias de 01 a {dia_final_num:02d} de Novembro de 2026</div>
    </div>
    <div style="display:flex; justify-content:center;">{chart_svg}</div>
    <div style="font-size:22px; color:#64748b; font-weight:600;">Linha vermelha tracejada: Limite Recomendado da OMS (15 µg/m³)</div>
  </div>
  <div class="card card-info">
    <div>
      <div class="info-title">Destaques do Mês</div>
    </div>
    <div class="info-card-box">
      <div style="font-size:22px; font-weight:800; color:#dc2626;">DIA MAIS CRÍTICO</div>
      <div style="font-size:42px; font-weight:900; color:#0f172a;">{val_critico_str} <span style="font-size:24px; color:#64748b;">µg/m³</span></div>
      <div style="font-size:20px; font-weight:700; color:#dc2626;">Registrado em {dia_critico}</div>
    </div>
    <div class="info-card-box">
      <div style="font-size:22px; font-weight:800; color:#0284c7;">TEMPERATURA MÁXIMA</div>
      <div style="font-size:42px; font-weight:900; color:#0f172a;">{temp_max_geral_str} <span style="font-size:24px; color:#64748b;">°C</span></div>
      <div style="font-size:20px; font-weight:600; color:#475569;">Pico térmico registrado em Santarém</div>
    </div>
  </div>
  <div class="card card-rec">
    <div class="rec-title">Ações e Monitoramento Contínuo</div>
    <div class="rec-grid">
      <div class="rec-col">🌱 Monitoramento 24h contínuo das emissões de queimadas</div>
      <div class="rec-col">🩺 Protocolos preventivos para unidades de saúde em Santarém</div>
      <div class="rec-col">📡 Integração com a rede nacional FioAres / MMA</div>
    </div>
  </div>
  <div class="footer-bar">Fonte: Monitoramento Automático / Ministério do Meio Ambiente (MMA)</div>
</body>
</html>'''

    chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    launch_kwargs = {"executable_path": chrome_path} if os.path.exists(chrome_path) else {}
    overlay_tmp = os.path.join(BASE_DIR, "overlay_temp.png")

    with sync_playwright() as p:
        browser = p.chromium.launch(**launch_kwargs)
        page = browser.new_page(viewport={"width": 1792, "height": 2400})
        page.set_content(html_content)
        page.wait_for_load_state("networkidle")
        page.screenshot(path=overlay_tmp, omit_background=True)
        page.close()
        browser.close()

    base_img = Image.open(canvas_file).convert("RGBA")
    overlay_img = Image.open(overlay_tmp).convert("RGBA")
    final_img = Image.alpha_composite(base_img, overlay_img).convert("RGB")
    final_img.save(caminho_saida, format="PNG")

    if os.path.exists(overlay_tmp):
        try:
            os.remove(overlay_tmp)
        except Exception:
            pass



def processar_dia(client, data_str: str, metricas: dict, ref_image: Image.Image, modo_forcar: str = "auto") -> str:
    """
    Processa um dia: tenta a API de imagem do Gemini e faz fallback transparente para Playwright se necessário.
    """
    dt = datetime.strptime(data_str, "%Y-%m-%d").date()
    data_extenso = formatar_data_extenso(dt)
    caminho_saida = os.path.join(OUTPUT_DIR, f"boletim_{data_str}.png")

    if modo_forcar != "local" and client is not None:
        prompt = f"""
Você é um gerador de infográficos e boletins ambientais oficiais de alta resolução.
Use a imagem de referência fornecida como modelo absoluto de layout, ilustrações, proporções (3:4), tipografia, paleta e estrutura visual.

Gere um novo boletim oficial com altíssima fidelidade ao modelo de referência para o dia {data_extenso} exclusivamente para Santarém (PA), atualizando apenas a data, status, valores numéricos e barras do gráfico:

ELEMENTOS OBRIGATÓRIOS:
1. LOCALIZAÇÃO E CABEÇALHO:
   - Local: Santarém (PA)
   - Estação: Campus Tapajós Ufopa (RU)
   - Data no topo direito: {data_extenso}

2. CARD 1 (DESTAQUE / STATUS GERAL):
   - Status Geral: {metricas['status']} (em destaque na cor {metricas['cor_nome']} - {metricas['cor_hex']})
   - IQAr Médio: {metricas['iqar_medio']} pts (Mínimo: {metricas['iqar_min']} pts | Máximo: {metricas['iqar_max']} pts)
   - Média Diária de MP2,5: {metricas['media_mp25']} µg/m³
   - Alerta / Impacto na Saúde: {metricas['descricao_saude']}

3. CARD 2A (GRÁFICO HORÁRIO DE MP2,5 - 00h às 23h):
   - 24 barras verticais proporcionais aos seguintes valores horários exatos:
     {metricas['valores_horarios_formatados']}
   - Linha horizontal tracejada de referência do Limite OMS em 15 µg/m³.
   - Destaque a barra do horário de pico ({metricas['pico_hora']}) com valor {metricas['pico_mp25']} µg/m³.

4. CARD 2B (MÉTRICAS DETALHADAS):
   - Horário de Pico: {metricas['pico_mp25']} µg/m³ às {metricas['pico_hora']}
   - Horas Acima da OMS (15 µg/m³): {metricas['horas_acima']} horas ({metricas['pct_acima']}%)
   - Temperatura Máxima: {metricas['temp_max']} °C

5. CARD 3 (RECOMENDAÇÕES DE SAÚDE):
   - 1. {metricas['rec1']}
   - 2. {metricas['rec2']}
   - 3. {metricas['rec3']}

6. RODAPÉ INSTITUCIONAL (TEXTO EXATO):
   - 'Fonte: Monitoramento Automático / Ministério do Meio Ambiente (MMA)'

Mantenha a ilustração artística de fundo do céu e floresta amazônica de Santarém, a geometria dos cartões brancos com cantos arredondados e a nitidez absoluta dos textos.
"""
        print(f"[GEMINI] Solicitando geração de imagem para {data_str} via Gemini API...")
        try:
            img_resultado = gerar_imagem_com_gemini(client, ref_image, prompt)
            img_resultado.save(caminho_saida, format="PNG")
            sincronizar_com_drive(caminho_saida)
            print(f"[OK] Boletim gerado via Gemini API e salvo: {caminho_saida}")
            return caminho_saida
        except Exception as e:
            err_msg = str(e)
            if "RESOURCE_EXHAUSTED" in err_msg or "429" in err_msg:
                print(f"[AVISO] Cota do Gemini Free Tier esgotada (RESOURCE_EXHAUSTED / 429).")
                print(f"[FALLBACK] Ativando renderização de alta fidelidade visual local para Santarém...")
            else:
                print(f"[AVISO] Falha na API Gemini ({err_msg[:120]}...). Alternando para renderização local...")

    # Fallback local
    print(f"[LOCAL] Renderizando boletim de {data_str} ({data_extenso})...")
    renderizar_boletim_local(data_str, metricas, caminho_saida)
    sincronizar_com_drive(caminho_saida)
    print(f"[OK] Boletim salvo: {caminho_saida}")
    return caminho_saida


def processar_consolidado_mensal(client, df_mes: pd.DataFrame, ref_image: Image.Image, ultimo_dia_processado: str, modo_forcar: str = "auto") -> str:
    """Gera o boletim consolidado do mês acumulado."""
    caminho_consolidado = os.path.join(OUTPUT_DIR, "boletim_consolidado_novembro_2026.png")

    if modo_forcar != "local" and client is not None:
        try:
            dt_final = datetime.strptime(ultimo_dia_processado, "%Y-%m-%d").date()
            dia_final_num = dt_final.day
            df_acumulado = df_mes[df_mes["Data_ISO"] <= ultimo_dia_processado]
            valid_mp = df_acumulado[(df_acumulado["MP25_ugm3"].notna()) & (df_acumulado["MP25_ugm3"] >= 0) & (df_acumulado["MP25_ugm3"] < 1000)]
            media_geral_mp = float(valid_mp["MP25_ugm3"].mean()) if not valid_mp.empty else 0.0

            prompt_consolidado = f"""
Gere o BOLETIM MENSAL CONSOLIDADO DE QUALIDADE DO AR para Santarém (PA) referente ao período acumulado de 01 a {dia_final_num:02d} de Novembro de 2026.
Média Acumulada de MP2,5: {media_geral_mp:.1f} µg/m³.
Mantenha exatamente o mesmo layout, fontes, ilustração e rodapé 'Fonte: Monitoramento Automático / Ministério do Meio Ambiente (MMA)'.
"""
            print(f"[GEMINI] Solicitando consolidado mensal via Gemini API...")
            img_consolidado = gerar_imagem_com_gemini(client, ref_image, prompt_consolidado)
            img_consolidado.save(caminho_consolidado, format="PNG")
            sincronizar_com_drive(caminho_consolidado)
            print(f"[OK] Boletim consolidado salvo em: {caminho_consolidado}")
            return caminho_consolidado
        except Exception:
            pass

    print(f"[LOCAL] Renderizando boletim consolidado de Novembro de 2026...")
    renderizar_consolidado_local(df_mes, ultimo_dia_processado, caminho_consolidado)
    sincronizar_com_drive(caminho_consolidado)
    print(f"[OK] Boletim consolidado salvo em: {caminho_consolidado}")
    return caminho_consolidado


def parse_args():
    parser = argparse.ArgumentParser(description="Automação do Boletim de Qualidade do Ar com Gemini - Santarém (Novembro/2026)")
    parser.add_argument("dias", nargs="*", help="Dias específicos para processar (ex: 2026-11-17 2026-11-18)")
    parser.add_argument("--inicio", type=str, default=DATA_INICIO_EXECUCAO_ENV, help="Data inicial de corte (padrão: 2026-11-17)")
    parser.add_argument("--todos", action="store_true", help="Processa todos os dias de novembro (a partir de 2026-11-01)")
    parser.add_argument("--modo", choices=["auto", "local", "gemini"], default="auto", help="Modo de geração (padrão: auto)")
    return parser.parse_args()


def main():
    args = parse_args()

    print("=" * 70)
    print("  AUTOMAÇÃO DO BOLETIM DE QUALIDADE DO AR - SANTARÉM (PA)")
    print("  Exclusivo para Novembro de 2026 (2026-11-01 a 2026-11-30)")
    print("=" * 70)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    todos_dias_novembro = [f"2026-11-{d:02d}" for d in range(1, 31)]
    todos_gerados = all(
        os.path.exists(os.path.join(OUTPUT_DIR, f"boletim_{dia}.png"))
        for dia in todos_dias_novembro
    )

    if todos_gerados:
        print("\nNovembro de 2026 concluído!")
        return

    hoje = datetime.now().date()
    ontem = hoje - timedelta(days=1)
    data_limite_ontem = min(ontem, DATA_FIM_NOVEMBRO)

    if data_limite_ontem < DATA_INICIO_NOVEMBRO:
        print(f"[INFO] Hoje ({hoje.strftime('%d/%m/%Y')}) ainda é anterior a Novembro de 2026.")
        print("Nenhum dia fechado de novembro para processar.")
        return

    if args.todos:
        data_inicio = DATA_INICIO_NOVEMBRO
    elif args.inicio:
        try:
            data_inicio = datetime.strptime(args.inicio, "%Y-%m-%d").date()
        except ValueError:
            data_inicio = DATA_INICIO_NOVEMBRO
    else:
        data_inicio = DATA_INICIO_NOVEMBRO

    if args.dias:
        dias_elegiveis = [d for d in args.dias if d.startswith("2026-11-")]
    else:
        dias_elegiveis = []
        d_atual = data_inicio
        while d_atual <= data_limite_ontem:
            dias_elegiveis.append(d_atual.strftime("%Y-%m-%d"))
            d_atual += timedelta(days=1)

    dias_pendentes = [
        d for d in dias_elegiveis
        if not os.path.exists(os.path.join(OUTPUT_DIR, f"boletim_{d}.png"))
    ]

    if not dias_pendentes:
        print(f"[INFO] Todos os dias fechados até ontem ({data_limite_ontem.strftime('%d/%m/%Y')}) já foram gerados!")
        if all(os.path.exists(os.path.join(OUTPUT_DIR, f"boletim_{dia}.png")) for dia in todos_dias_novembro):
            print("Novembro de 2026 concluído!")
        return

    print(f"[INFO] Dias fechados pendentes de geração em Santarém ({len(dias_pendentes)} dia(s)):")
    for d in dias_pendentes:
        print(f"  - {d}")

    # Cliente Gemini
    client = None
    if GEMINI_API_KEY and GEMINI_API_KEY != "sua_chave_aqui" and args.modo != "local":
        try:
            from google import genai
            client = genai.Client(api_key=GEMINI_API_KEY)
        except Exception as e:
            print(f"[AVISO] Não foi possível inicializar google-genai: {e}")
            client = None

    if not os.path.exists(MODELO_REF_PATH):
        fallback_jpeg = os.path.join(BASE_DIR, "BOLETIM DIARIO.jpeg")
        if os.path.exists(fallback_jpeg):
            im = Image.open(fallback_jpeg)
            im.save(MODELO_REF_PATH, "PNG")
        else:
            raise FileNotFoundError(f"Arquivo de referência '{MODELO_REF_PATH}' não encontrado.")

    ref_image = Image.open(MODELO_REF_PATH)
    df = carregar_dados_estacao()

    dias_processados_com_sucesso = []
    for dia_str in dias_pendentes:
        sub_dia = df[df["Data_ISO"] == dia_str]
        if sub_dia.empty:
            print(f"[AVISO] Não há registros na base para o dia {dia_str}. Pulando...")
            continue

        try:
            metricas = calcular_metricas_dia(sub_dia, df_historico=df)
            processar_dia(client, dia_str, metricas, ref_image, modo_forcar=args.modo)
            dias_processados_com_sucesso.append(dia_str)
        except Exception as err:
            print(f"[ERRO] Falha ao processar {dia_str}: {err}")

    if dias_processados_com_sucesso:
        ultimo_dia = dias_processados_com_sucesso[-1]
        try:
            processar_consolidado_mensal(client, df, ref_image, ultimo_dia, modo_forcar=args.modo)
        except Exception as err:
            print(f"[ERRO] Falha ao gerar consolidado mensal: {err}")

    # Limpeza de canvas temporário
    canvas_temp = os.path.join(BASE_DIR, "base_canvas_clean.png")
    if os.path.exists(canvas_temp):
        try:
            os.remove(canvas_temp)
        except Exception:
            pass

    if all(os.path.exists(os.path.join(OUTPUT_DIR, f"boletim_{dia}.png")) for dia in todos_dias_novembro):
        print("\nNovembro de 2026 concluído!")
    else:
        print(f"\n[SUCESSO] Processamento de {len(dias_processados_com_sucesso)} dia(s) concluído com sucesso.")


if __name__ == "__main__":
    main()
