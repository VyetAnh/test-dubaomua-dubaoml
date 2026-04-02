
from flask import Flask, request, jsonify
import requests
from datetime import datetime
import os

app = Flask(__name__)

# === CẤU HÌNH ===
OWM_API_KEY = os.environ.get("OWM_API_KEY", "YOUR_OPENWEATHERMAP_API_KEY")
DEFAULT_LAT = 21.0285
DEFAULT_LON = 105.8542


def get_weather_forecast(lat=DEFAULT_LAT, lon=DEFAULT_LON):
    """Lấy dự báo thời tiết FREE (3h/lần)"""
    url = (
        f"https://api.openweathermap.org/data/2.5/forecast"
        f"?lat={lat}&lon={lon}"
        f"&appid={OWM_API_KEY}&units=metric&lang=vi"
    )
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    return resp.json()


def calc_water(hours, temp, humidity, uvi):
    base_per_hour = 83
    temp_bonus = max(0, (temp - 28) * 15)
    humid_bonus = 10 if humidity < 40 else 0
    uvi_bonus = min(uvi * 5, 50)
    per_hour = base_per_hour + temp_bonus + humid_bonus + uvi_bonus
    total = per_hour * hours
    return int(round(total / 50.0) * 50)


def analyze_forecast(data, temp_c, humidity):
    """Phân tích dự báo từ /forecast"""
    hourly = data.get("list", [])   # ❗ sửa từ hourly → list

    forecasts = {}

    mapping = {
        "1h": 1,   # ~3h
        "3h": 1,
        "6h": 2,
        "12h": 4
    }

    for key, idx in mapping.items():
        if idx < len(hourly):
            item = hourly[idx]
            wlist = item.get("weather", [{}])

            forecasts[key] = {
                "temp": round(item.get("main", {}).get("temp", temp_c), 1),
                "humidity": item.get("main", {}).get("humidity", humidity),
                "weather_id": wlist[0].get("id", 800),
                "weather_desc": wlist[0].get("description", ""),
                "pop": item.get("pop", 0),
                "uvi": 0,  # ❗ forecast free không có uvi
            }

    if not forecasts:
        forecasts = {
            "1h":  {"temp": temp_c, "humidity": humidity, "weather_id": 800, "weather_desc": "N/A", "pop": 0, "uvi": 0},
            "3h":  {"temp": temp_c, "humidity": humidity, "weather_id": 800, "weather_desc": "N/A", "pop": 0, "uvi": 0},
            "6h":  {"temp": temp_c, "humidity": humidity, "weather_id": 800, "weather_desc": "N/A", "pop": 0, "uvi": 0},
            "12h": {"temp": temp_c, "humidity": humidity, "weather_id": 800, "weather_desc": "N/A", "pop": 0, "uvi": 0},
        }

    water_ml = {}
    for key, f in forecasts.items():
        h = int(key.replace("h", ""))
        water_ml[key] = calc_water(h, f["temp"], f["humidity"], f["uvi"])

    rain_warnings = {}
    for key, f in forecasts.items():
        wid = f["weather_id"]
        pop = f["pop"]
        is_rain = (200 <= wid <= 531) or (pop >= 0.4)
        rain_warnings[key] = {
            "rain": is_rain,
            "probability_pct": round(pop * 100),
            "description": f["weather_desc"],
        }

    rain_soon = next(
        (k for k in ["1h", "3h", "6h", "12h"] if rain_warnings[k]["rain"]),
        None
    )

    n = len(forecasts)
    avg_temp = round(sum(f["temp"] for f in forecasts.values()) / n, 1)
    avg_hum  = round(sum(f["humidity"] for f in forecasts.values()) / n, 1)
    avg_uvi  = 0

    lcd_line1 = f"Nuoc:{water_ml['3h']}ml/3h"

    if rain_soon:
        lcd_line2 = f"Mang ao mua!{rain_soon}"
    elif avg_temp >= 35:
        lcd_line2 = f"Nong! UV:{avg_uvi}"
    elif avg_hum < 40:
        lcd_line2 = "Kho! Uong nhieu!"
    else:
        lcd_line2 = f"OK {avg_temp}C {avg_hum}%"

    return {
        "water_ml": water_ml,
        "rain_warning": rain_warnings,
        "rain_soon": rain_soon,
        "forecasts": forecasts,
        "avg": {"temp": avg_temp, "humidity": avg_hum, "uvi": avg_uvi},
        "lcd": {
            "line1": lcd_line1[:16],
            "line2": lcd_line2[:16],
        },
    }


@app.route("/", methods=["GET"])
def index():
    return jsonify({
        "service": "ESP32 Weather & Hydration Advisory API",
        "version": "1.0"
    })


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "utc": datetime.utcnow().isoformat()})


@app.route("/data", methods=["POST"])
def receive_data():
    body = request.get_json(silent=True) or {}

    try:
        temp = float(body.get("temperature", 30))
        hum  = float(body.get("humidity", 60))
        lat  = float(body.get("lat", DEFAULT_LAT))
        lon  = float(body.get("lon", DEFAULT_LON))
    except:
        return jsonify({"error": "Dữ liệu không hợp lệ"}), 400

    try:
        forecast_data = get_weather_forecast(lat, lon)
    except Exception as e:
        return jsonify({"error": str(e)}), 503

    advice = analyze_forecast(forecast_data, temp, hum)

    return jsonify({
        "status": "ok",
        "sensor": {"temperature": temp, "humidity": hum},
        "advice": advice,
        "timestamp": datetime.utcnow().isoformat(),
    })


@app.route("/forecast", methods=["GET"])
def forecast_debug():
    try:
        lat  = float(request.args.get("lat", DEFAULT_LAT))
        lon  = float(request.args.get("lon", DEFAULT_LON))
        temp = float(request.args.get("temp", 30))
        hum  = float(request.args.get("hum", 60))

        data = get_weather_forecast(lat, lon)
        return jsonify(analyze_forecast(data, temp, hum))

    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
