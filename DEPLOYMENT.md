# Day 14 — Cloud Deployment

## URL công khai

Nền tảng là Render. URL public: https://k5-l3b-day14-trinhhungthinh-2a202603907.onrender.com

Kiểm tra trên Render ngày 26/11/2026 xác nhận `GET /health` trả 200, `GET /ready` trả 200 với `{"ready":true}`, `POST /ask` thiếu key trả 401 và `POST /ask` với key hợp lệ trả 200. Giao diện Swagger tại `/docs` cũng trả 200.

## Cấu hình Render

| Mục trong Render | Giá trị |
|---|---|
| Runtime | Docker |
| Branch | Nhánh GitHub có commit chứa agent Part 6 đã hoàn thiện |
| Root Directory | `06-lab-complete` |
| Dockerfile Path | `./Dockerfile` |
| Docker Build Context Directory | `.` |
| Docker Command | Để trống để dùng `CMD` trong Dockerfile |
| Health Check Path | `/health` |

Nếu tạo bằng Blueprint, đặt Blueprint Path là `06-lab-complete/render.yaml`. Agent dùng Dockerfile trong `06-lab-complete/`. Dockerfile ở gốc repo là ví dụ Go.

Nếu `/health` trả 200 còn `/ready` trả 503, kiểm tra `REDIS_URL` trên web service. Với Render Key Value, dùng Internal URL của instance cùng region.

## Cấu hình dịch vụ

| Biến | Giá trị hoặc nguồn |
|---|---|
| `PORT` | Do nền tảng cấp |
| `ENVIRONMENT` | `production` |
| `AGENT_API_KEY` | Secret của web service |
| `REDIS_URL` | URL nội bộ của Redis |
| `RATE_LIMIT_PER_MINUTE` | Mặc định `10` |
| `DAILY_BUDGET_USD` | Mặc định `1.0` |

## Kiểm tra sau khi deploy

URL gốc mở giao diện hỏi đáp. Nhập `AGENT_API_KEY` và câu hỏi để thử agent. Swagger vẫn có tại `/docs`.

Đặt `BASE` thành URL công khai và `AGENT_API_KEY` thành khóa trong môi trường terminal. Các lệnh in riêng mã HTTP để chụp minh chứng.

```bash
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/health"
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ready"
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" -H 'Content-Type: application/json' -d '{"question":"Hello"}'
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" -H 'Content-Type: application/json' -H "X-API-Key: $AGENT_API_KEY" -d '{"question":"Hello"}'
```

Mã đã xác minh lần lượt là **200, 200, 401, 200**.

## Minh chứng

- [Render Dashboard với trạng thái Live](screenshots/dashboard.png)
- [Swagger UI của service trên Render](screenshots/running.png)
- [Kết quả bốn request HTTPS](screenshots/test.png)
