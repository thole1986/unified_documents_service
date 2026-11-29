# Kết nối observability với stack Docker hiện có

Backend phục vụ metrics Prometheus tại `/metrics`. Backend và hai mock gửi
traces OTLP/HTTP đến APM Server khi có cấu hình endpoint. Log ứng dụng là JSON
trên stdout, xem bằng Docker Compose. Logstash có thể nhận log qua một
shipper như Filebeat nếu bạn cấu hình riêng luồng thu thập.

## Chạy hai Compose project trên cùng network

Chạy các lệnh sau từ thư mục dự án Unified Documents. Giữ stack observability
đang chạy trong thư mục riêng.

```powershell
docker network inspect resources_es-net
docker compose -f compose.yaml -f compose.test.yaml -f compose.observability.yaml -f compose.mock-observability.yaml config --quiet
docker compose -f compose.yaml -f compose.test.yaml -f compose.observability.yaml -f compose.mock-observability.yaml up -d --build
```

Để chạy observability chỉ cho backend, dùng `compose.yaml` với `compose.observability.yaml`. Bộ bốn file ở trên dùng khi demo cả hai mock.

Các override kết nối cả ba service với `resources_es-net`. Prometheus nhìn thấy
backend qua alias `unified-documents-backend`; OTLP gửi tới
`http://apm-server:8200/v1/traces`. Nếu APM Server bật xác thực intake,
đặt `OTEL_EXPORTER_OTLP_TRACES_HEADERS` trong môi trường local trước khi chạy
Compose, theo cú pháp `Authorization=ApiKey%20<key>` hoặc
`Authorization=Bearer%20<token>` tương ứng. Giữ giá trị này ngoài Git.
Biến `apm-server.api_key.enabled` trong stack không tự cấp key.

Nếu chạy bằng Python trên host, đặt
`$env:OTEL_EXPORTER_OTLP_TRACES_ENDPOINT = 'http://127.0.0.1:8200/v1/traces'`
trước khi khởi động từng process và dùng `--no-access-log` cho cả ba
Uvicorn process để tránh ghi VIN từ URL. Với cách này, Prometheus trong Docker
Desktop scrape `host.docker.internal:8000` nếu backend lắng nghe trên interface
mà Docker truy cập được. Ưu tiên cách dùng network Compose ở trên.

## Prometheus và Grafana

Thêm job dưới `scrape_configs` trong file `prometheus/prometheus.yml`
của stack bên ngoài. Giữ các job hiện có.

```yaml
  - job_name: unified-documents
    metrics_path: /metrics
    static_configs:
      - targets: ['unified-documents-backend:8000']
```

Reload cấu hình qua endpoint lifecycle đang bật trong stack của bạn:

```powershell
curl.exe -f -X POST http://127.0.0.1:9090/-/reload
curl.exe -f http://127.0.0.1:8000/metrics
```

Mở `http://localhost:9090/targets` và kiểm tra job có trạng thái **UP**.
Trong Grafana ở `http://localhost:3001`, thêm datasource Prometheus với URL
`http://prometheus:9090` nếu chưa có. Các truy vấn dưới đây dùng được trong
Explore hoặc khi tạo panel.

| Panel | PromQL |
|---|---|
| Tốc độ tìm kiếm theo kết quả | `sum by (outcome) (rate(documents_searches_total[5m]))` |
| Số retry theo nguồn | `sum by (provider) (increase(documents_provider_retries_total[5m]))` |
| Tỷ lệ kết quả partial | `sum(rate(documents_searches_total{outcome="PARTIAL"}[5m])) / sum(rate(documents_searches_total[5m]))` |
| P95 latency (giây) | `histogram_quantile(0.95, sum by (le) (rate(documents_search_duration_seconds_bucket[5m])))` |
| Số lần gọi upstream theo nguồn/kết quả | `sum by (provider, outcome) (increase(documents_provider_attempts_total[5m]))` |

Counter theo nhãn có thể chưa xuất hiện trước khi phát sinh sự kiện.
Gửi vài request và đợi ít nhất hai lần scrape trước khi đọc truy vấn dùng rate.

## Gọi API và đối chiếu log, metrics, trace

```powershell
curl.exe -i http://127.0.0.1:8000/api/v1/vehicles/1HGCM82633A004352/documents
docker compose -f compose.yaml -f compose.test.yaml -f compose.observability.yaml -f compose.mock-observability.yaml logs --since 5m backend sales service
```

Dùng header `X-Request-ID` để tìm dòng JSON của backend và hai mock.
Các dòng có cùng `trace_id`. Trong Kibana ở `http://localhost:5601`, mở
**Observability → APM**, tìm service `unified-documents-backend` và chọn
trace của lượt tìm kiếm. Trace gồm span tìm kiếm, hai nhánh `provider.call`,
các span `provider.attempt` và span `mock.documents` của mỗi nguồn.

Nếu có metrics nhưng chưa thấy trace, xem log `apm-server` từ thư mục stack
observability. Kiểm tra DNS/network, endpoint `/v1/traces`, quyền intake nếu
exporter báo 401/403, và Elasticsearch output nếu APM nhận được dữ liệu nhưng
Kibana chưa hiển thị. Nếu có lỗi kết nối từ container, kiểm tra APM Server
đang lắng nghe trên interface container; có thể cấu hình
`-E apm-server.host=0.0.0.0:8200` trong stack APM.

Cấu hình này dành cho demo local. Vì Elasticsearch trong stack mẫu tắt bảo
mật, chỉ publish các cổng cần truy cập từ host và bind về `127.0.0.1`.
Không bật access log cho các route chứa VIN khi kiểm tra redaction.

Danh sách query đầy đủ: [PromQL cho Grafana](GRAFANA_PROMQL.md).
