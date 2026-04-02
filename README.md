# 🌡️ ESP32 + DHT22 – Weather & Hydration Advisory

Hệ thống đo nhiệt độ/độ ẩm từ DHT22, lấy dự báo thời tiết OpenWeatherMap, tính lượng nước uống và hiển thị cảnh báo lên LCD 16x2.

## 📁 Cấu trúc file

```
esp32_weather_project/
├── app.py                          ← Flask server (deploy Render)
├── requirements.txt                ← Dependencies
├── render.yaml                     ← Cấu hình Render
├── ESP32_Weather_Demo.ipynb        ← Jupyter Notebook demo
└── esp32_firmware/
    └── esp32_firmware.ino          ← Code Arduino cho ESP32
```

## 🚀 Hướng dẫn deploy lên Render

### Bước 1: Lấy OpenWeatherMap API Key
1. Đăng ký tại https://openweathermap.org
2. Vào **My API Keys** → tạo key mới
3. Kích hoạt **One Call API 3.0** (miễn phí 1000 lần/ngày)

### Bước 2: Deploy lên Render
1. Push toàn bộ thư mục lên GitHub
2. Vào https://render.com → **New Web Service** → kết nối repo
3. Cài đặt:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2`
4. Thêm **Environment Variable:**
   - Key: `OWM_API_KEY`
   - Value: *(API key của bạn)*
5. Click **Deploy**

Sau khi deploy, bạn sẽ có URL dạng: `https://esp32-weather-advisory.onrender.com`

## 🔌 Phần cứng ESP32

| Component | GPIO |
|-----------|------|
| DHT22 DATA | GPIO 4 |
| LCD SDA | GPIO 21 |
| LCD SCL | GPIO 22 |
| LCD VCC | 3.3V hoặc 5V |

**Thư viện Arduino cần cài:**
- `DHT sensor library` (Adafruit)
- `Adafruit Unified Sensor`
- `LiquidCrystal_I2C` (Frank de Brabander)
- `ArduinoJson` (Benoit Blanchon)

## 📡 API Endpoints

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| GET | `/` | Thông tin API |
| GET | `/health` | Kiểm tra server |
| POST | `/data` | ESP32 gửi DHT22, nhận tư vấn |
| GET | `/forecast?temp=30&hum=65` | Debug/xem dự báo |

### Ví dụ request từ ESP32:
```json
POST /data
{ "temperature": 32.5, "humidity": 65.0 }
```

### Ví dụ response:
```json
{
  "status": "ok",
  "advice": {
    "water_ml": { "1h": 150, "3h": 400, "6h": 750, "12h": 1400 },
    "rain_soon": "3h",
    "lcd": {
      "line1": "Nuoc:400ml/3h",
      "line2": "Mang ao mua!3h"
    }
  }
}
```

## 💧 Công thức tính lượng nước

```
base = 83 ml/h  (≈ 2L/ngày ÷ 24h)
+ max(0, (nhiệt_độ - 28) × 15)   # thêm khi nóng
+ 10 nếu độ_ẩm < 40%              # thêm khi khô
+ min(UV_index × 5, 50)           # thêm khi UV cao
× số_giờ → làm tròn 50ml
```

## 🌧️ Phát hiện mưa
Cảnh báo mưa khi:
- Weather ID trong khoảng 200–531 (mưa/giông/bão)
- Hoặc xác suất mưa (PoP) ≥ 40%
