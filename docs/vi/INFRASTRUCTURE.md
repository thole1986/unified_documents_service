# Tầng infrastructure hoạt động như thế nào?

Tầng này có hai module chính. [`http_provider.py`](../../app/infrastructure/http_provider.py)
gọi một hệ thống upstream và chuyển phản hồi thành danh sách `Document`.
[`resilience.py`](../../app/infrastructure/resilience.py) bọc lời gọi đó để
giới hạn thời gian, số lần thử và số tác vụ đồng thời, đồng thời tạm ngừng
gửi yêu cầu khi một nguồn lỗi nhiều lần.

## 1. Vị trí trong luồng tìm kiếm

```mermaid
flowchart TD
    UI[Trình duyệt] --> API[FastAPI kiểm tra VIN]
    API --> S[SearchDocuments tạo một task mỗi nguồn]
    S --> RS[ResilientProvider Sales]
    S --> RV[ResilientProvider Service]
    RS --> HS[HttpProvider Sales]
    RV --> HV[HttpProvider Service]
    HS --> MS[Mock Sales]
    HV --> MV[Mock Service]
```

1. Route chuẩn hóa và kiểm tra VIN. Nếu sai, trả HTTP 422 trước khi gọi
   provider. [Route](../../app/api/documents.py)
2. `SearchDocuments` gọi các provider qua giao diện `Provider`, gồm thuộc tính
   `source` và hàm async `fetch_documents(vin)`. Tầng application tạo **một task
   cho mỗi nguồn**, cho các task dùng chung deadline tra cứu và gom kết quả theo
   thứ tự đăng ký. [Application](../../app/application/search.py)
3. `make_lifespan` tạo client HTTPX riêng cho Sales và Service. Với mỗi client,
   bootstrap dựng một `HttpProvider` rồi bọc nó trong một `ResilientProvider`.
   Hai nguồn có pool, semaphore, queue và breaker riêng. Khi ứng dụng dừng,
   `AsyncExitStack` đóng các client và tài nguyên tracing. [Bootstrap](../../app/bootstrap.py)
4. Application chuyển lỗi dự kiến của mỗi nguồn thành trạng thái. Nếu còn nguồn
   thành công, dữ liệu của nguồn đó vẫn có trong kết quả.

## 2. `http_provider.py`: từ HTTP đến `Document`

### Gửi yêu cầu và giới hạn dữ liệu

`HttpProvider` nhận `source` và client đã có `base_url`. Nó tạo đường dẫn
`/{source}/v1/vehicles/{vin}/documents` với tên nguồn viết thường. Origin
đến từ cấu hình lúc khởi động. Client tắt `trust_env` và request tắt theo
redirect. Header `X-Request-ID` lấy từ context của request hiện tại.
OpenTelemetry bổ sung W3C trace context để trace nối được đến mock. Header
`Accept-Encoding: identity` yêu cầu upstream trả body không nén.

`client.stream("GET", ...)` mở response trong một async context manager.
Adapter làm lần lượt như sau.

1. Yêu cầu HTTP 200. Mọi mã khác trở thành `PROVIDER_HTTP_ERROR`, kể cả
   404, redirect hoặc 204. Chỉ 502, 503 và 504 được gắn cờ tạm thời ở bước này.
2. Chỉ chấp nhận body không nén (`Content-Encoding` bằng `identity` hoặc
   không có). Encoding khác là lỗi hợp đồng.
3. Đọc body từng chunk. Trước khi thêm chunk, kiểm tra kích thước tổng tối đa
   1 MiB. Nếu vượt giới hạn, thất bại ngay. Context manager đóng luồng khi
   thành công, gặp lỗi hoặc bị hủy.
4. Sau khi đọc xong, dùng Pydantic để parse JSON theo schema của nguồn.
   Phần parse chạy đồng bộ trong bộ nhớ với đầu vào đã được giới hạn kích thước.

### Ánh xạ hai schema

| Ý nghĩa | Sales | Service | Model chuẩn |
| --- | --- | --- | --- |
| VIN trong envelope | `vehicleVin` | `vin` | `vin` |
| Danh sách | `salesDocuments` | `records` | Danh sách `Document` |
| Mã tài liệu nguồn | `documentId` | `id` | `external_id` |
| Loại | `documentType` | `category` | `document_type` |
| Tiêu đề | `documentName` | `title` | `title` |
| Thời gian tạo | `createdAt` | `created_date` | `created_at` (UTC) |

Pydantic yêu cầu các trường văn bản có kiểu chuỗi và độ dài tối thiểu một ký
tự. VIN trong envelope phải khớp chính xác VIN đã gửi. Adapter kiểm tra giới
hạn 1.000 dòng trước khi khử trùng lặp. Timestamp phải parse được bằng
`datetime.fromisoformat`, có timezone và đổi được sang UTC. Loại chưa biết
được ánh xạ thành `OTHER`.

Hai nguồn có thể cùng trả mã `001`. Adapter tạo `sales:001` và `service:001`
và luôn giữ `source`, nên danh sách tổng hợp giữ cả hai. Trong cùng một nguồn,
nếu hai dòng có cùng ID và cùng `Document` sau chuẩn hóa, adapter gộp lại.
Nếu hai dòng cùng ID nhưng khác nội dung sau chuẩn hóa, toàn bộ phản hồi
của nguồn đó là `PROVIDER_INVALID_PAYLOAD`. Danh sách rỗng hợp lệ là thành
công. Thứ tự hiển thị do application quyết định, theo thời gian giảm dần
rồi ID tăng dần khi trùng thời gian.

### Các lỗi được chuyển thành `ProviderError`

| Tình huống | Mã lỗi | Có thể retry? | Tính vào breaker nếu là kết quả cuối? |
| --- | --- | --- | --- |
| HTTP 502, 503, 504 | `PROVIDER_HTTP_ERROR` | Có | Có |
| HTTP 5xx khác | `PROVIDER_HTTP_ERROR` | Không | Có |
| HTTP ngoài 200 và ngoài 5xx, gồm 429 | `PROVIDER_HTTP_ERROR` | Không | Không |
| `ConnectTimeout`, `ReadTimeout` | `PROVIDER_TIMEOUT` | Có | Có |
| Timeout ghi | `PROVIDER_TIMEOUT` | Không | Có |
| `ConnectError`, `ReadError` | `PROVIDER_TRANSPORT_ERROR` | Có | Có |
| Lỗi mạng còn lại trong nhóm được bắt hoặc `RemoteProtocolError` | `PROVIDER_TRANSPORT_ERROR` | Không | Có |
| `PoolTimeout` | `PROVIDER_OVERLOADED` | Không | Không |
| Sai encoding, kích thước, JSON, schema, VIN, timestamp hoặc trùng ID xung đột | `PROVIDER_INVALID_PAYLOAD` | Không | Có |

Cờ retry chỉ xác định lỗi **đủ điều kiện**. `ResilientProvider` vẫn kiểm tra
giới hạn số lần và thời gian còn lại. Các exception ngoài nhóm dự kiến
đi tiếp lên trên. Hủy task cũng đi tiếp lên trên để các lớp chạy cleanup.

## 3. `resilience.py`: một lời gọi logic có thể có nhiều attempt

`ResilientProvider.fetch_documents` giữ giao diện giống adapter. Một **lời
gọi logic** là một nguồn xử lý một lượt tra cứu, tính từ lúc kiểm tra breaker
cho đến khi thành công hoặc thất bại. Một **attempt** là một lần thực sự đi
vào adapter, sau khi được breaker cho phép và lấy được permit.

### Các giới hạn mặc định

| Giới hạn | Giá trị | Phạm vi |
| --- | --- | --- |
| Deadline toàn lượt tìm kiếm | 3 s | Cùng deadline cho mọi nguồn |
| Deadline một lời gọi provider | 2,5 s | Gồm đợi permit, attempt và backoff |
| Deadline mỗi attempt | Tối đa 1 s | Bắt đầu sau khi lấy permit, bị chặn trên bởi deadline provider |
| Timeout HTTPX connect / read / write / pool | 0,3 / 0,8 / 0,5 / 0,2 s | Các thao tác I/O của client |
| Số attempt | Tối đa 3 | Gồm lần đầu. Probe chỉ có 1 |
| Backoff | Hệ số 0,1 s, trần 0,5 s | Exponential ngẫu nhiên giữa các lần thử |
| Bulkhead | 10 attempt chạy, tối đa 10 waiter | Mỗi nguồn, thời gian đợi tối đa 100 ms |
| Breaker | 5 lỗi được tính, cooldown 30 s | Mỗi nguồn trong một process |

Giá trị resilience lấy từ [`ResilienceSettings`](../../app/core/resilience_config.py).
Timeout HTTPX được đặt ở [bootstrap](../../app/bootstrap.py). Deadline dùng
đồng hồ đơn điệu. Timeout do `asyncio` thực hiện khi task nhường quyền chạy
cho event loop. Nó không thể ngắt một đoạn Python đồng bộ đang thực thi.

### Từng bước của `_fetch` và `_attempt`

1. `breaker.admit()` trả ticket thường hoặc ticket probe. Nếu circuit đang
   mở và chưa hết cooldown, lời gọi dừng ngay với `PROVIDER_CIRCUIT_OPEN`.
2. `_fetch` tạo deadline cho provider và cấu hình `AsyncRetrying`. Tenacity
   chỉ retry `ProviderError` có `transient=True`. Trước khi ngủ, nó dừng
   nếu đã hết số lần thử hoặc thời gian ngủ dự kiến chạm deadline.
3. Mỗi `_attempt` kiểm tra generation của ticket trước và sau khi lấy
   permit. Nếu queue đầy hoặc đợi quá 100 ms, trả
   `PROVIDER_OVERLOADED`. Đây là từ chối cục bộ. Breaker không ghi nhận
   đó là lỗi upstream.
4. Sau khi lấy permit, attempt chỉ gọi adapter khi provider còn thời gian.
   Deadline attempt là thời điểm sớm hơn trong hai mốc `now + 1s` và
   deadline provider. Timeout của chính context attempt được đánh dấu tạm
   thời. Khi context deadline provider hết hạn, `_fetch` chuyển lỗi đó
   thành `PROVIDER_TIMEOUT` cuối cùng.
5. Attempt nhả permit trong `finally`, kể cả lúc lỗi hoặc task bị hủy.
   Backoff diễn ra sau khi nhả permit. `_fetch` gọi `breaker.finish()` một
   lần với kết quả cuối, rồi cập nhật gauge trạng thái.

### Breaker và generation

| Trạng thái | Điều kiện và hành vi |
| --- | --- |
| CLOSED | Nhận cuộc gọi bình thường. Thành công, kể cả rỗng, đặt số lỗi về 0. HTTP 5xx, timeout, lỗi transport và lỗi hợp đồng cuối cùng được tính. |
| OPEN | Lỗi được tính thứ năm mở circuit và tăng generation. Trong cooldown, yêu cầu mới bị từ chối trước khi lấy permit hoặc gọi HTTP. |
| HALF-OPEN | Lời gọi đầu tiên sau cooldown giữ chỗ probe. Các lời gọi khác bị từ chối trong lúc probe đang chạy. Probe thành công đóng circuit. Probe thất bại thuộc nhóm được tính mở cooldown mới. |

Lỗi thuộc nhóm loại trừ như 4xx, overload và cancellation không tăng số lỗi
và không xóa số đã tích lũy. Nếu probe có kết quả bị loại trừ hoặc bị hủy,
`finish()` trả chỗ để lượt đến sau có thể probe lại khi cooldown đã hết.
Các thao tác kiểm tra và đổi trạng thái nằm trong `admit()`, `check()` và
`finish()`, đều chạy không có `await` trên một event loop.

Ví dụ, task A đã gọi HTTP với generation 0. Task B thất bại, mở circuit và
đổi generation thành 1. Kết quả muộn của A vẫn có thể được trả cho người gọi
của A, nhưng `finish()` bỏ qua ticket cũ khi cập nhật trạng thái. Nếu A
đang đợi slot hoặc chuẩn bị thử lại, lần kiểm tra ticket kế tiếp chặn attempt
đó. Cơ chế này giữ trạng thái mới ngay cả khi completion về sai thứ tự.
Mỗi process có breaker riêng, nên restart backend tạo trạng thái mới.

## 4. Đọc kết quả và quan sát trong demo

| Kết quả từ một nguồn | Provider status | `document_count` |
| --- | --- | --- |
| Thành công có dữ liệu / rỗng | `SUCCESS` / `EMPTY` | Số tài liệu / 0 |
| Lỗi HTTP, transport hoặc hợp đồng | `FAILED` | `null` |
| Hết thời gian / quá tải / circuit mở | `TIMEOUT` / `OVERLOADED` / `CIRCUIT_OPEN` | `null` |

Với hai nguồn, cả hai thành công thì search trả `COMPLETE/200`. Một nguồn
thành công thì trả `PARTIAL/200`, kể cả nguồn đó trả 0 tài liệu. Khi cả hai
thất bại, API trả `UNAVAILABLE/503` cùng envelope. Lỗi lập trình ngoài các
lỗi dự kiến đi tới handler HTTP 500 được làm sạch.

- **Sales flaky.** Mock Sales trả 503 ở lần đầu sau khi tạo lại container.
  Policy đợi ngắn rồi thử lại. Nếu lần sau thành công, search trả
  `COMPLETE` và bộ đếm retry tăng. Breaker nhận một lần thành công logic.
- **Sales unavailable.** Một search có thể gồm ba lần Sales trả 503. Khi
  hết retry, breaker tính **một** lỗi. Sau năm lời gọi logic thất bại được
  tính, search tiếp theo thấy Sales `CIRCUIT_OPEN`. Service vẫn trả dữ liệu
  và UI hiển thị partial. Đổi Sales về normal, giữ nguyên backend và chờ
  cooldown. Search tiếp theo có thể làm probe và khôi phục `COMPLETE`.
- **Sales rate_limited.** Mock trả 429. Adapter giữ trạng thái HTTP trong
  lỗi nội bộ để policy phân loại. Nguồn thất bại cho search hiện tại và
  không lên lịch retry, kể cả khi response có `Retry-After`.

Trong telemetry, `provider.call` mô tả cuộc gọi logic, kể cả một cuộc gọi bị
circuit từ chối. `provider.attempt` mô tả lần đi vào adapter. Vì thế số
attempt không tăng khi circuit đang mở. Bộ đếm retry phản ánh lần được lên
lịch, nên có thể đã tăng trước khi task bị hủy trong backoff. Gauge breaker
dùng 0 cho closed, 1 cho open và 2 khi có probe đang chạy. Gauge cập nhật
khi có chuyển trạng thái trong luồng xử lý cuộc gọi. Request ID và trace ID
dùng để đối chiếu các sự kiện. Metric labels không chứa VIN, URL hay tiêu đề
tài liệu. [PromQL](GRAFANA_PROMQL.md)

## 5. Đối chiếu với kiểm thử

- [Search tests](../../tests/test_search.py) dùng event barrier chứng minh
  hai nguồn chạy chồng thời gian, kiểm tra chuẩn hóa, thứ tự, kết quả rỗng,
  lỗi upstream và VIN sai không gọi provider.
- [Resilience tests](../../tests/test_resilience.py) kiểm tra giới hạn retry,
  deadline, bỏ backoff vượt ngân sách, cô lập bulkhead, trả permit,
  probe duy nhất, cancellation và completion thuộc generation cũ.
- [Lifecycle tests](../../tests/test_quality.py) kiểm tra hai HTTPX client
  riêng được đóng khi thoát lifespan với exception.
- [Telemetry tests](../../tests/test_telemetry.py) kiểm tra trace context,
  request ID, metrics và dữ liệu nhạy cảm trong telemetry.
- [Hướng dẫn chạy](HUONG_DAN_CHAY_SERVICE.md) và
  [báo cáo Phase 09](../en/PHASE_09_REPORT.md) cho biết cách tái hiện và các
  kết quả đã quan sát trên stack Compose.
