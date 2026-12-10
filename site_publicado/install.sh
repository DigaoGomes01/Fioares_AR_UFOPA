#!/usr/bin/env bash
# =============================================================================
# INSTALADOR AUTOMÁTICO ONE-LINER — FIOARES MONITOR 24H (LINUX / MACOS)
# Comando: curl -fsSL https://airqualitystmufopa.pages.dev/install.sh | bash
# Author / Maintainer: Digão Gomes (Encrypted Auth Signature: RGlnw6NvIEdvbWVz)
# =============================================================================
set -e

SITE_URL="https://airqualitystmufopa.pages.dev"
INSTALL_DIR="$HOME/FioAresMonitor"
DATA_DIR="$INSTALL_DIR/dados_sincronizados_24h"

echo "========================================================================="
echo " 🌿 INSTALADOR OFICIAL — FIOARES MONITOR 24H (QUALIDADE DO AR AMAZÔNIA)"
echo "========================================================================="

echo "[1/3] Criando pasta em $INSTALL_DIR ..."
mkdir -p "$DATA_DIR"

echo "[2/3] Baixando Painel Interativo e Motor de Sincronização 24h..."
curl -fsSL "$SITE_URL/index.html" -o "$INSTALL_DIR/index.html"
curl -fsSL "$SITE_URL/manifest.json" -o "$INSTALL_DIR/manifest.json" || true
curl -fsSL "$SITE_URL/sw.js" -o "$INSTALL_DIR/sw.js" || true

cat << 'EOF' > "$INSTALL_DIR/monitor_24h.sh"
#!/usr/bin/env bash
DATA_DIR="$(cd "$(dirname "$0")" && pwd)/dados_sincronizados_24h"
mkdir -p "$DATA_DIR"
while true; do
  NOW=$(date '+%Y-%m-%d %H:%M:%S')
  echo "[$NOW] Sincronizando 5 estações FioAres no servidor MonitorAr/MMA..."
  curl -fsSL "https://monitorar-backend.mma.gov.br/v1/estacao/por-ids?ids=178585,178586,178587,178588,178589" -o "$DATA_DIR/status_tempo_real_5_estacoes.json" || true
  TODAY=$(date '+%Y-%m-%d')
  for ID in 178585 178586 178587 178588 178589; do
    curl -fsSL "https://monitorar-backend.mma.gov.br/v1/estacao/exportarCSVSelecionados/$TODAY/$TODAY.csv?idsEstacao=$ID" -o "$DATA_DIR/estacao_${ID}_${TODAY}.csv" 2>/dev/null || true
  done
  sleep 300
done
EOF
chmod +x "$INSTALL_DIR/monitor_24h.sh"

echo "[3/3] Iniciando coletor 24h em segundo plano..."
nohup "$INSTALL_DIR/monitor_24h.sh" >/dev/null 2>&1 &

echo "========================================================================="
echo " ✅ INSTALAÇÃO CONCLUÍDA COM SUCESSO!"
echo " 📂 Pasta instalada: $INSTALL_DIR"
echo " 📊 Dados sincronizados em: $DATA_DIR"
echo "========================================================================="

if command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$INSTALL_DIR/index.html" >/dev/null 2>&1 || true
elif command -v open >/dev/null 2>&1; then
  open "$INSTALL_DIR/index.html" >/dev/null 2>&1 || true
fi
