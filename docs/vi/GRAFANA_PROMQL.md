# Query Grafana cho Unified Documents

Trong Grafana, vào **Explore → Prometheus → Code** và dán một query.
Giữ lọc `job="unified-documents"` để tránh đếm trùng khi hai job scrape
cùng backend. Xem [hướng dẫn tích hợp](HUONG_DAN_TICH_HOP.md) để cấu hình datasource.

| Muốn xem | PromQL | Cách đọc |
|---|---|---|
| Scrape backend | `up{job="unified-documents"}` | 1 là scrape thành công, 0 là thất bại. |
| Tổng tìm kiếm theo kết quả | `sum by (outcome) (documents_searches_total{job="unified-documents"})` | Tích lũy từ lúc backend khởi động. |
| Số lượt tìm kiếm trong 15 phút | `sum by (outcome) (increase(documents_searches_total{job="unified-documents"}[15m]))` | Hợp khi demo bằng vài lần curl. |
| Tốc độ tìm kiếm | `sum by (outcome) (rate(documents_searches_total{job="unified-documents"}[5m]))` | Request/giây. |
| P95 tìm kiếm | `histogram_quantile(0.95, sum by (le) (rate(documents_search_duration_seconds_bucket{job="unified-documents"}[5m])))` | Đơn vị giây. |
| P95 theo nguồn | `histogram_quantile(0.95, sum by (le, provider) (rate(documents_provider_duration_seconds_bucket{job="unified-documents"}[5m])))` | Gồm thời gian retry và chờ của lượt xử lý nguồn. |
| Lượt xử lý mỗi nguồn | `sum by (provider, outcome) (increase(documents_provider_calls_total{job="unified-documents"}[15m]))` | Một lượt mỗi nguồn, tính cả lượt bị breaker chặn. |
| Số attempt upstream | `sum by (provider, outcome) (increase(documents_provider_attempts_total{job="unified-documents"}[15m]))` | Mỗi lần thử gọi upstream được tính riêng. |
| Retry lên lịch | `sum by (provider) (increase(documents_provider_retries_total{job="unified-documents"}[15m]))` | Retry có thể bị hủy trước khi attempt tiếp theo chạy. |
| Breaker chặn bao nhiêu lượt | `sum by (provider) (increase(documents_provider_calls_total{job="unified-documents",outcome="PROVIDER_CIRCUIT_OPEN"}[15m]))` | Tách theo nguồn. |
| Attempt đang chạy | `documents_provider_inflight{job="unified-documents"}` | Giá trị tại lúc scrape. |
| Trạng thái breaker | `documents_provider_breaker_state{job="unified-documents"}` | 0 CLOSED, 1 OPEN, 2 HALF_OPEN. |

## Tỷ lệ PARTIAL

Dùng đơn vị **Percent (0–100)**:

```promql
100 * sum(increase(documents_searches_total{job="unified-documents",outcome="PARTIAL"}[15m]))
/ sum(increase(documents_searches_total{job="unified-documents"}[15m]))
```

## Đọc trạng thái breaker

Dùng **State timeline**, legend `{{provider}}` và ánh xạ 0 → CLOSED,
1 → OPEN, 2 → HALF_OPEN. Sau cooldown 30 giây, request tìm kiếm tiếp theo
mới thử probe. Nếu probe thành công, lần scrape sau thấy CLOSED.
Trạng thái HALF_OPEN có thể diễn ra giữa hai lần scrape.

## Khi gặp No data

- Chạy `up{job="unified-documents"}` trước để kiểm tra scrape.
- Chọn **Code** khi dán PromQL. Trong **Builder**, ô **Metric** chỉ nhận tên metric.
- Các series như `PARTIAL` hoặc retry có thể chỉ xuất hiện sau khi có sự kiện.
- `rate()` và `increase()` cần ít nhất hai mẫu trong cửa sổ. Khi demo,
  đợi có một mẫu ban đầu, gọi API rồi đợi lần scrape kế tiếp.
  `increase()` có thể trả số lẻ do cách Prometheus ước lượng.
