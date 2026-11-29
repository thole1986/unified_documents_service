# Hướng dẫn chạy và kiểm thử Unified Document Viewer

Hướng dẫn này dùng PowerShell trên Windows, chạy từ thư mục gốc của dự án.
Bản demo Phase 5 có backend và hai mock API Sales, Service. Có thể thử bằng
Swagger UI hoặc dòng lệnh. Bản demo chạy local, dùng dữ liệu giả và không có xác thực.

## 1. Chạy bằng Python

Cần Python 3.12 và `uv`. Nếu đã có `.venv` dùng Python 3.12, dùng lại môi trường đó.
Nếu chưa có, tạo bằng `uv venv --python 3.12`.

```powershell
.\.venv\Scripts\python.exe --version
uv pip install --python .\.venv\Scripts\python.exe -r requirements-dev.txt
```

Mở ba terminal PowerShell tại thư mục gốc. Chạy mỗi lệnh ở một terminal và giữ
process đang chạy. Bấm `Ctrl+C` trong từng terminal khi muốn dừng.

**Terminal 1 · Sales trên cổng 8001**

```powershell
$env:MOCK_MODE = 'normal'
.\.venv\Scripts\python.exe -m uvicorn sales:create_app --factory --app-dir mock-services --port 8001
```

**Terminal 2 · Service trên cổng 8002**

```powershell
$env:MOCK_MODE = 'normal'
.\.venv\Scripts\python.exe -m uvicorn service:create_app --factory --app-dir mock-services --port 8002
```

**Terminal 3 · Backend trên cổng 8000**

```powershell
$env:SALES_URL = 'http://127.0.0.1:8001'
$env:SERVICE_URL = 'http://127.0.0.1:8002'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000 --no-access-log
```

## 2. Chạy bằng Docker Compose

Mở Docker Desktop và đợi Docker Engine chạy. Nếu đã chạy backend bằng Python,
dừng nó trước để giải phóng cổng 8000.

```powershell
docker compose -f compose.yaml -f compose.test.yaml config --quiet
docker compose -f compose.yaml -f compose.test.yaml up --build
```

Các lệnh trên chạy backend cùng hai mock. Nếu chỉ chạy backend, dùng `docker compose up --build` và đặt `SALES_URL`/`SERVICE_URL` tới các upstream mà container truy cập được. Hai chế độ dùng chung cổng 8000, hãy dừng stack cũ trước khi chuyển.

Backend vẫn ở `http://127.0.0.1:8000`. Hai mock chỉ nằm trong mạng nội bộ
Compose, nên các lệnh gọi trực tiếp cổng 8001 và 8002 bên dưới dành cho cách
chạy bằng Python. Dùng `docker compose -f compose.yaml -f compose.test.yaml ps` để xem trạng thái,
`docker compose -f compose.yaml -f compose.test.yaml logs backend sales service` để xem log và
`docker compose -f compose.yaml -f compose.test.yaml down` để dừng stack.

Cấu hình Compose đã được kiểm tra. Build và chạy container trên máy local
còn cần xác minh với Docker Engine đang hoạt động.

## 3. Gọi API và chạy smoke test end-to-end

Mở một terminal PowerShell mới. `curl.exe -i` hiển thị cả HTTP status và
headers, kể cả khi API trả 422 hoặc 503.

```powershell
$base = 'http://127.0.0.1:8000'
$demo = '1HGCM82633A004352'
$empty = '1HGCM82633A004353'
$vehicles = "$base/api/v1/vehicles"

curl.exe -i "$base/health/live"
curl.exe -i "$base/health/ready"
curl.exe -i "$vehicles/$demo/documents"
curl.exe -i "$vehicles/$empty/documents"
curl.exe -i "$vehicles/invalid/documents"
```

| Lời gọi | Kết quả mong đợi khi cả hai mock chạy ở chế độ normal |
|---|---|
| `/health/live` | 200, `status: ok` |
| `/health/ready` | 200, `status: ready`. Chỉ kiểm tra backend đã khởi tạo. |
| VIN demo | 200, `COMPLETE`, 4 tài liệu từ `SALES` và `SERVICE` |
| VIN rỗng | 200, `COMPLETE`, `total: 0`, cả hai nguồn `EMPTY` |
| VIN sai | 422, không gọi upstream |

Có thể mở Swagger UI tại [localhost:8000/docs](http://127.0.0.1:8000/docs),
chọn `GET /api/v1/vehicles/{vin}/documents` rồi chọn **Try it out**.

Muốn kiểm tra dữ liệu từng nguồn khi chạy bằng Python:

```powershell
curl.exe -i "http://127.0.0.1:8001/sales/v1/vehicles/$demo/documents"
curl.exe -i "http://127.0.0.1:8002/service/v1/vehicles/$demo/documents"
```

Trong phản hồi tổng hợp, `documents` có ID dạng `sales:001` hoặc
`service:001`. Mảng `providers` cho biết trạng thái từng nguồn, số tài liệu
và mã lỗi. Nguồn thất bại có `document_count: null`; nguồn thành công nhưng
rỗng có `document_count: 0`. Có thể dùng `X-Request-ID` để đối chiếu với
`request_id` trong body.

## 4. Kiểm tra lỗi, retry và circuit breaker

Dùng ba terminal chạy Python ở mục 1. Để đổi chế độ của một mock, dừng
process đó bằng `Ctrl+C`, đặt biến môi trường rồi chạy lại lệnh Uvicorn
của đúng mock trong cùng terminal.

```powershell
$env:MOCK_ENV = 'dev'
$env:MOCK_MODE = 'unavailable'
# Chạy lại lệnh Uvicorn của mock cần đổi chế độ.
```

Đặt `MOCK_MODE = 'normal'` và chạy lại mock để khôi phục. Để thử từng
kịch bản độc lập, khởi động lại backend trước kịch bản mới để xóa trạng
thái breaker. Sau mỗi lần đổi chế độ, gọi lại:

```powershell
curl.exe -i "$vehicles/$demo/documents"
```

| Kịch bản | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Mất một nguồn | Sales `unavailable`, Service `normal` | 200 `PARTIAL`, 2 tài liệu Service |
| Một nguồn rỗng, nguồn kia lỗi | Sales `unavailable`, Service `normal`, gọi VIN rỗng | 200 `PARTIAL`, 0 tài liệu |
| Mất cả hai nguồn | Cả hai `unavailable` | 503 `UNAVAILABLE`, cùng cấu trúc phản hồi tổng hợp |
| Retry phục hồi | Khởi động Sales với `flaky`, giữ Service `normal` | Lần gọi upstream đầu tiên tới Sales trả 503, lần thử tiếp theo trả 200. Backend trả 200 `COMPLETE`, 4 tài liệu. |
| Upstream trả 429 | Sales `rate_limited`, Service `normal` | 200 `PARTIAL`. Backend không retry 429. |
| Payload sai | Sales `invalid_schema`, Service `normal` | 200 `PARTIAL`, Sales báo `PROVIDER_INVALID_PAYLOAD`. |
| Upstream quá chậm | Sales `slow`, Service `normal` | 200 `PARTIAL`, Sales `TIMEOUT`. |

Để nhìn thấy retry trong log Sales ở kịch bản `flaky`, giữ access log của mock
đang bật như lệnh ở mục 1. Gọi endpoint tổng hợp ngay sau khi khởi động Sales.
Nếu gọi thẳng endpoint Sales trước, lần lỗi đầu tiên đã được dùng.

### Các mock mode và cách đổi trong Docker

| Mode | Mock trả về | Backend xử lý |
|---|---|---|
| `normal` | 200, VIN demo có 2 tài liệu mỗi nguồn, VIN lạ trả danh sách rỗng | Nguồn `SUCCESS` hoặc `EMPTY`. |
| `empty` | 200, mọi VIN đều trả danh sách rỗng | Nguồn `EMPTY`, vẫn tính là thành công. |
| `slow` | Chờ 1,5 giây rồi phản hồi như `normal` | Với cấu hình mặc định, backend hết thời gian đọc và có thể retry trước khi trả `TIMEOUT`. |
| `unavailable` | Luôn trả 503 | Retry trong deadline. Lỗi kéo dài có thể mở breaker. |
| `flaky` | Request đầu tiên sau khi khởi động trả 503, các request sau chạy bình thường | Dùng để demo retry phục hồi. |
| `rate_limited` | 429, có `Retry-After: 1` | Nguồn thất bại, backend không retry 429. |
| `invalid_schema` | 200 với JSON sai contract | Nguồn thất bại với `PROVIDER_INVALID_PAYLOAD`, không retry. |

Với Docker Compose, sửa `.env` tại thư mục gốc. Ví dụ để thử Sales lỗi
trong khi Service vẫn bình thường:

```dotenv
MOCK_ENV=dev
SALES_MOCK_MODE=unavailable
SERVICE_MOCK_MODE=normal
```

```powershell
docker compose -f compose.yaml -f compose.test.yaml up -d --force-recreate sales
```

Đổi tương tự với `SERVICE_MOCK_MODE` và target `service`. Nếu đang chạy
observability, giữ nguyên danh sách file `-f` của stack khi tạo lại mock.
Các mode khác `normal` chỉ chạy với `MOCK_ENV=dev` hoặc `test`. Tên đúng là
`flaky`; ghi nhầm `flasky` khiến mock không khởi động. Để reset kịch bản
`flaky`, tạo lại mock và gọi qua backend trước khi gọi trực tiếp mock.

Khi xem mảng `providers`, các trạng thái phía backend gồm `SUCCESS`,
`EMPTY`, `TIMEOUT`, `FAILED`, `OVERLOADED` và `CIRCUIT_OPEN`. Đây là
kết quả xử lý của từng nguồn, còn trạng thái tổng hợp là `COMPLETE` /
`PARTIAL` / `UNAVAILABLE`. Xem trạng thái breaker và số retry trong
[Danh sách query Grafana](GRAFANA_PROMQL.md).

### Kiểm tra breaker mở và phục hồi

1. Khởi động lại backend, đưa Sales về `unavailable` và giữ Service ở `normal`.
2. Gửi 6 lượt tìm kiếm liên tiếp. Năm lượt đầu làm Sales thất bại và lượt thứ
   sáu phải báo `CIRCUIT_OPEN` cho Sales. Service vẫn trả tài liệu.

   ```powershell
   1..6 | ForEach-Object {
       $r = Invoke-RestMethod "$vehicles/$demo/documents"
       $r.providers | Select-Object source, status, error_code
   }
   ```

3. Chuyển Sales về `normal` và chạy lại riêng Sales. Giữ nguyên backend
   để bảo toàn trạng thái breaker.
4. Chờ ít nhất 30 giây kể từ lúc breaker mở, rồi gọi lại endpoint tổng hợp.
   Probe thành công sẽ đưa breaker về CLOSED và phản hồi trở lại `COMPLETE`.

## 5. Chạy test tự động

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest -q tests/test_search.py tests/test_resilience.py
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy app mock-services tests
```

Bộ pytest kiểm tra contract của mock, kết quả tổng hợp, đồng thời bằng tín hiệu
đồng bộ, retry, breaker và bulkhead. Test tự động chạy trong process với
transport giả lập hoặc ASGI. Dùng mục 3 và 4 để kiểm tra qua HTTP thật giữa ba
process.

Nếu không kết nối được backend, kiểm tra terminal Uvicorn và cổng 8000. Nếu
backend trả `PARTIAL` khi cả hai mock lẽ ra đang ở chế độ normal, xem
`providers` rồi kiểm tra cổng và biến `SALES_URL`/`SERVICE_URL`. Nếu mock báo
lỗi khi khởi động ở chế độ mô phỏng, kiểm tra `MOCK_ENV` đã được đặt là
`dev` hoặc `test` trong đúng terminal.

## 6. Chạy pytest trong Docker riêng

```powershell
docker compose -f compose.test.yaml run --build --rm tests
```

Stack test dùng `Dockerfile.test` và chỉ chạy pytest. Bộ test dùng ASGI và
transport giả lập, nên container test chạy không cần mạng và không cần
backend, Sales, Service hoặc stack observability đang hoạt động. Muốn
kiểm tra qua HTTP giữa các process thật, dùng mục 3 và 4.

## 7. Thêm nguồn tài liệu

- Viết adapter triển khai `Provider` trong `app/application/search.py`.
  Chọn một mã nguồn cố định, duy nhất như `WARRANTY`. Ánh xạ dữ liệu về
  `Document`, đặt ID có tiền tố nguồn, và chuyển lỗi upstream dự kiến
  thành `ProviderError`.
- Thêm URL cố định vào settings và đăng ký factory trong `app/bootstrap.py`.
  Bootstrap cấp HTTP client và resilience policy riêng cho từng nguồn.
- Router dùng interface `DocumentSearch`. Bộ tổng hợp nhận danh sách provider
  và giữ thứ tự đăng ký trong `providers`. Nếu tất cả thành công thì
  `COMPLETE`, nếu một phần thành công thì `PARTIAL`, nếu tất cả lỗi thì
  `UNAVAILABLE`. Nguồn trả danh sách rỗng vẫn được tính là thành công.
