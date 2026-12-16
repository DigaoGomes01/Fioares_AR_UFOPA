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

    mp_col_chosen = None
    iq_col_chosen = None
    for col in df.columns:
        c_low = col.lower()
        if c_low in ("mp25_horario_ugm3", "pm25_hourly_ugm3", "mp25_ugm3", "pm25_ugm3"):
            if mp_col_chosen is None or "horario" in c_low or "hourly" in c_low:
                mp_col_chosen = col
        elif "temp" in c_low:
            df["Temperatura_C"] = pd.to_numeric(df[col].astype(str).str.replace(",", "."), errors="coerce")
        elif c_low in ("iqar_24h", "iqar", "aqi"):
            if iq_col_chosen is None or "24h" in c_low:
                iq_col_chosen = col

    if mp_col_chosen:
        df["MP25_ugm3"] = pd.to_numeric(df[mp_col_chosen].astype(str).str.replace(",", "."), errors="coerce")
        # Filtra códigos de erro/sentinela de sensor (ex.: 88888, 99999)
        df.loc[(df["MP25_ugm3"] < 0) | (df["MP25_ugm3"] >= 2000), "MP25_ugm3"] = np.nan
    if iq_col_chosen:
        df["IQAr"] = pd.to_numeric(df[iq_col_chosen].astype(str).str.replace(",", "."), errors="coerce")
    elif "IQAr" not in df.columns:
        df["IQAr"] = np.nan

    df["Data_ISO"] = df["Data_ISO"].astype(str).str.slice(0, 10)
    return df

def calc_iqar_mma2026(mp24: float) -> int:
    """Cálculo oficial do IQAr — CONAMA nº 506/2024 (Anexo II) & Guia Técnico MMA (2026) — N1 Boa: 0–15 µg/m³."""
    c = round(float(mp24))  # half-to-even (ABNT NBR 5891)
    if c <= 15: return int(round((c / 15.0) * 40.0))
    if c <= 50: return int(round(41.0 + ((c - 16.0) / 34.0) * 39.0))
    if c <= 75: return int(round(81.0 + ((c - 51.0) / 24.0) * 39.0))
    if c <= 125: return int(round(121.0 + ((c - 76.0) / 49.0) * 79.0))
    if c <= 300: return int(round(201.0 + ((c - 126.0) / 174.0) * 199.0))
    return int(min(500, round(400.0 + (c - 300.0))))

def get_iqar_meta(iqar_val, is_rep=True) -> dict:
    """Retorna nível, cor oficial CONAMA 506/2024 e 3 recomendações dinâmicas (desvinculadas da CONAMA 518/2026)."""
    if not is_rep or iqar_val is None:
        return {
            "level": "S/D",
            "status": "PARCIAL (<16h)",
            "bg_top": "linear-gradient(180deg, #64748b 0%, #475569 100%)",
            "bg_bottom": "#e2e8f0",
            "sphere_grad": "radial-gradient(circle at 35% 35%, #cbd5e1 0%, #64748b 55%, #334155 100%)",
            "iqar_text_color": "#1e293b",
            "therm_color": "#64748b",
            "bulb_dark": "#334155",
            "rec1": "Acompanhar medições horárias locais",
            "rec2": "Manter-se bem hidratado",
            "rec3": "Acompanhar órgãos ambientais"
        }
    if iqar_val <= 40:
        return {
            "level": "N1",
            "status": "BOA",
            "bg_top": "linear-gradient(180deg, #1fa357 0%, #15803d 100%)",
            "bg_bottom": "#a7f3d0",
            "sphere_grad": "radial-gradient(circle at 35% 35%, #86efac 0%, #16a34a 55%, #14532d 100%)",
            "iqar_text_color": "#064e3b",
            "therm_color": "#16a34a",
            "bulb_dark": "#064e3b",
            "rec1": "Atividades externas adequadas (atentar ao calor)",
            "rec2": "Manter hidratação regular ao dia",
            "rec3": "Observar sintomas em pessoas sensíveis"
        }
    if iqar_val <= 80:
        return {
            "level": "N2",
            "status": "MODERADA",
            "bg_top": "linear-gradient(180deg, #f59e0b 0%, #d97706 100%)",
            "bg_bottom": "#fde68a",
            "sphere_grad": "radial-gradient(circle at 35% 35%, #fef08a 0%, #d97706 55%, #78350f 100%)",
            "iqar_text_color": "#78350f",
            "therm_color": "#f59e0b",
            "bulb_dark": "#78350f",
            "rec1": "Sensíveis: reduzir esforço físico intenso",
            "rec2": "Manter-se bem hidratado",
            "rec3": "Ventilar fora de picos de fumaça"
        }
    if iqar_val <= 120:
        return {
            "level": "N3",
            "status": "RUIM",
            "bg_top": "linear-gradient(180deg, #f97316 0%, #c2410c 100%)",
            "bg_bottom": "#fed7aa",
            "sphere_grad": "radial-gradient(circle at 35% 35%, #fdba74 0%, #ea580c 55%, #7c2d12 100%)",
            "iqar_text_color": "#7c2d12",
            "therm_color": "#ea580c",
            "bulb_dark": "#7c2d12",
            "rec1": "Reduzir esforço intenso ao ar livre",
            "rec2": "Reforçar hidratação constante",
            "rec3": "Sensíveis: preferir local fechado"
        }
    if iqar_val <= 200:
        return {
            "level": "N4",
            "status": "MUITO RUIM",
            "bg_top": "linear-gradient(180deg, #dc2626 0%, #991b1b 100%)",
            "bg_bottom": "#fecaca",
            "sphere_grad": "radial-gradient(circle at 35% 35%, #fca5a5 0%, #b91c1c 55%, #450a0a 100%)",
            "iqar_text_color": "#7f1d1d",
            "therm_color": "#dc2626",
            "bulb_dark": "#7f1d1d",
            "rec1": "Evitar exercícios físicos ao ar livre",
            "rec2": "Reforçar hidratação; considerar PFF2/N95",
            "rec3": "Manter janelas fechadas em picos"
        }
    return {
        "level": "N5",
        "status": "PÉSSIMA",
        "bg_top": "linear-gradient(180deg, #7c3aed 0%, #5b21b6 100%)",
        "bg_bottom": "#e9d5ff",
        "sphere_grad": "radial-gradient(circle at 35% 35%, #c4b5fd 0%, #6d28d9 55%, #2e1065 100%)",
        "iqar_text_color": "#4c1d95",
        "therm_color": "#7c3aed",
        "bulb_dark": "#4c1d95",
        "rec1": "Evitar qualquer atividade ao ar livre",
        "rec2": "Buscar saúde em caso de falta de ar",
        "rec3": "Permanecer em ambiente protegido"
    }

def limpar_regiao_gradiente(arr: np.ndarray, x1: int, y1: int, x2: int, y2: int, eixo: str = "vertical"):
    """Remove apenas texto pré-impresso preservando o gradiente original do card em template_fundo.png."""
    h, w, _ = arr.shape
    x1, y1 = max(4, x1), max(4, y1)
    x2, y2 = min(w - 5, x2), min(h - 5, y2)
    if eixo == "vertical":
        top_band = arr[max(0, y1 - 8):max(1, y1 - 1), x1:x2, :].mean(axis=0, keepdims=True)
        bot_band = arr[min(h - 1, y2 + 1):min(h, y2 + 8), x1:x2, :].mean(axis=0, keepdims=True)
        t = np.linspace(0.0, 1.0, y2 - y1)[:, None, None]
        patch = top_band * (1.0 - t) + bot_band * t
        arr[y1:y2, x1:x2, :] = np.clip(patch, 0, 255).astype(np.uint8)
    else:
        left_band = arr[y1:y2, max(0, x1 - 10):max(1, x1 - 2), :].mean(axis=1, keepdims=True)
        right_band = arr[y1:y2, min(w - 1, x2 + 2):min(w, x2 + 10), :].mean(axis=1, keepdims=True)
        t = np.linspace(0.0, 1.0, x2 - x1)[None, :, None]
        patch = left_band * (1.0 - t) + right_band * t
        arr[y1:y2, x1:x2, :] = np.clip(patch, 0, 255).astype(np.uint8)

def preparar_base_adequada(is_consolidado: bool = False) -> Image.Image:
    """Mantém 100% do layout/arte de template_fundo.png, limpando apenas os 6 rótulos textuais antigos em memória."""
    base_rgb = np.array(Image.open(TEMPLATE_PATH).convert("RGB"))
    # 1. 'Período Crítico:' -> substituído por 'Perfil Horário de MP2,5:' (ou 'Médias Diárias (24h):')
    limpar_regiao_gradiente(base_rgb, 112, 1268, 520, 1335, eixo="vertical")
    # 2. Legenda OMS no gráfico horário (removida apenas no boletim diário de barras horárias; mantida no consolidado diário 24h)
    if not is_consolidado:
        limpar_regiao_gradiente(base_rgb, 275, 1360, 865, 1408, eixo="vertical")
    # 3. 'Horas > 15 µg/m³:' -> substituído por 'Diretriz OMS (24h):' / 'Dias (≥16h) > 15:'
    limpar_regiao_gradiente(base_rgb, 112, 1802, 525, 1872, eixo="vertical")
    # 4. Bloco 'Alertas de Saúde' no card direito -> atualizado para Guia MMA 2026 + nota independente CONAMA 518
    limpar_regiao_gradiente(base_rgb, 1106, 1525, 1682, 1916, eixo="horizontal")
    # 5. Textos fixos das 3 recomendações (preserva os 3 ícones originais!)
    limpar_regiao_gradiente(base_rgb, 224, 2128, 690, 2258, eixo="vertical")
    limpar_regiao_gradiente(base_rgb, 822, 2128, 1178, 2258, eixo="vertical")
    limpar_regiao_gradiente(base_rgb, 1308, 2128, 1692, 2262, eixo="vertical")
    # 6. Rodapé -> atualizado com Rede FioAres e aviso de dados preliminares sujeitos à validação
    limpar_regiao_gradiente(base_rgb, 236, 2328, 1558, 2380, eixo="vertical")
    return Image.fromarray(base_rgb).convert("RGBA")

def calcular_metricas_dia(df_dia: pd.DataFrame) -> dict:
    """Calcula todas as métricas diárias (24h) conforme CONAMA 506/2024 & Guia Técnico MMA 2026."""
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
        oms_diaria_texto = "Acima (> 15 µg/m³)" if media_mp25 > 15.0 else "Atende (≤ 15 µg/m³)"
        iqar_med = calc_iqar_mma2026(media_mp25)
    else:
        oms_diaria_texto = f"Parcial ({total_horas}h/24h <16h)"
        iqar_med = None

    meta = get_iqar_meta(iqar_med, is_rep=is_rep_24h)
    iqar_sub = f"IQAr 24h: {iqar_med} ({meta['level']} · Guia MMA 2026)" if is_rep_24h else f"Amostragem parcial ({total_horas}h/24h <16h)"

    ratio = min(1.0, max(0.12, (iqar_med or 15) / 200.0))
    stem_height = int(ratio * 240)
    stem_top = 920 - stem_height

    max_v = float(valid_mp["MP25_ugm3"].max()) if len(valid_mp) > 0 else 50.0
    chart_svg = build_chart_svg_diario(df_dia, max_v, media_mp25 if is_rep_24h else None)

    return {
        "media_mp25": f"{media_mp25:.1f}".replace(".", ","),
        "temp_max": f"{temp_max:.1f}".replace(".", ","),
        "pico_texto": f"{pico_val:.1f}".replace(".", ",") + f" µg/m³ às {pico_hora}:00h",
        "oms_label": "Diretriz OMS (24h):",
        "horas_texto": oms_diaria_texto,
        "chart_heading": "Perfil Horário de MP₂,₅:",
        "chart_sub_legend": "Concentrações horárias · IQAr e OMS aplicam-se à média 24h",
        "iqar_sub": iqar_sub,
        "meta": meta,
        "status_text": meta["status"],
        "stem_top": stem_top,
        "chart_svg": chart_svg,
        "is_consolidado": False
    }

def build_chart_svg_diario(df_dia: pd.DataFrame, max_v: float, media_24h=None) -> str:
    """Gera o SVG do gráfico diário com 12 barras horárias (escala descritiva — sem linha OMS 24h sobre horas isoladas)."""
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

    # 1. Linhas horizontais e rótulos do eixo Y ampliado (22px)
    for val in y_ticks:
        y_pos = baseline_y - int(val * px_per_unit)
        elements.append(f'<line x1="{grid_left}" y1="{y_pos}" x2="{grid_right}" y2="{y_pos}" stroke="#cbd5e1" stroke-width="1.3" />')
        elements.append(f'<text x="{grid_left - 12}" y="{y_pos + 7}" font-size="22" font-weight="700" fill="#475569" text-anchor="end">{val}</text>')

    # 2. Linha tracejada discreta da média diária do dia (desenhada atrás das barras/rótulos para zero sobreposição visual)
    if media_24h is not None and media_24h > 0:
        avg_y = baseline_y - int(min(media_24h, max_chart_val) * px_per_unit)
        elements.append(f'<line x1="{grid_left}" y1="{avg_y}" x2="{grid_right}" y2="{avg_y}" stroke="#475569" stroke-opacity="0.55" stroke-width="2" stroke-dasharray="6,4" />')

    # 3. 12 barras robustas de 2 em 2 horas (escala descritiva de concentração horária)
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
            c = "#16a34a"
        elif v <= 50.0:
            c = "#d97706"
        elif v <= 75.0:
            c = "#ea580c"
        elif v <= 125.0:
            c = "#dc2626"
        else:
            c = "#7c3aed"

        elements.append(f'<rect x="{bx}" y="{by}" width="{bar_w}" height="{bar_h}" rx="5" fill="{c}" />')

        # Valor em microgramas ampliado (20px, extra bold)
        val_str = f"{v:.1f}".replace(".", ",")
        val_y = max(chart_top_y + 16, by - 8)
        elements.append(f'<text x="{center_x}" y="{val_y}" font-size="20" font-weight="900" fill="#0f172a" text-anchor="middle">{val_str}</text>')

        # Rótulo de hora ampliado (22px, negrito)
        elements.append(f'<text x="{center_x}" y="{baseline_y + 34}" font-size="22" font-weight="800" fill="#1e293b" text-anchor="middle">{h:02d}h</text>')

    return "\n".join(elements)

def build_chart_svg_consolidado(df_acum: pd.DataFrame, num_dias: int, ano_mes: str = "2026-11") -> str:
    """Gera o SVG do gráfico consolidado com médias diárias representativas (24h, ≥16h) frente à diretriz OMS (15 µg/m³)."""
    baseline_y = 1718
    chart_top_y = 1418
    grid_h = baseline_y - chart_top_y
    grid_left = 176
    grid_right = 924
    grid_w = grid_right - grid_left

    daily_avgs = []
    for d in range(1, num_dias + 1):
        dt_str = f"{ano_mes}-{d:02d}"
        sub = df_acum[df_acum["Data_ISO"] == dt_str]
        valid = sub[sub["MP25_ugm3"].notna()]
        is_rep = len(valid) >= 16
        v = float(valid["MP25_ugm3"].mean()) if len(valid) > 0 else 0.0
        daily_avgs.append((d, v, is_rep))

    max_avg = max((v for _, v, _ in daily_avgs), default=50.0)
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

    # Diretriz diária OMS (15 µg/m³) — metodologicamente válida sobre médias diárias de 24h!
    oms_y = baseline_y - int(15.0 * px_per_unit)
    elements.append(f'<line x1="{grid_left}" y1="{oms_y}" x2="{grid_right}" y2="{oms_y}" stroke="#dc2626" stroke-width="2.4" stroke-dasharray="6,4" />')

    bar_w = max(18, min(32, int(grid_w / max(1, num_dias)) - 6))
    gap = max(4, int((grid_w - (num_dias * bar_w)) / max(1, num_dias)))
    total_w = num_dias * bar_w + (num_dias - 1) * gap
    start_x = grid_left + (grid_w - total_w) // 2

    for idx, (d, v, is_rep) in enumerate(daily_avgs):
        bx = start_x + idx * (bar_w + gap)
        center_x = bx + bar_w // 2

        bar_h = min(grid_h, max(6, int(v * px_per_unit)))
        by = baseline_y - bar_h

        if not is_rep:
            c = "#94a3b8"
        else:
            iq_d = calc_iqar_mma2026(v)
            if iq_d <= 40: c = "#16a34a"
            elif iq_d <= 80: c = "#d97706"
            elif iq_d <= 120: c = "#ea580c"
            elif iq_d <= 200: c = "#dc2626"
            else: c = "#7c3aed"

        elements.append(f'<rect x="{bx}" y="{by}" width="{bar_w}" height="{bar_h}" rx="3" fill="{c}" />')

        v_round = int(round(v))
        val_y = max(chart_top_y + 14, by - 6)
        elements.append(f'<text x="{center_x}" y="{val_y}" font-size="16" font-weight="900" fill="#0f172a" text-anchor="middle">{v_round}</text>')

        if num_dias <= 15 or d % 2 == 1 or d == num_dias:
            elements.append(f'<text x="{center_x}" y="{baseline_y + 28}" font-size="16" font-weight="800" fill="#1e293b" text-anchor="middle">{d:02d}</text>')

    return "\n".join(elements)

def gerar_overlay_html(data_iso: str, metrics: dict) -> str:
    """Gera o HTML do overlay mantendo 100% o layout visual original sobre template_fundo.png."""
    meta = metrics["meta"]
    status = meta["status"]
    bg_top = meta["bg_top"]
    bg_bottom = meta["bg_bottom"]
    sphere_grad = meta["sphere_grad"]
    text_status_color = "#ffffff"
    iqar_text_color = meta["iqar_text_color"]
    therm_color = meta["therm_color"]
    bulb_dark = meta["bulb_dark"]

    st_len = len(status)
    st_font_size = "96px" if st_len <= 5 else ("82px" if st_len <= 8 else ("66px" if st_len <= 11 else "54px"))
    is_cons = bool(metrics.get("is_consolidado"))
    pico_font_size = "38px" if is_cons else "46px"
    pico_top = "1168px" if is_cons else "1162px"
    sub_legend_html = ""
    if not is_cons:
        sub_legend_html = f'<div class="chart-sub-legend">{metrics["chart_sub_legend"]}</div>'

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
    padding-left: 50px;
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
    letter-spacing: 2px;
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
    font-size: 38px;
    font-weight: 800;
    color: {iqar_text_color};
    letter-spacing: 0.3px;
  }}

  /* Média de MP2,5: X=1120 */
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

  /* Máxima horária no dia: X=508 */
  .pico-box {{
    position: absolute;
    left: 508px;
    top: {pico_top};
    font-size: {pico_font_size};
    font-weight: 900;
    color: #5c1d1d;
    letter-spacing: -0.5px;
  }}

  /* Título do gráfico (substituindo 'Período Crítico:') */
  .chart-heading {{
    position: absolute;
    left: 122px;
    top: 1272px;
    font-size: 44px;
    font-weight: 800;
    color: #0f172a;
    letter-spacing: -0.4px;
  }}

  /* Legenda metodológica do gráfico horário */
  .chart-sub-legend {{
    position: absolute;
    left: 176px;
    top: 1368px;
    width: 748px;
    text-align: center;
    font-size: 22px;
    font-weight: 700;
    color: #334155;
  }}

  /* Linha de Diretriz OMS (24h) no rodapé do card esquerdo */
  .oms-row {{
    position: absolute;
    left: 122px;
    top: 1812px;
    font-size: 36px;
    font-weight: 800;
    color: #0f172a;
    white-space: nowrap;
  }}
  .oms-row span {{
    font-size: 31px;
    font-weight: 700;
    color: #1e293b;
    margin-left: 8px;
  }}

  /* Bloco normativo no card direito (substituindo 'Alertas de Saúde') */
  .right-norm-block {{
    position: absolute;
    left: 1116px;
    top: 1532px;
    width: 556px;
    color: #111827;
    font-size: 29px;
    line-height: 1.32;
  }}
  .right-norm-title {{
    font-size: 31px;
    font-weight: 800;
    color: #0f172a;
    margin-bottom: 4px;
  }}
  .right-norm-p {{
    margin-bottom: 16px;
    font-weight: 500;
  }}
  .right-norm-small {{
    font-size: 26px;
    line-height: 1.3;
    color: #1e293b;
  }}

  /* 3 Recomendações dinâmicas (preservando os 3 ícones originais do template) */
  .rec-slot {{
    position: absolute;
    top: 2138px;
    font-size: 31px;
    font-weight: 600;
    color: #111827;
    line-height: 1.24;
  }}
  .rec-1 {{ left: 230px; width: 450px; }}
  .rec-2 {{ left: 830px; width: 345px; }}
  .rec-3 {{ left: 1316px; width: 370px; }}

  /* Rodapé atualizado (sem alegação de certificação + aviso de dados preliminares) */
  .footer-text {{
    position: absolute;
    left: 0;
    right: 0;
    top: 2334px;
    text-align: center;
    font-size: 31px;
    font-weight: 700;
    color: #0f172a;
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
      <div class="iqar-text">{metrics['iqar_sub']}</div>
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
  <div class="chart-heading">{metrics['chart_heading']}</div>
  {sub_legend_html}
  <div class="oms-row">{metrics['oms_label']}<span>{metrics['horas_texto']}</span></div>

  <div class="right-norm-block">
    <div class="right-norm-title">IQAr (CONAMA 506 · MMA 2026):</div>
    <div class="right-norm-p">Calculado em médias de 24h (≥16h). Faixa Boa (N1): 0 a 15 µg/m³ (diretriz diária OMS).</div>
    <div class="right-norm-title">Episódios Críticos (CONAMA 518):</div>
    <div class="right-norm-small">Independentes do IQAr (ref. 24h: 50 / 105 / 150 µg/m³); declaração exige previsão 24h e órgão ambiental.</div>
  </div>

  <div class="rec-slot rec-1">{meta['rec1']}</div>
  <div class="rec-slot rec-2">{meta['rec2']}</div>
  <div class="rec-slot rec-3">{meta['rec3']}</div>

  <div class="footer-text">Fonte: Rede FioAres (Fiocruz / MMA / Ufopa) · Dados preliminares sujeitos à validação</div>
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

    base_img = preparar_base_adequada(is_consolidado=False)
    # Composição: o balão nasce por trás da borda direita do termômetro (X=246) e o termômetro é 100% opaco
    comp_img = Image.alpha_composite(base_img, overlay_img)

    final_img = comp_img.convert("RGB")
    salvar_imagem_segura(final_img, caminho_saida)
    print(f"[BOLETIM] Salvo com sucesso: {caminho_saida}")
    sincronizar_com_drive(caminho_saida)

def renderizar_boletim_consolidado(df_mes: pd.DataFrame, ultimo_dia_processado: str, caminho_saida: str, page=None):
    """Renderiza o boletim consolidado do mês acumulado (comparação OMS aplicada exclusivamente a dias representativos ≥16h)."""
    dt_final = datetime.strptime(ultimo_dia_processado, "%Y-%m-%d").date()
    dia_final_num = dt_final.day
    ano_mes = ultimo_dia_processado[:7]
    mes_nome = NOMES_MESES[dt_final.month - 1]
    texto_periodo = f"01 a {dia_final_num:02d} de {mes_nome} de {dt_final.year}"

    df_acum = df_mes[df_mes["Data_ISO"] <= ultimo_dia_processado].copy()
    valid_mp = df_acum[df_acum["MP25_ugm3"].notna()]

    media_acum_mp = float(valid_mp["MP25_ugm3"].mean()) if len(valid_mp) > 0 else 0.0
    temp_max_acum = float(df_acum["Temperatura_C"].max()) if df_acum["Temperatura_C"].notna().any() else 33.0

    # Estatísticas sobre dias representativos (>= 16h válidas)
    dias_rep_avgs = []
    dias_rep_iqs = []
    for dt_k, grp in valid_mp.groupby("Data_ISO"):
        if len(grp) >= 16:
            d_avg = float(grp["MP25_ugm3"].mean())
            dias_rep_avgs.append(d_avg)
            dias_rep_iqs.append(calc_iqar_mma2026(d_avg))

    num_dias_rep = len(dias_rep_avgs)
    dias_acima_oms = sum(1 for v in dias_rep_avgs if v > 15.0)
    pct_dias_oms = int(round((dias_acima_oms / max(1, num_dias_rep)) * 100)) if num_dias_rep > 0 else 0

    iqar_med_acum = calc_iqar_mma2026(media_acum_mp) if num_dias_rep > 0 else None
    iqar_min_acum = min(dias_rep_iqs) if dias_rep_iqs else 0
    iqar_max_acum = max(dias_rep_iqs) if dias_rep_iqs else 0
    meta = get_iqar_meta(iqar_med_acum, is_rep=(num_dias_rep > 0))
    iqar_sub = f"IQAr diários (≥16h): {iqar_min_acum}–{iqar_max_acum} ({meta['level']})" if num_dias_rep > 0 else "Sem dias representativos (≥16h)"

    # Máxima horária do período
    dia_pico = "--/--"
    val_pico = 0.0
    if len(valid_mp) > 0:
        row_crit = valid_mp.loc[valid_mp["MP25_ugm3"].idxmax()]
        val_pico = float(row_crit["MP25_ugm3"])
        dt_crit = datetime.strptime(str(row_crit["Data_ISO"])[:10], "%Y-%m-%d").date()
        dia_pico = f"{dt_crit.day:02d}/{dt_crit.month:02d}"

    ratio = min(1.0, max(0.12, (iqar_med_acum or 15) / 200.0))
    stem_top = 920 - int(ratio * 240)

    chart_svg = build_chart_svg_consolidado(valid_mp, dia_final_num, ano_mes=ano_mes)

    metricas = {
        "data_extenso": texto_periodo,
        "media_mp25": f"{media_acum_mp:.1f}".replace(".", ","),
        "temp_max": f"{temp_max_acum:.1f}".replace(".", ","),
        "pico_texto": f"{val_pico:.1f}".replace(".", ",") + f" µg/m³ no dia {dia_pico}",
        "oms_label": "Dias (≥16h) > 15 µg/m³:",
        "horas_texto": f"{dias_acima_oms} / {num_dias_rep} ({pct_dias_oms}%)",
        "chart_heading": "Médias Diárias de MP₂,₅ (24h):",
        "chart_sub_legend": "",
        "iqar_sub": iqar_sub,
        "meta": meta,
        "status_text": meta["status"],
        "stem_top": stem_top,
        "chart_svg": chart_svg,
        "is_consolidado": True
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

    base_img = preparar_base_adequada(is_consolidado=True)
    comp_img = Image.alpha_composite(base_img, overlay_img)

    final_img = comp_img.convert("RGB")
    salvar_imagem_segura(final_img, caminho_saida)
    print(f"[CONSOLIDADO] Salvo com sucesso: {caminho_saida}")
    sincronizar_com_drive(caminho_saida)

def main():
    parser = argparse.ArgumentParser(description="Gera boletins diários e consolidado mantendo o template_fundo.png sob as normas CONAMA 506/2024, Guia MMA 2026 e CONAMA 518/2026.")
    parser.add_argument("data", nargs="?", help="Data específica (YYYY-MM-DD), ex: 2026-12-15")
    parser.add_argument("--mes", default="2026-11", help="Mês alvo (YYYY-MM), padrão 2026-11 (Novembro - Boletim da DELL)")
    parser.add_argument("--todos", action="store_true", help="Gera todos os dias representativos (>=16h) do mês e o consolidado.")
    parser.add_argument("--so-consolidado", action="store_true", help="Gera apenas o boletim consolidado do mês.")
    parser.add_argument("--hoje", action="store_true", help="Gera o boletim do último dia fechado.")
    parser.add_argument("--sem-atualizar", action="store_true", help="Usa o dados.csv local sem disparar atualizar_dados_fioares.ps1.")
    args = parser.parse_args()

    if args.sem_atualizar:
        global API_URL
        API_URL = ""
        # Leitura direta do CSV local sem subprocesso
        with open(CSV_FALLBACK_PATH, "r", encoding="utf-8-sig") as f:
            sep = ";" if ";" in f.readline() else ","
        df = pd.read_csv(CSV_FALLBACK_PATH, sep=sep, encoding="utf-8-sig")
        df.columns = [c.strip().replace("\ufeff", "") for c in df.columns]
        if "Municipio" in df.columns:
            df = df[df["Municipio"].astype(str).str.contains("Santarém|Santarem", case=False, na=False)].copy()
        for col in df.columns:
            if df[col].dtype == object or str(df[col].dtype) == "string":
                df[col] = df[col].astype(str).str.replace("'", "").str.replace('"', '').str.strip()
        if "Data_ISO" not in df.columns and "Data" in df.columns:
            df["Data_ISO"] = pd.to_datetime(df["Data"], format="%d/%m/%Y", errors="coerce").dt.strftime("%Y-%m-%d")
        mp_col = next((c for c in df.columns if c.lower() in ("mp25_horario_ugm3", "pm25_hourly_ugm3", "mp25_ugm3")), None)
        iq_col = next((c for c in df.columns if c.lower() in ("iqar_24h", "iqar", "aqi")), None)
        t_col = next((c for c in df.columns if "temp" in c.lower()), None)
        df["MP25_ugm3"] = pd.to_numeric(df[mp_col].astype(str).str.replace(",", "."), errors="coerce") if mp_col else np.nan
        df.loc[(df["MP25_ugm3"] < 0) | (df["MP25_ugm3"] >= 2000), "MP25_ugm3"] = np.nan
        df["IQAr"] = pd.to_numeric(df[iq_col].astype(str).str.replace(",", "."), errors="coerce") if iq_col else np.nan
        df["Temperatura_C"] = pd.to_numeric(df[t_col].astype(str).str.replace(",", "."), errors="coerce") if t_col else np.nan
        df["Data_ISO"] = df["Data_ISO"].astype(str).str.slice(0, 10)
    else:
        df = obter_dados_santarem()

    if args.data:
        ano_mes = args.data.strip()[:7]
    else:
        ano_mes = args.mes.strip()[:7]

    df_mes = df[df["Data_ISO"].astype(str).str.startswith(ano_mes)].copy()
    if df_mes.empty:
        print(f"[ERRO] Nenhum dado de Santarém encontrado para {ano_mes}!")
        sys.exit(1)

    dias_disponiveis = sorted(df_mes["Data_ISO"].unique())
    print(f"[DADOS] {ano_mes} — {len(dias_disponiveis)} dias disponíveis: {dias_disponiveis[0]}..{dias_disponiveis[-1]}")

    from playwright.sync_api import sync_playwright
    launch_kwargs = {"executable_path": CHROME_PATH} if os.path.exists(CHROME_PATH) else {}

    if args.data:
        alvo = args.data.strip()
        if alvo not in dias_disponiveis:
            print(f"[ERRO] Data {alvo} não possui registros disponíveis no banco de dados!")
            sys.exit(1)
        df_dia = df_mes[df_mes["Data_ISO"] == alvo]
        saida_path = os.path.join(OUTPUT_DIR, f"boletim_{alvo}.png")
        print(f"\n[PROCESSO] Gerando boletim específico para {alvo}...")
        renderizar_boletim_dia(alvo, df_dia, saida_path)

    elif args.so_consolidado:
        dias_rep = [d for d in dias_disponiveis if df_mes[df_mes["Data_ISO"] == d]["MP25_ugm3"].notna().sum() >= 16]
        ultimo_dia = dias_rep[-1] if dias_rep else dias_disponiveis[-1]
        dt_u = datetime.strptime(ultimo_dia, "%Y-%m-%d").date()
        mes_slug = NOMES_MESES[dt_u.month - 1].lower().replace("ç", "c").replace("ã", "a")
        consolidado_path = os.path.join(OUTPUT_DIR, f"boletim_consolidado_{mes_slug}_{dt_u.year}.png")
        print(f"\n[PROCESSO] Gerando apenas o boletim consolidado de {ano_mes} até {ultimo_dia}...")
        renderizar_boletim_consolidado(df_mes, ultimo_dia, consolidado_path)

    elif args.todos:
        print(f"\n[PROCESSO] Gerando todos os dias representativos (>=16h) de {ano_mes}...")
        with sync_playwright() as p:
            browser = p.chromium.launch(**launch_kwargs)
            page = browser.new_page(viewport={"width": 1792, "height": 2400})

            dias_rep = []
            for d in dias_disponiveis:
                df_dia = df_mes[df_mes["Data_ISO"] == d]
                if df_dia["MP25_ugm3"].notna().sum() >= 16:
                    dias_rep.append(d)
                    saida_path = os.path.join(OUTPUT_DIR, f"boletim_{d}.png")
                    renderizar_boletim_dia(d, df_dia, saida_path, page=page)

            ultimo_dia = dias_rep[-1] if dias_rep else dias_disponiveis[-1]
            dt_u = datetime.strptime(ultimo_dia, "%Y-%m-%d").date()
            mes_slug = NOMES_MESES[dt_u.month - 1].lower().replace("ç", "c").replace("ã", "a")
            consolidado_path = os.path.join(OUTPUT_DIR, f"boletim_consolidado_{mes_slug}_{dt_u.year}.png")
            print(f"\n[PROCESSO] Gerando boletim consolidado de {ano_mes} até {ultimo_dia}...")
            renderizar_boletim_consolidado(df_mes, ultimo_dia, consolidado_path, page=page)

            page.close()
            browser.close()

    else:
        ontem = (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")
        if ontem not in dias_disponiveis:
            dias_rep = [d for d in dias_disponiveis if df_mes[df_mes["Data_ISO"] == d]["MP25_ugm3"].notna().sum() >= 16]
            ontem = dias_rep[-1] if dias_rep else dias_disponiveis[-1]

        print(f"\n[ROTINA] Processando fechamento do dia {ontem}...")
        with sync_playwright() as p:
            browser = p.chromium.launch(**launch_kwargs)
            page = browser.new_page(viewport={"width": 1792, "height": 2400})
            df_dia = df_mes[df_mes["Data_ISO"] == ontem]
            saida_path = os.path.join(OUTPUT_DIR, f"boletim_{ontem}.png")
            renderizar_boletim_dia(ontem, df_dia, saida_path, page=page)
            dt_u = datetime.strptime(ontem, "%Y-%m-%d").date()
            mes_slug = NOMES_MESES[dt_u.month - 1].lower().replace("ç", "c").replace("ã", "a")
            consolidado_path = os.path.join(OUTPUT_DIR, f"boletim_consolidado_{mes_slug}_{dt_u.year}.png")
            renderizar_boletim_consolidado(df_mes, ontem, consolidado_path, page=page)
            page.close()
            browser.close()

    print("\n[SUCESSO] Operação finalizada com êxito!")

if __name__ == "__main__":
    main()
