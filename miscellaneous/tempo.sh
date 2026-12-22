#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
set -a
source "$SCRIPT_DIR/../.env"
set +a

CITY="Ribeirao%20Preto,BR"
API_KEY="$OPENWEATHER"

curl -s "https://api.openweathermap.org/data/2.5/weather?q=${CITY}&units=metric&lang=pt_br&appid=${API_KEY}" |
  jq -r '
  "Cidade: \(.name)",
  "Temperatura: \(.main.temp) °C",
  "Sensação Térmica: \(.main.feels_like) °C",
  "Máx.: \(.main.temp_max) °C",
  "Min.: \(.main.temp_min) °C",
  "Umidade: \(.main.humidity) %",
  "Vento: \(.wind.speed) m/s",
  "Descrição: \(.weather[0].description)"
'