# Benchmark & Observability Report — Day 14

- **Họ tên:** Trinh Hung Thinh
- **Ngày chạy:** 26/11/2026 (GMT+7)
- **Môi trường:** Windows, Python 3.11 và Docker Desktop chạy Linux containers. Agent dùng mock LLM.

## 1. SLO

| SLI | Mục tiêu | Lý do |
|---|---:|---|
| p95 latency của `/ask` | ≤ 500 ms | Giới hạn độ trễ mà phần lớn request trải qua. |
| Tỷ lệ lỗi của `/ask` | ≤ 2% | Cho phép một lượng nhỏ lỗi mô phỏng khi có tải. |
| Accuracy trên golden dataset | 100% sau khi sửa KB | Bộ đánh giá cố định có 23 câu, CI chặn nếu còn câu trượt hoặc có regression. |

## 2. Benchmark hiệu năng local

Mỗi lượt dùng 300 request. Số liệu lấy từ [JSON gốc](reports/).

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Tỷ lệ lỗi | SLO |
|---:|---:|---:|---:|---:|---:|---|
| 1 | 3,80 | 206,2 | 248,7 | 1.711,7 | 1,33% | PASS |
| 10 | 36,67 | 206,4 | 257,6 | 1.670,4 | 0,67% | PASS |
| 50 | 101,73 | 221,1 | 398,4 | 1.755,7 | 0,67% | PASS |
| 100 | 47,75 | 559,4 | 5.565,5 | 5.848,5 | 0,67% | FAIL |

RPS tăng đến concurrency 50 rồi giảm khi tăng lên 100. Ở mức 100, p95 vượt SLO dù tỷ lệ lỗi vẫn dưới 2%. Các tiến trình Docker khác cũng chạy trên cùng máy, nên kết quả phản ánh lần đo local này.

| `MOCK_SLOW_RATE` tại concurrency 20 | Avg (ms) | p95 (ms) | p99 (ms) |
|---:|---:|---:|---:|
| 0 | 216,4 | 281,4 | 296,2 |
| 0,03 | 265,5 | 336,1 | 1.694,3 |
| 0,1 | 398,5 | 1.711,4 | 1.731,4 |

Ở mức 3%, p99 tăng lên gần 1,7 giây trong khi trung bình chỉ tăng 49,1 ms. Khi xác suất request chậm là 10%, p95 cũng tăng lên hơn 1,7 giây. Percentile cho thấy tác động lên các request ở đuôi phân phối.

## 3. Chất lượng câu trả lời

| Chỉ số | v1 | v2 | v2 sau sửa KB |
|---|---:|---:|---:|
| Accuracy | 4,35% (1/23) | 91,30% (21/23) | 100% (23/23) |
| Token trung bình mỗi câu | 56,7 | 109,1 | 113,3 |
| Tổng chi phí mô phỏng (USD) | 0,000399 | 0,000762 | 0,000787 |
| Chi phí mỗi câu đúng (USD) | 0,00039855 | 0,00003627 | 0,00003423 |
| Quality gate | FAIL | PASS | PASS |

| ID | Keyword thiếu ở v2 | Sửa trong knowledge base |
|---|---|---|
| `security-02` | token, hết hạn, chữ ký | Thêm tài liệu phân biệt JWT với API key. |
| `scaling-03` | cpu, memory, custom metrics | Thêm tài liệu mô tả nguồn metrics mà Kubernetes HPA có thể dùng. |

Retrieval tăng token và tổng chi phí, đồng thời giảm đáng kể chi phí trên mỗi câu đạt. p95 eval lần lượt là 190,7 ms, 221,4 ms và 228,7 ms. Dùng load test ở mục 2 để đánh giá latency với số request lớn hơn.

Trong CI, chạy `run_eval.py` với `--min-accuracy 1.0` và `--baseline` trỏ tới report của bản chuẩn. Bắt buộc job này thành công trước khi merge. Exit code khác 0 chặn merge khi accuracy dưới ngưỡng hoặc một câu từng đạt bị regression.

## 4. Observability

- [Grafana dưới tải](screenshots/grafana-dashboard.png)
- [Jaeger trace chậm](screenshots/jaeger-slow-trace.png)
- [Jaeger trace lỗi](screenshots/jaeger-error-trace.png)
- [Prometheus khi cả hai alert đang firing](screenshots/prometheus-alert-firing.png)

Tại thời điểm chụp Grafana, p95 `/ask` khoảng **295,2 ms** và trung bình **242,0 ms**. p99 khoảng **1.859,8 ms**, cho thấy một nhóm nhỏ request mất nhiều thời gian hơn. Nginx chia tải gần đều giữa hai instance, lần lượt **30,66** và **31,02 req/s**. Agent dùng khoảng **4.736 input token/s** và **2.474 output token/s** vì prompt gồm cả hướng dẫn, câu hỏi và context retrieval, còn câu trả lời thường ngắn hơn. Nginx trả **404** cho `/metrics`. Prometheus scrape từng agent trực tiếp trong mạng Docker.

Trace chậm `93d280390b951e9fdfd7828e1b8969a8` kéo dài **1.716,07 ms**. Span `chat mock-llm-small` chiếm **1.697,10 ms (98,9%)**. Retrieval mất **14,26 ms**.

```json
{"ts":"2026-11-26T07:42:39.349051+00:00","level":"INFO","service":"observable-agent","instance":"13847694b1f0","event":"http_request","trace_id":"93d280390b951e9fdfd7828e1b8969a8","span_id":"7743b2037da4e74a","request_id":"33c6302d2b71","method":"POST","route":"/ask","status":200,"ms":1715.1}
```

Trace lỗi `7f0836ab5fa296e1f0f7fef8720d35c1` có event `exception` ở span gọi LLM sau **93,12 ms**.

```json
{"ts":"2026-11-26T07:44:20.357239+00:00","level":"INFO","service":"observable-agent","instance":"93ca84884daf","event":"llm_error","trace_id":"7f0836ab5fa296e1f0f7fef8720d35c1","span_id":"f558d6df708004f2","request_id":"57d3ffa0f3b7","error":"Upstream LLM error: 503 Service Unavailable (mock)"}
```

`promtool test rules /p/alert_rules_test.yml` trả `SUCCESS`.

### Thí nghiệm cảnh báo

Bật đồng thời hai lỗi mô phỏng, dùng Locust tạo tải 30 user. Thời gian tính từ lúc bắt đầu áp cấu hình đến lần polling đầu tiên thấy `firing`, nên bao gồm cả thời gian Compose khởi động lại agent và chu kỳ scrape, evaluation.

| Thay đổi | Alert firing | Thời gian | Panel phản ánh |
|---|---|---:|---|
| `MOCK_ERROR_RATE=0.2` | `AgentHighErrorRate` | 101,8 giây | Error rate, do tỷ lệ HTTP 5xx vượt 5%. |
| `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` | 157,1 giây | Latency p95, do nhiều request vượt 1 giây. |

Đổi sang v1 có thể làm tụt chất lượng trong khi hạ tầng vẫn xử lý request. Dùng eval với golden dataset và so sánh với baseline để phát hiện regression.

## 5. Benchmark scaling

Locust headless chạy 100 user trong 2 phút mỗi cấu hình. Dùng `--no-deps` để lệnh chạy Locust giữ nguyên số replica đã cấu hình.

| Replica | RPS `/ask` | p50 (ms) | p95 (ms) | p99 (ms) | Lỗi / số request |
|---:|---:|---:|---:|---:|---:|
| [1](benchmark-results/scale_1_stats.csv) | 59,74 | 200 | 260 | 1.700 | 65 / 7.110 (0,91%) |
| [3](benchmark-results/scale_3_stats.csv) | 59,90 | 190 | 230 | 1.700 | 59 / 7.134 (0,83%) |

Scale từ 1 lên 3 giảm p95 khoảng 30 ms trong lần đo này. RPS tăng khoảng 0,3%, còn p99 vẫn ở 1.700 ms. Kịch bản 100 user có thời gian nghỉ giữa các request, và tail latency vẫn phụ thuộc chủ yếu vào thời gian phản hồi mô phỏng của LLM.

## 6. Kết luận

1. p99 phát hiện request chậm ngay cả khi p95 và trung bình còn trong ngưỡng.
2. Eval phát hiện suy giảm chất lượng mà metrics hạ tầng khó phát hiện. Theo dõi cả accuracy và chi phí mỗi câu đúng.
3. Trace và log liên kết bằng `trace_id` cho thấy phần lớn thời gian của request chậm thuộc về span gọi LLM.

Khi đưa lên production, đo thêm lỗi và latency từ phía Nginx để thấy 502/504 ở tầng proxy, đồng thời chạy eval theo lịch để phát hiện thay đổi chất lượng.
