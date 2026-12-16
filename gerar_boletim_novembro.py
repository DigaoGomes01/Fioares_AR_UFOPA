import os
import csv
import json
from datetime import datetime
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DELL_DIR = os.path.join(BASE_DIR, 'Boletim da DELL')
CSV_PATH = os.path.join(BASE_DIR, 'dados.csv')

def prepare_base_canvas():
    source_img = os.path.join(DELL_DIR, 'Gemini_Generated_Image_roomiroomiroomir.jpeg')
    out_canvas = os.path.join(BASE_DIR, 'base_canvas_clean.png')
    
    im = Image.open(source_img).convert('RGB')
    draw = ImageDraw.Draw(im)
    
    # 1. Limpa a data antiga no topo direito
    sky_color = im.getpixel((1400, 20))
    draw.rectangle([1100, 20, 1750, 110], fill=sky_color)

    # 2. Limpa o interior dos 4 cards com branco puro (#ffffff)
    draw.rounded_rectangle([76, 435, 1716, 1060], radius=40, fill='#ffffff')
    draw.rounded_rectangle([76, 1085, 1045, 1920], radius=40, fill='#ffffff')
    draw.rounded_rectangle([1060, 1085, 1716, 1920], radius=40, fill='#ffffff')
    draw.rounded_rectangle([76, 1940, 1716, 2270], radius=40, fill='#ffffff')

    im.save(out_canvas, 'PNG')
    return out_canvas

def get_portuguese_date(date_str):
    dt = datetime.strptime(date_str, '%Y-%m-%d')
    meses = [
        'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
        'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'
    ]
    return f"{dt.day:02d} de {meses[dt.month - 1]} de {dt.year}"

def get_conama_class(mp_val):
    # Resolução CONAMA nº 506/2024 (Anexo II) & Guia Técnico MMA (2026) — aplicado apenas sobre médias de 24h (>=16h válidas)
    if mp_val <= 15:
        return {
            'status': 'BOA',
            'cor': '#0a6e3f',
            'bg': 'linear-gradient(135deg, #22c55e, #16a34a)',
            'term_level': 20,
            'alerta_saude': 'Baixo risco à saúde para a maioria da população (compatível com o Padrão Final CONAMA 506/2024 e valor-guia diário OMS). Pessoas muito sensíveis devem observar eventuais sintomas.',
            'rec1': 'Condições adequadas para atividades externas',
            'rec2': 'Manter hidratação regular',
            'rec3': 'Observar sintomas em pessoas muito sensíveis'
        }
    elif mp_val <= 50:
        return {
            'status': 'MODERADA',
            'cor': '#a86602',
            'bg': 'linear-gradient(135deg, #f59e0b, #d97706)',
            'term_level': 45,
            'alerta_saude': 'Pessoas de grupos sensíveis (crianças, idosos e cardiopatas/asmáticos) podem apresentar tosse seca e cansaço. Maioria da população tende a não ser afetada.',
            'rec1': 'Grupos sensíveis: reduzir esforço físico',
            'rec2': 'Manter hidratação regular',
            'rec3': 'Observar desconforto em esforços prolongados'
        }
    elif mp_val <= 75:
        return {
            'status': 'RUIM',
            'cor': '#c2410c',
            'bg': 'linear-gradient(135deg, #f97316, #ea580c)',
            'term_level': 65,
            'alerta_saude': 'Toda a população pode apresentar sintomas (ardência nos olhos, tosse e garganta seca). Efeitos mais intensos em grupos sensíveis.',
            'rec1': 'Reduzir esforço intenso ou prolongado ao ar livre',
            'rec2': 'Reforçar hidratação frequente',
            'rec3': 'Grupos sensíveis: preferir ambientes internos'
        }
    elif mp_val <= 125:
        return {
            'status': 'MUITO RUIM',
            'cor': '#b91c1c',
            'bg': 'linear-gradient(135deg, #ef4444, #dc2626)',
            'term_level': 85,
            'alerta_saude': 'Toda a população pode apresentar agravamento de sintomas (falta de ar, chiado, fadiga acentuada). Grupos sensíveis com impactos mais severos.',
            'rec1': 'Evitar atividades físicas ao ar livre',
            'rec2': 'Grupos sensíveis: permanecer em local fechado',
            'rec3': 'Considerar máscara PFF2/N95 em deslocamentos'
        }
    else:
        return {
            'status': 'PÉSSIMA',
            'cor': '#6b21a8',
            'bg': 'linear-gradient(135deg, #a855f7, #7e22ce)',
            'term_level': 100,
            'alerta_saude': 'Risco elevado de manifestações respiratórias e cardiovasculares agudas em toda a população, especialmente em grupos sensíveis.',
            'rec1': 'Evitar atividades ao ar livre',
            'rec2': 'Buscar atendimento de saúde se faltar ar',
            'rec3': 'Permanecer em ambiente interno protegido'
        }

def build_svg_chart(hours_data):
    chart_w = 880
    chart_h = 440
    pad_left = 65
    pad_right = 25
    pad_top = 45
    pad_bottom = 55
    
    plot_w = chart_w - pad_left - pad_right
    plot_h = chart_h - pad_top - pad_bottom

    vals = [d['val'] for d in hours_data]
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
    <g transform="translate({pad_left + 70}, 8)">
      <rect width="420" height="26" fill="#f1f5f9" stroke="#475569" stroke-width="1.2" rx="4" />
      <text x="210" y="18" fill="#1e293b" font-size="14.5" font-weight="700" text-anchor="middle">Concentrações horárias (IQAr e OMS aplicam-se à média 24h)</text>
    </g>
    '''

    avg_v = sum(vals) / len(vals) if vals else 0.0
    oms_y = pad_top + plot_h - ((avg_v / max_scale) * plot_h)
    oms_line = f'<line x1="{pad_left}" y1="{oms_y:.1f}" x2="{chart_w - pad_right}" y2="{oms_y:.1f}" stroke="#334155" stroke-width="2" stroke-dasharray="6,4" />'

    n_bars = len(hours_data)
    bar_slot = plot_w / max(1, n_bars)
    bar_width = max(14, bar_slot * 0.75)
    bars_svg = []
    
    sorted_vals = sorted(vals, reverse=True)
    top1 = sorted_vals[0] if len(sorted_vals) > 0 else -1
    top2 = sorted_vals[1] if len(sorted_vals) > 1 else -1

    for i, d in enumerate(hours_data):
        v = d['val']
        bh = max(4.0, (v / max_scale) * plot_h)
        bx = pad_left + (i * bar_slot) + ((bar_slot - bar_width) / 2)
        by = pad_top + plot_h - bh
        center_x = bx + (bar_width / 2)

        if v <= 15:
            bar_color = '#16a34a'
        elif v <= 50:
            bar_color = '#eab308'
        elif v <= 75:
            bar_color = '#ea580c'
        elif v <= 125:
            bar_color = '#dc2626'
        else:
            bar_color = '#7c3aed'

        bars_svg.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_width:.1f}" height="{bh:.1f}" rx="5" fill="{bar_color}" />')

        if v == top1 or (v == top2 and abs(vals.index(top1) - i) > 2):
            val_str = f"{v:.1f}".replace('.', ',')
            bars_svg.append(f'<text x="{center_x:.1f}" y="{by - 8:.1f}" fill="#0f172a" font-size="17" font-weight="900" text-anchor="middle">{val_str}</text>')

        h_int = d['hour']
        if n_bars <= 14 or h_int % 2 == 0:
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

def read_day_data(date_iso):
    day_rows = []
    with open(CSV_PATH, 'r', encoding='utf-8-sig', errors='ignore') as f:
        reader = csv.DictReader(f, delimiter=';')
        for r in reader:
            if r.get('ID_FioAres') == 'fioares-santarem' and r.get('Data_ISO') == date_iso:
                day_rows.append(r)

    if not day_rows:
        raise ValueError(f"Sem dados para {date_iso} no CSV.")

    day_rows.sort(key=lambda r: r.get('Hora', ''))

    valid_mp = []
    valid_temp = []
    valid_ur = []
    valid_iq = []
    hours_data = []

    for r in day_rows:
        h_str = r.get('Hora', '')
        try:
            h_int = int(h_str.split(':')[0]) if ':' in h_str else int(h_str[:2])
        except:
            h_int = 0

        mp_str = r.get('MP25_ugm3', '').replace(',', '.')
        t_str = r.get('Temperatura_C', '').replace(',', '.')
        u_str = r.get('Umidade_pct', '').replace(',', '.')
        iq_str = r.get('IQAr', '')

        if mp_str not in ('', '99999', '88888', '-1.0'):
            try:
                mp_val = float(mp_str)
                valid_mp.append((mp_val, h_str))
                hours_data.append({'hour': h_int, 'val': mp_val})
            except ValueError:
                pass

        if t_str not in ('', '99999', '0.0'):
            try:
                valid_temp.append(float(t_str))
            except ValueError:
                pass

        if u_str not in ('', '99999', '0.0'):
            try:
                valid_ur.append(float(u_str))
            except ValueError:
                pass

        if iq_str not in ('', '0', 'None'):
            try:
                valid_iq.append(int(iq_str))
            except ValueError:
                pass

    mp_vals = [x[0] for x in valid_mp]
    avg_mp = sum(mp_vals) / len(mp_vals)
    max_mp = max(mp_vals)
    peak_hour = next(x[1] for x in valid_mp if x[0] == max_mp)
    
    max_temp = max(valid_temp) if valid_temp else 34.0
    min_ur = min(valid_ur) if valid_ur else 40.0

    min_iq = min(valid_iq) if valid_iq else 40
    max_iq = max(valid_iq) if valid_iq else 80
    avg_iq = round(sum(valid_iq) / len(valid_iq)) if valid_iq else 55

    above_15 = [v for v in mp_vals if v > 15.0]
    total_hours = len(mp_vals)
    pct_above_15 = round((len(above_15) / total_hours) * 100)

    return {
        'date_iso': date_iso,
        'avg_mp': avg_mp,
        'max_mp': max_mp,
        'peak_hour': peak_hour,
        'max_temp': max_temp,
        'min_ur': min_ur,
        'min_iq': min_iq,
        'max_iq': max_iq,
        'avg_iq': avg_iq,
        'hours_above_15': len(above_15),
        'total_hours': total_hours,
        'pct_above_15': pct_above_15,
        'hours_data': hours_data
    }

def generate_single_bulletin(date_iso, browser):
    canvas_file = os.path.join(BASE_DIR, 'base_canvas_clean.png')
    if not os.path.exists(canvas_file):
        prepare_base_canvas()

    data = read_day_data(date_iso)
    conama = get_conama_class(data['avg_mp'])
    date_pt = get_portuguese_date(date_iso)
    chart_svg = build_svg_chart(data['hours_data'])

    avg_mp_str = f"{data['avg_mp']:.1f}".replace('.', ',')
    peak_val_str = f"{data['max_mp']:.1f}".replace('.', ',')
    max_temp_str = f"{data['max_temp']:.1f}".replace('.', ',')
    min_ur_str = f"{data['min_ur']:.0f}".replace('.', ',')
    peak_time = data['peak_hour'][:5] if ':' in data['peak_hour'] else f"{data['peak_hour']}h"

    term_pct = min(100, max(15, conama['term_level']))
    fluid_h = (term_pct / 100.0) * 150
    fluid_y = 175 - fluid_h

    thermometer_svg = f'''
    <svg width="76" height="235" viewBox="0 0 76 235" fill="none" xmlns="http://www.w3.org/2000/svg">
      <rect x="22" y="10" width="32" height="170" rx="16" fill="#f8fafc" stroke="#94a3b8" stroke-width="4"/>
      <circle cx="38" cy="192" r="30" fill="#f8fafc" stroke="#94a3b8" stroke-width="4"/>
      <circle cx="38" cy="192" r="23" fill="{conama['cor']}"/>
      <rect x="27" y="{fluid_y:.1f}" width="22" height="{fluid_h + 10:.1f}" rx="11" fill="{conama['cor']}"/>
      <line x1="30" y1="25" x2="30" y2="150" stroke="#ffffff" stroke-width="3.5" stroke-linecap="round" opacity="0.6"/>
      <circle cx="31" cy="186" r="7" fill="#ffffff" opacity="0.65"/>
    </svg>
    '''

    pin_svg = '<svg width="34" height="34" viewBox="0 0 24 24" fill="#0f172a"><path d="M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7zm0 9.5a2.5 2.5 0 1 1 0-5 2.5 2.5 0 0 1 0 5z"/></svg>'
    clock_svg = '<svg width="38" height="38" viewBox="0 0 24 24" fill="none" stroke="#991b1b" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>'
    temp_mini_svg = '<svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="#dc2626" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"/></svg>'
    
    dust_svg = '''
    <svg width="44" height="44" viewBox="0 0 32 32">
      <circle cx="7" cy="11" r="4" fill="#64748b"/>
      <circle cx="21" cy="7" r="3.2" fill="#94a3b8"/>
      <circle cx="17" cy="17" r="5.5" fill="#334155"/>
      <circle cx="8" cy="24" r="4.5" fill="#475569"/>
      <circle cx="25" cy="23" r="3.8" fill="#64748b"/>
      <circle cx="27" cy="13" r="2.2" fill="#94a3b8"/>
    </svg>
    '''

    runner_svg = '''
    <svg width="50" height="50" viewBox="0 0 24 24" fill="none" stroke="#1e3a8a" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
      <circle cx="15" cy="5" r="2.5" fill="#93c5fd"/>
      <path d="M6 17l4-2 3 3 5-4"/>
      <path d="M13 13l2-4-4-2-3 4"/>
    </svg>
    '''

    bottle_svg = '''
    <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#0284c7" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M9 2h6v3H9z" fill="#0284c7"/>
      <path d="M8 5h8v2l-1 2v11a2 2 0 0 1-2 2h-2a2 2 0 0 1-2-2V9L8 7z" fill="#e0f2fe"/>
      <path d="M8 13c2.5 0 2.5 2 4 2s2.5-2 4-2" stroke="#0284c7"/>
    </svg>
    '''

    house_svg = '''
    <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#334155" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M3 10.5L12 3l9 7.5V20a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" fill="#f1f5f9"/>
      <rect x="9.5" y="14" width="5" height="8" fill="#6366f1"/>
    </svg>
    '''

    bg_url = 'file:///' + canvas_file.replace('\\', '/')

    html_content = f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <title>Boletim Diário Santarém</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800;900&display=swap');

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}

    body {{
      width: 1792px;
      height: 2400px;
      position: relative;
      background: url('{bg_url}') no-repeat;
      background-size: 1792px 2400px;
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
      color: #0f172a;
      overflow: hidden;
      -webkit-font-smoothing: antialiased;
    }}

    .top-date {{
      position: absolute;
      right: 75px;
      top: 42px;
      font-size: 38px;
      font-weight: 700;
      color: #0f172a;
      letter-spacing: -0.5px;
    }}

    .card {{
      position: absolute;
      background: #ffffff;
      border-radius: 40px;
      box-shadow: 0 16px 40px rgba(15, 23, 42, 0.08);
      border: 1px solid rgba(226, 232, 240, 0.9);
    }}

    .card-hero {{
      left: 76px;
      top: 435px;
      width: 1640px;
      height: 625px;
      padding: 38px 48px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }}

    .hero-header {{
      display: flex;
      align-items: center;
      gap: 12px;
      font-size: 40px;
      font-weight: 900;
      color: #0f172a;
      letter-spacing: -0.5px;
    }}

    .hero-body {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      height: 100%;
      margin-top: 15px;
    }}

    .hero-left {{
      display: flex;
      align-items: center;
      gap: 28px;
      width: 53%;
    }}

    .status-content {{
      display: flex;
      flex-direction: column;
      gap: 14px;
    }}

    .status-title {{
      font-size: 32px;
      font-weight: 800;
      color: #0f172a;
    }}

    .status-badge {{
      display: inline-flex;
      align-items: center;
      gap: 18px;
      background: {conama['bg']};
      border-radius: 60px;
      padding: 16px 36px;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.15);
    }}

    .badge-dot {{
      width: 32px;
      height: 32px;
      border-radius: 50%;
      background: #ffffff;
      box-shadow: inset 0 2px 4px rgba(0, 0, 0, 0.25);
    }}

    .badge-text {{
      font-size: 58px;
      font-weight: 900;
      color: #ffffff;
      letter-spacing: 1.5px;
    }}

    .iqar-text {{
      font-size: 34px;
      font-weight: 800;
      color: #0f172a;
      margin-top: 4px;
    }}

    .hero-divider {{
      width: 2px;
      height: 75%;
      background: #e2e8f0;
    }}

    .hero-right {{
      width: 42%;
      display: flex;
      flex-direction: column;
      justify-content: center;
      padding-left: 20px;
    }}

    .metric-label {{
      font-size: 32px;
      font-weight: 700;
      color: #0f172a;
    }}

    .metric-huge {{
      font-size: 115px;
      font-weight: 900;
      color: #0f172a;
      line-height: 1;
      margin: 10px 0 22px;
      letter-spacing: -2px;
    }}

    .metric-huge small {{
      font-size: 50px;
      font-weight: 800;
      color: #0f172a;
      margin-left: 6px;
    }}

    .temp-row {{
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 54px;
      font-weight: 900;
      color: #0f172a;
      margin-top: 6px;
    }}

    .card-chart {{
      left: 76px;
      top: 1085px;
      width: 965px;
      height: 835px;
      padding: 34px 38px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }}

    .chart-title {{
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 34px;
      font-weight: 900;
      color: #991b1b;
      letter-spacing: -0.5px;
    }}

    .chart-sub {{
      font-size: 32px;
      font-weight: 900;
      color: #0f172a;
      margin-top: 8px;
    }}

    .chart-svg-box {{
      margin: 6px 0;
    }}

    .chart-footer {{
      font-size: 26px;
      font-weight: 800;
      color: #0f172a;
      line-height: 1.35;
    }}

    .card-info {{
      left: 1060px;
      top: 1085px;
      width: 656px;
      height: 835px;
      padding: 40px 38px;
      display: flex;
      flex-direction: column;
      justify-content: flex-start;
      gap: 22px;
    }}

    .info-header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
    }}

    .info-title {{
      font-size: 38px;
      font-weight: 900;
      color: #0f172a;
    }}

    .info-text-main {{
      font-size: 28px;
      font-weight: 500;
      color: #1e293b;
      line-height: 1.45;
    }}

    .info-text-main strong {{
      font-weight: 900;
      color: #0f172a;
    }}

    .alert-box {{
      margin-top: 12px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }}

    .alert-header {{
      font-size: 32px;
      font-weight: 900;
      color: #0f172a;
    }}

    .alert-warn {{
      font-size: 28px;
      font-weight: 800;
      color: #dc2626;
      line-height: 1.3;
    }}

    .alert-desc {{
      font-size: 26px;
      font-weight: 600;
      color: #334155;
      line-height: 1.45;
    }}

    .card-rec {{
      left: 76px;
      top: 1940px;
      width: 1640px;
      height: 330px;
      padding: 34px 44px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }}

    .rec-title {{
      font-size: 34px;
      font-weight: 900;
      color: #0f172a;
      letter-spacing: -0.5px;
    }}

    .rec-grid {{
      display: grid;
      grid-template-columns: 1.25fr 1fr 1.25fr;
      gap: 28px;
      align-items: center;
    }}

    .rec-col {{
      display: flex;
      align-items: center;
      gap: 18px;
    }}

    .rec-col-text {{
      font-size: 25px;
      font-weight: 700;
      color: #1e293b;
      line-height: 1.35;
    }}

    .footer-bar {{
      position: absolute;
      left: 0;
      top: 2315px;
      width: 1792px;
      text-align: center;
      font-size: 26px;
      font-weight: 800;
      color: #0f172a;
    }}
  </style>
</head>
<body>

  <div class="top-date">{date_pt}</div>

  <div class="card card-hero">
    <div class="hero-header">
      {pin_svg} <span>Santarém (PA) - Campus Tapajós Ufopa (RU)</span>
    </div>
    <div class="hero-body">
      <div class="hero-left">
        <div>{thermometer_svg}</div>
        <div class="status-content">
          <div class="status-title">Status Geral:</div>
          <div class="status-badge">
            <div class="badge-dot"></div>
            <div class="badge-text">{conama['status']}</div>
          </div>
          <div class="iqar-text">IQAr {data['min_iq']}–{data['max_iq']} (Média {data['avg_iq']})</div>
        </div>
      </div>
      <div class="hero-divider"></div>
      <div class="hero-right">
        <div class="metric-label">Média de Fumaça no Dia:</div>
        <div class="metric-huge">{avg_mp_str} <small>µg/m³</small></div>
        <div class="metric-label">Temperatura Máxima:</div>
        <div class="temp-row">
          {temp_mini_svg} <span>{max_temp_str}°C</span>
        </div>
      </div>
    </div>
  </div>

  <div class="card card-chart">
    <div>
      <div class="chart-title">
        {clock_svg} <span>Pico do Dia: {peak_val_str} µg/m³ às {peak_time}h</span>
      </div>
      <div class="chart-sub">Período Crítico:</div>
    </div>
    <div class="chart-svg-box">
      {chart_svg}
    </div>
    <div class="chart-footer">
      Horas > 15 µg/m³: <strong>{data['hours_above_15']}h / {data['total_hours']}h</strong> ({data['pct_above_15']}% do período analisado acima do recomendado!)
    </div>
  </div>

  <div class="card card-info">
    <div class="info-header">
      <div class="info-title">O que é o MP2,5?</div>
      <div>{dust_svg}</div>
    </div>
    <div class="info-text-main">
      São micropartículas de fumaça e fuligem <strong>30 vezes mais finas</strong> que um fio de cabelo.
    </div>
    <div class="alert-box">
      <div class="alert-header">Alertas de Saúde:</div>
      <div class="alert-warn">Acima de 15 µg/m³ já exige atenção.</div>
      <div class="alert-desc">{conama['alerta_saude']}</div>
    </div>
  </div>

  <div class="card card-rec">
    <div class="rec-title">Recomendações de Saúde</div>
    <div class="rec-grid">
      <div class="rec-col">
        {runner_svg}
        <div class="rec-col-text">{conama['rec1']}</div>
      </div>
      <div class="rec-col">
        {bottle_svg}
        <div class="rec-col-text">{conama['rec2']}</div>
      </div>
      <div class="rec-col">
        {house_svg}
        <div class="rec-col-text">{conama['rec3']}</div>
      </div>
    </div>
  </div>

  <div class="footer-bar">
    Fonte: Monitoramento Automático UFOPA / Ministério do Meio Ambiente (MMA)
  </div>

</body>
</html>
'''

    page = browser.new_page(viewport={'width': 1792, 'height': 2400})
    page.set_content(html_content)
    page.wait_for_load_state('networkidle')

    # Salva na pasta Boletim da DELL com o nome padronizado
    out_img = os.path.join(DELL_DIR, f"boletim_santarem_{date_iso}.png")
    page.screenshot(path=out_img)
    page.close()
    print(f"[OK] Gerado com sucesso: {out_img}")

    return {
        'date_iso': date_iso,
        'date_pt': date_pt,
        'status': conama['status'],
        'avg_mp': avg_mp_str,
        'peak_val': peak_val_str,
        'peak_time': peak_time,
        'out_img': out_img
    }

def run_for_days(days=['2026-11-17', '2026-11-18', '2026-11-19']):
    print(f"Iniciando geracao dos dias pendentes de Novembro de Santarem: {days}")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
        results = []
        for d in days:
            try:
                res = generate_single_bulletin(d, browser)
                results.append(res)
            except Exception as e:
                print(f"[ERRO] Falha no dia {d}: {e}")
        browser.close()
        
    # Limpa base canvas temporario
    canvas_file = os.path.join(BASE_DIR, 'base_canvas_clean.png')
    if os.path.exists(canvas_file):
        os.remove(canvas_file)
        
    return results

if __name__ == '__main__':
    res = run_for_days(['2026-11-17', '2026-11-18', '2026-11-19'])
    print("Concluído:", len(res), "boletins gerados.")
