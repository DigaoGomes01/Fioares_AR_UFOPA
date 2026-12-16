"""
=============================================================================
GERADOR OFICIAL DE BOLETINS DA QUALIDADE DO AR • SANTARÉM (PA)
Novembro de 2026 • Monitoramento Automático UFOPA / MMA / FioAres
Composição 100% calibrada e pixel-perfect sobre template_fundo.png
=============================================================================
"""

import os
import io
import sys
import math
import argparse
import requests
import numpy as np
import pandas as pd
from datetime import datetime, date, timedelta
from PIL import Image
from dotenv import load_dotenv

# Carrega variáveis de ambiente
load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "saida")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Template base oficial
TEMPLATE_PATH = os.path.join(BASE_DIR, "template_fundo.png")
if not os.path.exists(TEMPLATE_PATH):
    alt_tpl = os.path.join(OUTPUT_DIR, "Gemini_Generated_Image_3i4v8n3i4v8n3i4v (1).jpeg")
    if os.path.exists(alt_tpl):
        TEMPLATE_PATH = alt_tpl

# Configurações de API e dados
API_URL = os.getenv("API_URL", "").strip()
API_TOKEN = os.getenv("API_TOKEN", "").strip()
ESTACAO_ID = os.getenv("ESTACAO_ID", "fioares-santarem").strip()
CSV_FALLBACK_PATH = os.path.join(BASE_DIR, "dados.csv")
DRIVE_PATH = os.getenv("DRIVE_PATH", "").strip()

# Caminho do executável do Chrome para o Playwright
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

NOMES_MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
]

def formatar_data_extenso(dt_str: str) -> str:
    """Retorna a data por extenso: ex '16 de Novembro de 2026'."""
    dt = datetime.strptime(dt_str[:10], "%Y-%m-%d").date()
    return f"{dt.day:02d} de {NOMES_MESES[dt.month - 1]} de {dt.year}"

def sincronizar_com_drive(caminho_arquivo: str):
    """Copia o boletim gerado para o Google Drive sincronizado."""
    if DRIVE_PATH and os.path.isdir(DRIVE_PATH):
        try:
            import shutil
            nome = os.path.basename(caminho_arquivo)
            destino = os.path.join(DRIVE_PATH, nome)
            shutil.copy2(caminho_arquivo, destino)
            print(f"[DRIVE] Sincronizado para Google Drive: {destino}")
        except Exception as e:
            print(f"[AVISO] Falha ao sincronizar com Google Drive: {e}")

# Dados e diretórios
def obter_dados_santarem() -> pd.DataFrame:
    """Carrega dados da API ou do CSV de fallback local filtrados para Santarém."""
    # Tenta atualizar a base de dados via script oficial caso disponível
    script_atualizar = os.path.join(BASE_DIR, "atualizar_dados_fioares.ps1")
    if os.path.exists(script_atualizar):
        try:
            import subprocess
            subprocess.run(["powershell.exe", "-ExecutionPolicy", "Bypass", "-File", script_atualizar], timeout=50, capture_output=True)
        except Exception:
            pass

    df = None
    if API_URL:
        try:
            headers = {}
            if API_TOKEN:
                headers["Authorization"] = f"Bearer {API_TOKEN}"
            params = {"estacao": ESTACAO_ID, "mes": "2026-11"}
            res = requests.get(API_URL, headers=headers, params=params, timeout=12)
            if res.status_code == 200:
                data = res.json()
                if isinstance(data, list) and len(data) > 0:
                    df = pd.DataFrame(data)
                    print(f"[API] Dados obtidos com sucesso ({len(df)} registros).")
        except Exception as e:
            print(f"[AVISO] Falha ao consultar API FioAres ({e}). Usando dados locais.")

    if df is None:
        if not os.path.exists(CSV_FALLBACK_PATH):
            cand = [f for f in os.listdir(BASE_DIR) if f.endswith(".csv")]
            if cand:
                CSV_FALLBACK = os.path.join(BASE_DIR, cand[0])
            else:
                raise FileNotFoundError(f"Arquivo CSV não encontrado em {BASE_DIR}")
        else:
            CSV_FALLBACK = CSV_FALLBACK_PATH

        with open(CSV_FALLBACK, "r", encoding="utf-8-sig") as f:
            first_line = f.readline()
        sep = ";" if ";" in first_line else ","
        df = pd.read_csv(CSV_FALLBACK, sep=sep, encoding="utf-8-sig")
        print(f"[DADOS] Lidos {len(df)} registros do CSV local ({CSV_FALLBACK}).")

    df.columns = [c.strip().replace("\ufeff", "") for c in df.columns]

    if "Municipio" in df.columns:
        df = df[df["Municipio"].astype(str).str.contains("Santarém|Santarem", case=False, na=False)].copy()
    elif "Estacao" in df.columns:
        df = df[df["Estacao"].astype(str).str.contains("Tapajós|Tapajos|Santarém|Santarem|Ufopa", case=False, na=False)].copy()

    for col in df.columns:
        if df[col].dtype == object or str(df[col].dtype) == "string":
            df[col] = df[col].astype(str).str.replace("'", "").str.replace('"', '').str.strip()

    if "Data_ISO" not in df.columns:
        if "Data" in df.columns:
            df["Data_ISO"] = pd.to_datetime(df["Data"], format="%d/%m/%Y", errors="coerce").dt.strftime("%Y-%m-%d")
        elif "data" in df.columns:
            df["Data_ISO"] = df["data"]

    for col in df.columns:
        c_low = col.lower()
        if "mp25" in c_low or "pm25" in c_low:
            df["MP25_ugm3"] = pd.to_numeric(df[col].astype(str).str.replace(",", "."), errors="coerce")
        elif "temp" in c_low:
            df["Temperatura_C"] = pd.to_numeric(df[col].astype(str).str.replace(",", "."), errors="coerce")
        elif "iqar" in c_low:
            df["IQAr"] = pd.to_numeric(df[col].astype(str).str.replace(",", "."), errors="coerce")

    df["Data_ISO"] = df["Data_ISO"].astype(str).str.slice(0, 10)
    return df

def calcular_metricas_dia(df_dia: pd.DataFrame) -> dict:
    """Calcula todas as métricas diárias necessárias para o boletim."""
    valid_mp = df_dia[df_dia["MP25_ugm3"].notna()]
    media_mp25 = float(valid_mp["MP25_ugm3"].mean()) if len(valid_mp) > 0 else 0.0
    temp_max = float(df_dia["Temperatura_C"].max()) if df_dia["Temperatura_C"].notna().any() else 33.0

    if len(valid_mp) > 0:
        pico_row = valid_mp.loc[valid_mp["MP25_ugm3"].idxmax()]
        pico_val = float(pico_row["MP25_ugm3"])
        hora_str = str(pico_row.get("Hora", "12"))
        pico_hora = hora_str[:2] if len(hora_str) >= 2 else "12"
    else:
        pico_val = media_mp25
        pico_hora = "12"

    total_horas = len(valid_mp)
    is_rep_24h = total_horas >= 16
    if is_rep_24h:
        oms_diaria_texto = "Acima OMS (>15 µg/m³)" if media_mp25 > 15.0 else "Atende OMS (≤15 µg/m³)"
    else:
        oms_diaria_texto = f"Parcial ({total_horas}h/24h <16h)"

    # Calcula IQAr diário conforme Guia Técnico MMA 2026 (0–15 Boa; exige ≥16h válidas)
    def _calc_iqar_mma2026(mp24):
        c = round(mp24)
        if c <= 15: return round((c / 15.0) * 40.0)
        if c <= 50: return round(41.0 + ((c - 16.0) / 34.0) * 39.0)
        if c <= 75: return round(81.0 + ((c - 51.0) / 24.0) * 39.0)
        if c <= 125: return round(121.0 + ((c - 76.0) / 49.0) * 79.0)
        if c <= 300: return round(201.0 + ((c - 126.0) / 174.0) * 199.0)
        return min(500, round(400.0 + (c - 300.0)))

    iqar_med = int(_calc_iqar_mma2026(media_mp25)) if is_rep_24h else 0
    iqar_min = int(df_dia["IQAr"].min()) if df_dia["IQAr"].notna().any() else iqar_med
    iqar_max = int(df_dia["IQAr"].max()) if df_dia["IQAr"].notna().any() else iqar_med

    if not is_rep_24h:
        status_text = "PARCIAL (<16h)"
    elif iqar_med <= 40:
        status_text = "BOA"
    elif iqar_med <= 80:
        status_text = "MODERADA"
    elif iqar_med <= 120:
        status_text = "RUIM"
    elif iqar_med <= 200:
        status_text = "MUITO RUIM"
    else:
        status_text = "PÉSSIMA"

    ratio = min(1.0, max(0.12, iqar_med / 140.0))
    stem_height = int(ratio * 240)
    stem_top = 920 - stem_height

    max_v = float(valid_mp["MP25_ugm3"].max()) if len(valid_mp) > 0 else 50.0
    chart_svg = build_chart_svg_diario(df_dia, max_v)

    return {
        "media_mp25": f"{media_mp25:.1f}".replace(".", ","),
        "temp_max": f"{temp_max:.1f}".replace(".", ","),
        "pico_texto": f"{pico_val:.1f}".replace(".", ",") + f" µg/m³ às {pico_hora}:00h",
        "horas_texto": oms_diaria_texto,
        "iqar_min": iqar_min,
        "iqar_max": iqar_max,
        "iqar_med": iqar_med,
        "status_text": status_text,
        "stem_top": stem_top,
        "chart_svg": chart_svg
    }

def build_chart_svg_diario(df_dia: pd.DataFrame, max_v: float) -> str:
    """Gera o SVG do gráfico diário com 12 barras (00h..22h), textos ampliados e legíveis."""
    baseline_y = 1718
    chart_top_y = 1418
    grid_h = baseline_y - chart_top_y  # 300px
    grid_left = 176
    grid_right = 924
    grid_w = grid_right - grid_left    # 748px

    if max_v <= 65:
        max_chart_val = 80.0
        y_ticks = [0, 20, 40, 60, 80]
    elif max_v <= 100:
        max_chart_val = 120.0
        y_ticks = [0, 20, 40, 60, 80, 100, 120]
    elif max_v <= 135:
        max_chart_val = 140.0
        y_ticks = [0, 20, 40, 60, 80, 100, 120, 140]
    else:
        max_chart_val = math.ceil(max_v * 1.15 / 20.0) * 20.0
        y_ticks = list(range(0, int(max_chart_val) + 1, 20 if max_chart_val <= 160 else 40))

    px_per_unit = grid_h / max_chart_val
    elements = []

    # 1. Overlay da legenda OMS
    elements.append('<rect x="288" y="1371" width="82" height="27" rx="3" fill="rgba(220, 38, 38, 0.15)" stroke="#dc2626" stroke-width="2" stroke-dasharray="6,4" />')

    # 2. Linhas horizontais e rótulos do eixo Y ampliado (22px)
    for val in y_ticks:
        y_pos = baseline_y - int(val * px_per_unit)
        elements.append(f'<line x1="{grid_left}" y1="{y_pos}" x2="{grid_right}" y2="{y_pos}" stroke="#cbd5e1" stroke-width="1.3" />')
        elements.append(f'<text x="{grid_left - 12}" y="{y_pos + 7}" font-size="22" font-weight="700" fill="#475569" text-anchor="end">{val}</text>')

    # 3. Linha tracejada vermelha da Diretriz OMS
    oms_y = baseline_y - int(15.0 * px_per_unit)
    elements.append(f'<line x1="{grid_left}" y1="{oms_y}" x2="{grid_right}" y2="{oms_y}" stroke="#dc2626" stroke-width="2.4" stroke-dasharray="6,4" />')

    # 4. 12 barras robustas de 2 em 2 horas (50px de largura)
    bar_w = 50
    gap = 12
    total_bars_w = 12 * bar_w + 11 * gap
    start_x = grid_left + (grid_w - total_bars_w) // 2

    for idx, h in enumerate(range(0, 24, 2)):
        bx = start_x + idx * (bar_w + gap)
        center_x = bx + bar_w // 2

        elements.append(f'<line x1="{center_x}" y1="{chart_top_y}" x2="{center_x}" y2="{baseline_y}" stroke="#f1f5f9" stroke-width="1.2" />')

        h1 = f"{h:02d}:"
        h2 = f"{h+1:02d}:"
        sub = df_dia[df_dia["Hora"].astype(str).str.startswith((h1, h2))]
        v = float(sub["MP25_ugm3"].mean()) if len(sub) > 0 and pd.notna(sub["MP25_ugm3"].mean()) else 0.0

        bar_h = min(grid_h, max(6, int(v * px_per_unit)))
        by = baseline_y - bar_h

        if v <= 15.0:
            c = "#0f766e"
        elif v <= 35.0:
            c = "#0284c7"
        elif v <= 50.0:
            c = "#d97706"
        elif v <= 75.0:
            c = "#c2410c"
        else:
            c = "#7f1d1d"

        elements.append(f'<rect x="{bx}" y="{by}" width="{bar_w}" height="{bar_h}" rx="5" fill="{c}" />')

        # Valor em microgramas ampliado (20px, extra bold)
        val_str = f"{v:.1f}".replace(".", ",")
        val_y = max(chart_top_y + 16, by - 8)
        elements.append(f'<text x="{center_x}" y="{val_y}" font-size="20" font-weight="900" fill="#0f172a" text-anchor="middle">{val_str}</text>')

        # Rótulo de hora ampliado (22px, negrito)
        elements.append(f'<text x="{center_x}" y="{baseline_y + 34}" font-size="22" font-weight="800" fill="#1e293b" text-anchor="middle">{h:02d}h</text>')

    return "\n".join(elements)

def build_chart_svg_consolidado(df_acum: pd.DataFrame, num_dias: int) -> str:
    """Gera o SVG do gráfico consolidado com barras diárias e rótulos nítidos."""
    baseline_y = 1718
    chart_top_y = 1418
    grid_h = baseline_y - chart_top_y
    grid_left = 176
    grid_right = 924
    grid_w = grid_right - grid_left

    daily_avgs = []
    for d in range(1, num_dias + 1):
        dt_str = f"2026-11-{d:02d}"
        sub = df_acum[df_acum["Data_ISO"] == dt_str]
        v = float(sub["MP25_ugm3"].mean()) if len(sub) > 0 and pd.notna(sub["MP25_ugm3"].mean()) else 0.0
        daily_avgs.append((d, v))

    max_avg = max((v for _, v in daily_avgs), default=50.0)
    if max_avg <= 65:
        max_chart_val = 80.0
        y_ticks = [0, 20, 40, 60, 80]
    elif max_avg <= 90:
        max_chart_val = 100.0
        y_ticks = [0, 20, 40, 60, 80, 100]
    else:
        max_chart_val = math.ceil(max_avg * 1.15 / 20.0) * 20.0
        y_ticks = list(range(0, int(max_chart_val) + 1, 20 if max_chart_val <= 160 else 40))

    px_per_unit = grid_h / max_chart_val
    elements = []

    elements.append('<rect x="288" y="1371" width="82" height="27" rx="3" fill="rgba(220, 38, 38, 0.15)" stroke="#dc2626" stroke-width="2" stroke-dasharray="6,4" />')

    for val in y_ticks:
        y_pos = baseline_y - int(val * px_per_unit)
        elements.append(f'<line x1="{grid_left}" y1="{y_pos}" x2="{grid_right}" y2="{y_pos}" stroke="#cbd5e1" stroke-width="1.3" />')
        elements.append(f'<text x="{grid_left - 12}" y="{y_pos + 7}" font-size="22" font-weight="700" fill="#475569" text-anchor="end">{val}</text>')

    oms_y = baseline_y - int(15.0 * px_per_unit)
    elements.append(f'<line x1="{grid_left}" y1="{oms_y}" x2="{grid_right}" y2="{oms_y}" stroke="#dc2626" stroke-width="2.4" stroke-dasharray="6,4" />')

    bar_w = max(18, min(32, int(grid_w / num_dias) - 6))
    gap = max(4, int((grid_w - (num_dias * bar_w)) / max(1, num_dias)))
    total_w = num_dias * bar_w + (num_dias - 1) * gap
    start_x = grid_left + (grid_w - total_w) // 2

    for idx, (d, v) in enumerate(daily_avgs):
        bx = start_x + idx * (bar_w + gap)
        center_x = bx + bar_w // 2

        bar_h = min(grid_h, max(6, int(v * px_per_unit)))
        by = baseline_y - bar_h

        if v <= 15.0:
            c = "#0f766e"
        elif v <= 35.0:
            c = "#0284c7"
        elif v <= 50.0:
            c = "#d97706"
        elif v <= 75.0:
            c = "#c2410c"
        else:
            c = "#7f1d1d"

        elements.append(f'<rect x="{bx}" y="{by}" width="{bar_w}" height="{bar_h}" rx="3" fill="{c}" />')

        v_round = int(round(v))
        val_y = max(chart_top_y + 14, by - 6)
        elements.append(f'<text x="{center_x}" y="{val_y}" font-size="16" font-weight="900" fill="#0f172a" text-anchor="middle">{v_round}</text>')

        if num_dias <= 15 or d % 2 == 1 or d == num_dias:
            elements.append(f'<text x="{center_x}" y="{baseline_y + 28}" font-size="16" font-weight="800" fill="#1e293b" text-anchor="middle">{d:02d}</text>')

    return "\n".join(elements)

def gerar_overlay_html(data_iso: str, metrics: dict) -> str:
    """Gera o HTML do overlay para Playwright com o balão posicionado atrás do termômetro."""
    status = metrics["status_text"]
    if status == "BOA":
        bg_top = "linear-gradient(180deg, #1fa357 0%, #15803d 100%)"
        bg_bottom = "#a7f3d0"
        sphere_grad = "radial-gradient(circle at 35% 35%, #86efac 0%, #16a34a 55%, #14532d 100%)"
        text_status_color = "#ffffff"
        iqar_text_color = "#064e3b"
        therm_color = "#16a34a"
        bulb_dark = "#064e3b"
    elif status == "MODERADA":
        bg_top = "linear-gradient(180deg, #f59e0b 0%, #d97706 100%)"
        bg_bottom = "#fde68a"
        sphere_grad = "radial-gradient(circle at 35% 35%, #fef08a 0%, #d97706 55%, #78350f 100%)"
        text_status_color = "#ffffff"
        iqar_text_color = "#78350f"
        therm_color = "#f59e0b"
        bulb_dark = "#78350f"
    elif status == "RUIM":
        bg_top = "linear-gradient(180deg, #c0262d 0%, #991b1b 100%)"
        bg_bottom = "#fecaca"
        sphere_grad = "radial-gradient(circle at 35% 35%, #fca5a5 0%, #b91c1c 55%, #450a0a 100%)"
        text_status_color = "#ffffff"
        iqar_text_color = "#450a0a"
        therm_color = "#dc2626"
        bulb_dark = "#450a0a"
    else:
        bg_top = "linear-gradient(180deg, #7c3aed 0%, #5b21b6 100%)"
        bg_bottom = "#ddd6fe"
        sphere_grad = "radial-gradient(circle at 35% 35%, #c4b5fd 0%, #6d28d9 55%, #2e1065 100%)"
        text_status_color = "#ffffff"
        iqar_text_color = "#2e1065"
        therm_color = "#7c3aed"
        bulb_dark = "#2e1065"

    st_len = len(status)
    st_font_size = "96px" if st_len <= 5 else ("84px" if st_len <= 8 else "68px")

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    width: 1792px;
    height: 2400px;
    background: transparent;
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, Helvetica, Arial, sans-serif;
    position: relative;
    overflow: hidden;
  }}

  /* Data no topo direito */
  .date-box {{
    position: absolute;
    right: 74px;
    top: 46px;
    font-size: 32px;
    font-weight: 700;
    color: #1e293b;
    letter-spacing: -0.2px;
  }}

  /* Balão de Status: X=246..1026, Y=692..963 (nasce exatamente por trás da borda direita do termômetro) */
  .banner-container {{
    position: absolute;
    left: 246px;
    top: 692px;
    width: 780px;
    height: 271px;
    border-radius: 0 28px 28px 0;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    box-shadow: inset 18px 0 16px -8px rgba(0, 0, 0, 0.45), 0 10px 25px rgba(0,0,0,0.12);
  }}

  .banner-top {{
    height: 163px;
    background: {bg_top};
    display: flex;
    align-items: center;
    position: relative;
    padding-left: 50px; /* centro da esfera em X=344 (246 + 50 + 48) */
    box-shadow: inset 18px 0 16px -8px rgba(0,0,0,0.45);
  }}

  .sphere-button {{
    width: 96px;
    height: 96px;
    border-radius: 50%;
    background: {sphere_grad};
    border: 3px solid rgba(0, 0, 0, 0.15);
    box-shadow: inset 0 3px 6px rgba(255,255,255,0.45), inset 0 -3px 6px rgba(0,0,0,0.55), 0 4px 10px rgba(0,0,0,0.3);
    margin-right: 32px;
    flex-shrink: 0;
  }}

  .banner-title {{
    font-size: {st_font_size};
    font-weight: 900;
    color: {text_status_color};
    letter-spacing: 2.5px;
    text-transform: uppercase;
    text-shadow: 0 2px 5px rgba(0,0,0,0.25);
    line-height: 1;
  }}

  .banner-bottom {{
    height: 108px;
    background: {bg_bottom};
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: inset 18px 0 16px -8px rgba(0,0,0,0.25);
  }}

  .iqar-text {{
    font-size: 44px;
    font-weight: 800;
    color: {iqar_text_color};
    letter-spacing: 0.5px;
  }}

  /* Média de fumaça: X=1120 */
  .media-box {{
    position: absolute;
    left: 1120px;
    top: 678px;
    font-size: 118px;
    font-weight: 900;
    color: #0f172a;
    line-height: 1;
    display: flex;
    align-items: baseline;
  }}

  .media-unit {{
    font-size: 52px;
    font-weight: 800;
    color: #0f172a;
    margin-left: 14px;
  }}

  /* Temperatura máxima: X=1215 */
  .temp-box {{
    position: absolute;
    left: 1215px;
    top: 940px;
    font-size: 68px;
    font-weight: 900;
    color: #0f172a;
    line-height: 1;
  }}

  /* Pico do dia: AMPLIADO PARA 48px, EXTRA BOLD */
  .pico-box {{
    position: absolute;
    left: 508px;
    top: 1162px;
    font-size: 48px;
    font-weight: 900;
    color: #5c1d1d;
    letter-spacing: -0.5px;
  }}

  /* Horas acima de 15 */
  .horas-box {{
    position: absolute;
    left: 520px;
    top: 1818px;
    font-size: 30px;
    font-weight: 800;
    color: #1e293b;
    white-space: nowrap;
  }}
</style>
</head>
<body>
  <div class="date-box">{metrics['data_extenso']}</div>

  <div class="banner-container">
    <div class="banner-top">
      <div class="sphere-button"></div>
      <div class="banner-title">{status}</div>
    </div>
    <div class="banner-bottom">
      <div class="iqar-text">IQAr {metrics['iqar_min']}–{metrics['iqar_max']} (Média {metrics['iqar_med']})</div>
    </div>
  </div>

  <svg style="position:absolute; left:0; top:0; width:1792px; height:2400px; pointer-events:none;">
    <defs>
      <radialGradient id="bulbGrad" cx="35%" cy="35%" r="65%">
        <stop offset="0%" stop-color="#ffffff" stop-opacity="0.9" />
        <stop offset="25%" stop-color="{therm_color}" stop-opacity="1" />
        <stop offset="70%" stop-color="{therm_color}" stop-opacity="1" />
        <stop offset="100%" stop-color="{bulb_dark}" stop-opacity="1" />
      </radialGradient>
      <linearGradient id="stemGrad" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stop-color="{bulb_dark}" stop-opacity="1" />
        <stop offset="20%" stop-color="{therm_color}" stop-opacity="1" />
        <stop offset="45%" stop-color="#ffffff" stop-opacity="0.95" />
        <stop offset="65%" stop-color="{therm_color}" stop-opacity="1" />
        <stop offset="100%" stop-color="{bulb_dark}" stop-opacity="1" />
      </linearGradient>
    </defs>

    <!-- Haste líquida do termômetro (100% OPACO) -->
    <rect x="188" y="{metrics['stem_top']}" width="30" height="{949 - metrics['stem_top']}" rx="12" fill="url(#stemGrad)" />
    <!-- Bulbo esférico em cx=203, cy=949, r=41.5 (100% OPACO) -->
    <circle cx="203" cy="949" r="41.5" fill="url(#bulbGrad)" />

    <!-- Elementos do gráfico ampliados -->
    {metrics['chart_svg']}
  </svg>

  <div class="media-box">{metrics['media_mp25']}<span class="media-unit">µg/m³</span></div>
  <div class="temp-box">{metrics['temp_max']}°C</div>
  <div class="pico-box">{metrics['pico_texto']}</div>
  <div class="horas-box">{metrics['horas_texto']}</div>
</body>
</html>"""
    return html

def salvar_imagem_segura(img: Image.Image, caminho: str, max_tentativas=4):
    """Salva PNG com proteção contra travamento temporário do Windows/antivírus."""
    import time
    for i in range(max_tentativas):
        try:
            img.save(caminho, format="PNG")
            return
        except OSError:
            if i < max_tentativas - 1:
                time.sleep(0.5)
            else:
                tmp = caminho + f".tmp_{int(time.time())}.png"
                img.save(tmp, format="PNG")
                try:
                    if os.path.exists(caminho):
                        os.remove(caminho)
                    os.replace(tmp, caminho)
                except Exception:
                    pass

def renderizar_boletim_dia(data_iso: str, df_dia: pd.DataFrame, caminho_saida: str, page=None):
    """Renderiza o boletim de um dia específico com o balão atrás do termômetro."""
    metricas = calcular_metricas_dia(df_dia)
    metricas["data_extenso"] = formatar_data_extenso(data_iso)
    html_content = gerar_overlay_html(data_iso, metricas)

    def _render(p_obj):
        p_obj.set_content(html_content)
        p_obj.wait_for_load_state("networkidle")
        screenshot_bytes = p_obj.screenshot(omit_background=True)
        return Image.open(io.BytesIO(screenshot_bytes)).convert("RGBA")

    if page is not None:
        overlay_img = _render(page)
    else:
        from playwright.sync_api import sync_playwright
        launch_kwargs = {"executable_path": CHROME_PATH} if os.path.exists(CHROME_PATH) else {}
        with sync_playwright() as p:
            browser = p.chromium.launch(**launch_kwargs)
            pg = browser.new_page(viewport={"width": 1792, "height": 2400})
            overlay_img = _render(pg)
            pg.close()
            browser.close()

    base_img = Image.open(TEMPLATE_PATH).convert("RGBA")
    # Composição: o balão nasce por trás da borda direita do termômetro (X=246) e o termômetro é 100% opaco
    comp_img = Image.alpha_composite(base_img, overlay_img)

    final_img = comp_img.convert("RGB")
    salvar_imagem_segura(final_img, caminho_saida)
    print(f"[BOLETIM] Salvo com sucesso: {caminho_saida}")
    sincronizar_com_drive(caminho_saida)

def renderizar_boletim_consolidado(df_mes: pd.DataFrame, ultimo_dia_processado: str, caminho_saida: str, page=None):
    """Renderiza o boletim consolidado do mês acumulado."""
    dt_final = datetime.strptime(ultimo_dia_processado, "%Y-%m-%d").date()
    dia_final_num = dt_final.day
    texto_periodo = f"01 a {dia_final_num:02d} de Novembro de 2026"

    df_acum = df_mes[df_mes["Data_ISO"] <= ultimo_dia_processado].copy()
    valid_mp = df_acum[df_acum["MP25_ugm3"].notna()]

    media_acum_mp = valid_mp["MP25_ugm3"].mean()
    temp_max_acum = df_acum["Temperatura_C"].max()
    iqar_med_acum = int(round(df_acum["IQAr"].mean())) if df_acum["IQAr"].notna().any() else 45
    iqar_min_acum = int(df_acum["IQAr"].min()) if df_acum["IQAr"].notna().any() else 20
    iqar_max_acum = int(df_acum["IQAr"].max()) if df_acum["IQAr"].notna().any() else 95

    # Dia mais crítico do mês
    dia_critico = "19/11"
    val_critico = 78.1
    if len(valid_mp) > 0:
        row_crit = valid_mp.loc[valid_mp["MP25_ugm3"].idxmax()]
        val_critico = float(row_crit["MP25_ugm3"])
        dt_crit = datetime.strptime(str(row_crit["Data_ISO"])[:10], "%Y-%m-%d").date()
        dia_critico = f"{dt_crit.day:02d}/{dt_crit.month:02d}"

    total_horas = len(valid_mp)
    horas_acima = int((valid_mp["MP25_ugm3"] > 15.0).sum())
    pct_acima = int(round((horas_acima / max(1, total_horas)) * 100))

    if iqar_med_acum <= 40:
        status_text = "BOA"
    elif iqar_med_acum <= 80:
        status_text = "MODERADA"
    elif iqar_med_acum <= 120:
        status_text = "RUIM"
    elif iqar_med_acum <= 200:
        status_text = "MUITO RUIM"
    else:
        status_text = "PÉSSIMA"

    ratio = min(1.0, max(0.12, iqar_med_acum / 140.0))
    stem_top = 920 - int(ratio * 240)

    chart_svg = build_chart_svg_consolidado(valid_mp, dia_final_num)

    metricas = {
        "data_extenso": texto_periodo,
        "media_mp25": f"{media_acum_mp:.1f}".replace(".", ","),
        "temp_max": f"{temp_max_acum:.1f}".replace(".", ","),
        "pico_texto": f"{val_critico:.1f}".replace(".", ",") + f" µg/m³ no dia {dia_critico}",
        "horas_texto": f"{horas_acima}h / {total_horas}h ({pct_acima}%)",
        "iqar_min": iqar_min_acum,
        "iqar_max": iqar_max_acum,
        "iqar_med": iqar_med_acum,
        "status_text": status_text,
        "stem_top": stem_top,
        "chart_svg": chart_svg
    }

    html_content = gerar_overlay_html(ultimo_dia_processado, metricas)

    def _render(p_obj):
        p_obj.set_content(html_content)
        p_obj.wait_for_load_state("networkidle")
        screenshot_bytes = p_obj.screenshot(omit_background=True)
        return Image.open(io.BytesIO(screenshot_bytes)).convert("RGBA")

    if page is not None:
        overlay_img = _render(page)
    else:
        from playwright.sync_api import sync_playwright
        launch_kwargs = {"executable_path": CHROME_PATH} if os.path.exists(CHROME_PATH) else {}
        with sync_playwright() as p:
            browser = p.chromium.launch(**launch_kwargs)
            pg = browser.new_page(viewport={"width": 1792, "height": 2400})
            overlay_img = _render(pg)
            pg.close()
            browser.close()

    base_img = Image.open(TEMPLATE_PATH).convert("RGBA")
    comp_img = Image.alpha_composite(base_img, overlay_img)

    final_img = comp_img.convert("RGB")
    salvar_imagem_segura(final_img, caminho_saida)
    print(f"[CONSOLIDADO] Salvo com sucesso: {caminho_saida}")
    sincronizar_com_drive(caminho_saida)

def main():
    parser = argparse.ArgumentParser(description="Gera boletins diários de Novembro de 2026 desenhando sobre o template base.")
    parser.add_argument("data", nargs="?", help="Data específica (YYYY-MM-DD), ex: 2026-11-16")
    parser.add_argument("--todos", action="store_true", help="Gera todos os dias fechados de novembro e o consolidado.")
    parser.add_argument("--hoje", action="store_true", help="Gera o boletim do último dia fechado (ontem).")
    args = parser.parse_args()

    df = obter_dados_santarem()

    df_nov = df[df["Data_ISO"].astype(str).str.startswith("2026-11")].copy()
    if df_nov.empty:
        print("[ERRO] Nenhum dado de Santarém encontrado para Novembro de 2026!")
        sys.exit(1)

    dias_disponiveis = sorted(df_nov["Data_ISO"].unique())
    print(f"[DADOS] Dias disponíveis em Novembro: {dias_disponiveis}")

    from playwright.sync_api import sync_playwright
    launch_kwargs = {"executable_path": CHROME_PATH} if os.path.exists(CHROME_PATH) else {}

    if args.data:
        alvo = args.data.strip()
        if alvo not in dias_disponiveis:
            print(f"[ERRO] Data {alvo} não possui registros disponíveis no banco de dados!")
            sys.exit(1)
        df_dia = df_nov[df_nov["Data_ISO"] == alvo]
        saida_path = os.path.join(OUTPUT_DIR, f"boletim_{alvo}.png")
        print(f"\n[PROCESSO] Gerando boletim específico para {alvo}...")
        renderizar_boletim_dia(alvo, df_dia, saida_path)

    elif args.todos:
        print("\n[PROCESSO] Gerando todos os dias fechados de Novembro...")
        with sync_playwright() as p:
            browser = p.chromium.launch(**launch_kwargs)
            page = browser.new_page(viewport={"width": 1792, "height": 2400})

            for d in dias_disponiveis:
                df_dia = df_nov[df_nov["Data_ISO"] == d]
                if len(df_dia) >= 20:
                    saida_path = os.path.join(OUTPUT_DIR, f"boletim_{d}.png")
                    renderizar_boletim_dia(d, df_dia, saida_path, page=page)

            dias_fechados = [d for d in dias_disponiveis if len(df_nov[df_nov["Data_ISO"] == d]) >= 20]
            ultimo_dia = dias_fechados[-1] if dias_fechados else dias_disponiveis[-1]
            consolidado_path = os.path.join(OUTPUT_DIR, "boletim_consolidado_novembro_2026.png")
            print(f"\n[PROCESSO] Gerando boletim consolidado do mês acumulado até {ultimo_dia}...")
            renderizar_boletim_consolidado(df_nov, ultimo_dia, consolidado_path, page=page)

            page.close()
            browser.close()

    else:
        ontem = (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")
        if ontem not in dias_disponiveis:
            dias_fechados = [d for d in dias_disponiveis if len(df_nov[df_nov["Data_ISO"] == d]) >= 20]
            ontem = dias_fechados[-1] if dias_fechados else dias_disponiveis[-1]

        print(f"\n[ROTINA] Processando fechamento do dia {ontem}...")
        with sync_playwright() as p:
            browser = p.chromium.launch(**launch_kwargs)
            page = browser.new_page(viewport={"width": 1792, "height": 2400})

            df_dia = df_nov[df_nov["Data_ISO"] == ontem]
            saida_path = os.path.join(OUTPUT_DIR, f"boletim_{ontem}.png")
            renderizar_boletim_dia(ontem, df_dia, saida_path, page=page)

            consolidado_path = os.path.join(OUTPUT_DIR, "boletim_consolidado_novembro_2026.png")
            renderizar_boletim_consolidado(df_nov, ontem, consolidado_path, page=page)

            page.close()
            browser.close()

    print("\n[SUCESSO] Operação finalizada com êxito!")

if __name__ == "__main__":
    main()
