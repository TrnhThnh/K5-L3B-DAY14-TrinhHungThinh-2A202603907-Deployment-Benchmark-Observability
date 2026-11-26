# Day 14 — Mission Answers

## Part 1 — Localhost vs Production

| Hạng mục | Develop | Production | Tác động |
|---|---|---|---|
| Secrets | `OPENAI_API_KEY` và thông tin kết nối DB được ghi thẳng vào mã | `config.py` đọc cấu hình từ môi trường | Có thể thay cấu hình và luân chuyển khóa mà không cần sửa mã. |
| Chế độ debug | `DEBUG = True`, Uvicorn bật `reload=True` | `debug` đọc từ cấu hình | Có thể tắt theo dõi thay đổi file khi triển khai. |
| Logging | `ask_agent` in cả câu hỏi, câu trả lời và khóa mẫu | Log sự kiện và độ dài dữ liệu | Có thể tra cứu theo sự kiện mà tránh ghi khóa và nội dung câu hỏi. |
| Health check | Chỉ có `/` và `/ask` | Có `/health` và `/ready` | Nền tảng có thể kiểm tra tiến trình còn sống và cân bằng tải có thể kiểm tra app sẵn sàng nhận request. |
| Host và port | Cố định `localhost:8000` | Uvicorn lấy host và port từ cấu hình | Container có thể lắng nghe trên mọi interface và dùng cổng do nền tảng cấp. |
| Vòng đời | Không có lifespan handler | Dùng FastAPI lifespan cho startup và shutdown | Có chỗ đánh dấu readiness và dọn tài nguyên khi tiến trình dừng. |

### Kết quả thử local

Chạy Uvicorn từ từng thư mục tương ứng bằng `python -X utf8 -m uvicorn app:app --host 127.0.0.1 --port 8000`. Bật UTF-8 vì lần chạy đầu trả 500 khi bản develop in câu trả lời tiếng Việt qua stdout của phiên Windows.

- Develop · `POST /ask?question=Hello` → HTTP 200 · `{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}`
- Production · `GET /health` → HTTP 200 · `status: ok`
- Production · `GET /ready` → HTTP 200 · `{"ready":true}`
- Production · `POST /ask` với JSON `{"question":"Hello"}` → HTTP 200 · trả câu trả lời mock và trường `model`.

## Part 2 — Docker

1. Bản develop dùng base image `python:3.11`.
2. Thư mục làm việc trong container là `/app`.
3. Copy `requirements.txt` trước mã nguồn để Docker tái sử dụng layer cài dependencies khi chỉ sửa code.
4. `ENTRYPOINT` định nghĩa chương trình chạy khi container khởi động. `CMD` cung cấp lệnh mặc định hoặc đối số mặc định cho `ENTRYPOINT`, có thể thay khi gọi `docker run`.

| Image | Byte từ `docker image inspect` | MB thập phân |
|---|---:|---:|
| `my-agent:develop` | 1.667.788.419 | 1.667,79 |
| `my-agent:advanced` | 239.815.315 | 239,82 |

Image advanced giảm **85,62%**. Runtime dùng base slim và chỉ copy các dependency đã cài từ builder.

`Client → Nginx → FastAPI agent`. Redis và Qdrant là hai dịch vụ nội bộ mà agent phụ thuộc khi Compose khởi động.

- Container develop trả câu trả lời mock cho `POST /ask?question=Hello`.
- Qua Nginx, `GET /health` và `POST /ask` với JSON đều trả `HTTP/1.1 200 OK`.

## Part 3 — Cloud deployment

Railway lấy cấu hình build và health check từ `railway.toml`. Render khai báo web service Docker, root của service và cách cấp biến bí mật trong `render.yaml`. Cả hai trỏ health check vào `/health`. Xem [DEPLOYMENT.md](DEPLOYMENT.md) để biết trạng thái URL công khai.

Agent đang chạy trên [Render](https://k5-l3b-day14-trinhhungthinh-2a202603907.onrender.com/). Bốn kiểm tra HTTP lần lượt trả 200, 200, 401 và 200.

Cloud Build chạy bước kiểm tra trước, build Docker image rồi gắn tag theo commit.
Pipeline đẩy image lên registry và deploy đúng image có tag commit đó lên Cloud Run.
`service.yaml` minh họa cấu hình riêng cho Cloud Run, gồm concurrency 80 và tối đa 10 instance.

## Part 4 — API security

```text
Develop POST /ask thiếu API key           HTTP 401
Develop POST /ask API key đúng           HTTP 200
Production POST /auth/token              HTTP 200
Production POST /ask thiếu Bearer token  HTTP 401
Production POST /ask lượt 1–10            HTTP 200
Production POST /ask lượt 11              HTTP 429 · Retry-After: 59
```

API key xác thực bằng một khóa dùng chung. JWT có chữ ký, thời hạn và claims giúp backend kiểm tra danh tính và vai trò. Rate limiter kiểm soát số lượt gọi trong cửa sổ thời gian. Cost guard kiểm tra chi phí tích lũy trước khi gọi mock LLM rồi ghi chi phí ước tính theo token sau khi nhận kết quả.

## Part 5 — Scaling & reliability

- Liveness `/health` kiểm tra tiến trình còn hoạt động. Readiness `/ready` cho biết instance có thể nhận traffic. Khi dependency bị gián đoạn, instance có thể mất readiness trong khi liveness vẫn trả 200.
- Graceful shutdown ngừng nhận request mới, chờ request đang xử lý hoàn tất rồi giải phóng tài nguyên.
- Nếu giữ session trong RAM, mỗi replica chỉ thấy history của chính nó. Nginx phân phối request qua ba replica, còn Redis lưu session theo ID cho mọi replica cùng đọc.
- `python test_stateless.py` gửi 5 request qua 3 instance khác nhau và đọc lại đủ 10 message từ cùng một session.

## Part 6 — Production readiness

Chạy toàn bộ `python check_production_ready.py` trên Linux với Docker và Redis tạm. Image đo được **273 MB**. Request đang xử lý vẫn trả **200** khi nhận SIGTERM. Docker shutdown có exit code **0** sau **0,5 giây**.

```text
📋 Checklist Deliverable
   ✅ Dockerfile (multi-stage, < 500 MB)
   ✅ docker-compose.yml (agent + redis)
   ✅ .dockerignore
   ✅ Health check endpoint (GET /health)
   ✅ Readiness endpoint (GET /ready)
   ✅ API Key authentication
   ✅ Rate limiting
   ✅ Cost guard
   ✅ Config từ environment variables
   ✅ Structured logging
   ✅ Graceful shutdown
   ✅ Public URL ready (Railway / Render config)
Result: 12/12 tiêu chí đạt · 43/43 checks passed
🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
```

## AI log

- Yêu cầu bắt đầu làm lab. Codex đọc quy định K5, kiểm tra Python, Docker và WSL2, chạy thử hai app Part 1 và ghi lại kết quả cùng bảng so sánh. Code mẫu giữ nguyên. Kết quả trên do Codex chạy local.
- Yêu cầu hoàn thiện repo. Codex triển khai các TODO Part 6, chạy các ví dụ Docker, gateway, scaling và chấm Part 6 trên Windows và Linux. Codex chạy benchmark local, bổ sung hai tài liệu JWT và HPA vào knowledge base rồi chạy lại quality gate. Các số liệu lấy từ đầu ra thực tế.
- Yêu cầu hoàn tất minh chứng. Codex chạy lại bộ chấm đầy đủ trên Linux với Docker, xác minh bốn request Render, chụp giao diện và kết quả thử. Người nộp cung cấp ảnh Render Dashboard.
