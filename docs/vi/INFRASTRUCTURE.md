# Đọc hiểu tầng infrastructure qua một lần tìm tài liệu

Giả sử một người tìm tài liệu của một xe. Sales đang bận và trả HTTP 503 ở lần đầu, còn Service trả một danh sách rỗng. Backend có nên thử lại Sales? Danh sách rỗng của Service có phải lỗi? Nếu thử Sales lần hai thành công thì người dùng thấy gì? Hai file này xử lý những phần khác nhau của cùng tình huống.

## 1. Ai gọi ai?

```text
Route tìm kiếm
└── SearchDocuments.search(vin, request_id)
    ├── ResilientProvider của Sales   → HttpProvider của Sales   → hệ thống Sales
    └── ResilientProvider của Service → HttpProvider của Service → hệ thống Service
```

Đọc từ trái sang phải khi gửi yêu cầu, từ phải sang trái khi nhận kết quả. **Upstream** trong tài liệu này là hệ thống được backend gọi, tức Sales hoặc Service. Mỗi nhánh chạy trong một task riêng. Route kiểm tra VIN trước khi tìm. VIN sai thì API trả 422 và hai nhánh đều chưa chạy. [Route](../../app/api/documents.py) · [SearchDocuments](../../app/application/search.py)

Cả hai class ở một nhánh đều có thuộc tính `source` và hàm async `fetch_documents(vin)`. Như vậy cả hai đáp ứng interface `Provider`. Khi ứng dụng khởi động, bootstrap tạo một HTTP client cho từng nguồn, truyền client vào `HttpProvider`, rồi truyền object đó vào `ResilientProvider`. Object bên ngoài cùng được đưa vào `SearchDocuments`. Thiết kế này cho phép đổi cách gọi HTTP hoặc kiểm thử bằng provider giả mà vẫn dùng cùng logic tìm kiếm. Các client sống qua nhiều request và được đóng khi thoát lifespan. [Bootstrap](../../app/bootstrap.py) · [ADR về ports và adapters](../en/adr/ADR-003-ports-and-adapters.md)

Trong ví dụ đầu bài, Sales nhận **một lượt gọi** từ application nhưng có thể gửi **hai yêu cầu HTTP**. Khi đọc code, hãy giữ riêng hai đơn vị này. Retry đếm từng lần thử. Breaker đánh giá kết quả cuối của cả lượt gọi cho một nguồn.

## 2. HttpProvider làm gì khi được phép gọi Sales?

Mở [http_provider.py](../../app/infrastructure/http_provider.py). Có thể đọc file theo ba đoạn sau.

### Đoạn 1 — Khai báo hình dạng dữ liệu mà mỗi nguồn gửi về

`SalesPayload` và `ServicePayload` mô tả toàn bộ JSON. `SalesRow` và `ServiceRow` mô tả **một phần tử** trong danh sách của JSON đó. Các class kế thừa `BaseModel` để Pydantic kiểm tra trường bắt buộc và kiểu dữ liệu. Bí danh `Text` dùng `Annotated` để gắn hai điều kiện vào kiểu `str`. Giá trị phải thực sự là chuỗi và có ít nhất một ký tự. Ví dụ số nguyên `42` sẽ bị từ chối ở trường ID, còn chuỗi `"42"` hợp lệ.

| Ý nghĩa | Trường Sales | Trường Service |
|---|---|---|
| Xe nào | `vehicleVin` | `vin` |
| Danh sách nằm ở đâu | `salesDocuments` | `records` |
| Mã tài liệu của nguồn | `documentId` | `id` |
| Loại tài liệu | `documentType` | `category` |
| Tiêu đề | `documentName` | `title` |
| Thời điểm tạo | `createdAt` | `created_date` |

### Đoạn 2 — fetch_documents gửi GET và đọc phản hồi

1. `__init__` giữ lại nguồn và client đã được bootstrap cấu hình địa chỉ gốc. Với Sales, đường dẫn tương đối là `/sales/v1/vehicles/{vin}/documents`. Request tắt chuyển hướng. Nếu upstream trả 302, adapter xử lý chính phản hồi 302 đó.
2. Header `X-Request-ID` lấy giá trị từ context của request hiện tại. `inject(headers)` thêm trace context hiện có để nối dấu vết giữa các dịch vụ. `Accept-Encoding: identity` yêu cầu body không nén.
3. `async with client.stream(...)` giữ response mở trong lúc đọc. Adapter kiểm tra status trước. Chỉ HTTP 200 đi tiếp. Mọi status khác tạo `ProviderError` chứa mã HTTP gốc. Vì vậy HTTP 204 cũng là lỗi ở đây. Cách nguồn báo “không có tài liệu” là trả 200 với danh sách rỗng đúng schema.
4. Adapter kiểm tra `Content-Encoding`. Header vắng mặt được hiểu là `identity`. Giá trị khác bị từ chối. `async for` lấy từng phần body, kiểm tra kích thước **trước** khi nối vào `bytearray`. `MAX_BYTES` bằng 1.048.576 byte (1 MiB). Cách đọc này cho phép dừng ngay khi phần tiếp theo sẽ khiến tổng vượt giới hạn.
5. Ra khỏi `async with`, response được đóng cả khi có lỗi. Nếu đã đọc đủ body, adapter gọi `_parse(body, vin)`. Phần đọc mạng là async. Phần kiểm tra JSON và tạo object chạy đồng bộ trong bộ nhớ.

### Đoạn 3 — _parse chuyển JSON thành Document dùng chung

Ví dụ dưới đây rút gọn VIN thành `<VIN>` để tập trung vào phép ánh xạ. Giả sử Sales trả body sau, với VIN thực tế khớp VIN yêu cầu.

```json
{
  "vehicleVin": "<VIN>",
  "salesDocuments": [{
    "documentId": "42",
    "documentType": "INVOICE",
    "documentName": "Hóa đơn mẫu",
    "createdAt": "2025-01-06T10:00:00+07:00"
  }]
}
```

1. Nhánh Sales gọi `SalesPayload.model_validate_json(body, strict=True)`. Nhánh Service làm tương tự với `ServicePayload`. Mỗi nhánh đưa một dòng về cùng thứ tự `(external_id, kind, title, timestamp)`. Từ đây logic xử lý hai nguồn giống nhau.
2. Adapter so sánh VIN trong body với VIN yêu cầu và kiểm tra tối đa 1.000 dòng. Giới hạn này áp dụng sau khi parse schema và trước khi gộp dòng trùng. VIN sai khiến cả phản hồi của nguồn thất bại để tránh trả nhầm tài liệu xe khác.
3. `datetime.fromisoformat` đọc thời điểm. Adapter yêu cầu có múi giờ và chuyển sang UTC. Trong ví dụ, 10 giờ tại UTC+7 trở thành **03:00 UTC cùng ngày**. Chuỗi ngày sai, thiếu múi giờ hoặc tràn giá trị khi đổi sang UTC đều bị báo lỗi hợp đồng.
4. Adapter tạo `Document` với `id="sales:42"`, `external_id="42"`, `source="SALES"`, VIN đã kiểm tra, tiêu đề, thời điểm UTC và loại `INVOICE`. Tiền tố nguồn cho phép giữ cả `sales:42` lẫn `service:42` nếu hai hệ thống dùng cùng mã. Loại chưa có trong enum được chuyển thành `OTHER`. [Model Document](../../app/domain/documents.py)
5. Dictionary `documents` dùng `external_id` làm khóa **trong phản hồi này**. Ở biểu thức `documents.get(external_id, document)`, mặc định là chính document mới. Với ID xuất hiện lần đầu, phép so sánh luôn bằng nhau và dòng được lưu. Nếu đã có ID, code so sánh hai document sau chuẩn hóa. Giống hệt thì gộp một bản. Khác nhau, ví dụ đổi tiêu đề, thì báo lỗi cho toàn bộ phản hồi của nguồn.
6. Hàm trả `list(documents.values())`. Một danh sách đầu vào rỗng hợp lệ cho kết quả `[]`. Nếu Pydantic phát hiện JSON hoặc model sai, `except ValidationError` chuyển thành `ProviderError(CONTRACT)`. `raise ... from exc` giữ nguyên nhân gốc cho việc chẩn đoán. Việc gộp nhiều nguồn và sắp theo ngày giảm dần, rồi ID tăng dần khi ngày trùng nhau, thuộc về application.

## 3. ResilientProvider quyết định khi nào gọi HttpProvider

Mở [resilience.py](../../app/infrastructure/resilience.py). Khi lần theo debugger, thứ tự gọi là **fetch_documents → _fetch → _attempt → _upstream → provider.fetch_documents**. Lời gọi cuối cùng đi vào object bên trong, ở đây là `HttpProvider`. Khi retry, code quay lại `_attempt`.

### Bước 1 — Khởi tạo tài nguyên dùng chung cho các request của một nguồn

`__init__` lưu provider, cấu hình, tracer và metrics. Thuộc tính `source` trả lại tên nguồn từ provider bên trong. Mỗi wrapper tạo một `CircuitBreaker`, một `BoundedSemaphore` và biến đếm `waiters`. Vì có hai wrapper riêng nên Sales hết chỗ vẫn cho phép Service tiếp tục. Vì chúng sống theo lifespan nên request Sales kế tiếp nhìn thấy trạng thái breaker mà request Sales trước đó để lại. Mỗi process có trạng thái riêng.

### Bước 2 — _fetch xin quyền từ circuit breaker

Breaker trả lời câu hỏi “Với tình trạng gần đây của nguồn này, có cho phép bắt đầu lượt gọi mới không?”. `threshold` là số lỗi được tính để mở breaker. `cooldown` là thời gian tạm dừng. Code biểu diễn ba trạng thái bằng các trường dữ liệu sau.

| Trạng thái | Cách nhận ra trong code | admit() làm gì? |
|---|---|---|
| CLOSED, hoạt động bình thường | `open_until is None` | Trả vé thường và cho đi tiếp. |
| OPEN, đang tạm dừng | Có `open_until`, chưa đến mốc đó | Báo `CIRCUIT_OPEN` ngay trước khi xếp hàng hay gửi HTTP. |
| HALF-OPEN, đang thử phục hồi | Đã qua mốc và một lượt đã đặt `probing=True` | Lượt đầu giữ vé thử gọi là **probe**. Các lượt đến trong khi probe chạy bị từ chối. |

Hết cooldown không tự phát sinh HTTP. Phải có lượt gọi mới đến thì `admit()` mới cấp vé probe. `Ticket` là dataclass bất biến gồm `probe` (đây có phải lượt thử phục hồi?) và `generation` (vé thuộc phiên trạng thái nào?). Các hàm chuyển trạng thái không có `await`, nên một task khác trên cùng event loop không thể chen vào giữa thao tác kiểm tra và đặt cờ probe.

### Bước 3 — _fetch chia ngân sách thời gian và thiết lập retry

Các con số sau là **giá trị mặc định**. Mốc deadline dùng đồng hồ đơn điệu, phù hợp để đo khoảng thời gian dù đồng hồ lịch thay đổi. [Cấu hình resilience](../../app/core/resilience_config.py) · [Cấu hình HTTPX](../../app/bootstrap.py)

| Phạm vi | Mặc định | Thời gian được tính |
|---|---|---|
| Cả lượt tìm kiếm | 3 giây | Application áp cùng mốc kết thúc lên cả hai nhánh. |
| Một nguồn | 2,5 giây | Bao gồm chờ chỗ, gọi adapter và nghỉ giữa các lần thử. |
| Một lần gọi adapter | 1 giây | Bắt đầu sau khi có chỗ và kết thúc muộn nhất tại deadline của nguồn. |
| Chờ chỗ ở wrapper | 100 ms | Chỉ áp dụng khi lấy semaphore. |
| HTTPX | Connect 0,3 s, read 0,8 s, write 0,5 s, pool 0,2 s | Giới hạn của từng thao tác I/O hoặc chờ kết nối từ pool của client. |

`AsyncRetrying` của Tenacity gọi lại `_attempt` khi `is_transient(error)` nhận được một `ProviderError` có cờ `transient=True`. Lượt thường tối đa ba lần **kể cả lần đầu**. Probe chỉ có một lần. `wait_random_exponential` chọn thời gian nghỉ ngẫu nhiên với hệ số mặc định 0,1 giây và trần 0,5 giây để các request bớt thử lại cùng lúc.

Hàm con `stop` kiểm tra số lần đã thử và mốc sau khoảng nghỉ dự kiến. Ví dụ, nguồn còn 80 ms mà lần nghỉ tiếp theo cần 120 ms thì dừng ngay. `reraise=True` đưa lỗi lần cuối về cho caller. `before_sleep` tăng bộ đếm retry khi đã lên lịch nghỉ. Nếu task bị hủy lúc nghỉ thì lần HTTP tiếp theo chưa xảy ra.

`asyncio.timeout_at(deadline)` bao toàn bộ vòng thử. Khi chính ngân sách này hết, `_fetch` chuyển thành `ProviderError(TIMEOUT)`. Các chỗ bắt `TimeoutError` đều kiểm tra `.expired()` trên context tương ứng để phân biệt timeout do chính context tạo với lỗi trùng kiểu phát sinh ở bên trong. Timeout của asyncio có hiệu lực khi event loop có cơ hội chạy, nên nó không ngắt ngang đoạn parse JSON đồng bộ.

### Bước 4 — _attempt lấy chỗ và kiểm tra vé lần nữa

1. `breaker.check(ticket)` so generation của vé với generation hiện tại. Vé đã cũ thì dừng.
2. `_acquire()` dùng semaphore để giới hạn mặc định 10 lần gọi đồng thời cho một nguồn. Nếu đã hết chỗ và có đủ 10 người đang đợi thì từ chối ngay với `OVERLOAD`. Nếu còn quyền đợi, hàm tăng `waiters` rồi chờ `slots.acquire()` tối đa 100 ms. Hết timeout chờ cũng là `OVERLOAD`. Khối `finally` giảm `waiters` trong cả trường hợp lấy được chỗ, lỗi hoặc bị hủy.
3. Sau `await`, trạng thái có thể đã đổi. Vì thế `_attempt` kiểm tra vé **lần thứ hai**. Ví dụ A đang đợi thì B làm breaker mở. Khi A lấy được chỗ, vé cũ của A bị chặn trước khi gọi HTTP.
4. Nếu đã hết deadline nguồn, trả `TIMEOUT`. Nếu còn thời gian, `min(deadline, now + attempt_timeout)` chọn mốc sớm hơn. Chẳng hạn nguồn còn 300 ms thì lần này có tối đa 300 ms. Khi timeout của chính attempt hết hạn, lỗi được gắn cờ tạm thời.
5. `_upstream(vin)` gọi adapter. Sau khi đã lấy được chỗ, `finally: self.slots.release()` trả chỗ dù thành công, lỗi, vé cũ hay task bị hủy. Khoảng nghỉ retry xảy ra **sau khi trả chỗ**, cho phép request khác sử dụng nó.

### Bước 5 — Phân biệt lỗi được retry với lỗi được tính vào breaker

Adapter gắn loại lỗi và cờ tạm thời. Wrapper quyết định có đủ thời gian thử lại và cuối lượt có tăng `failures` hay không. Hai quyết định này trả lời hai câu hỏi khác nhau. Chẳng hạn payload sai rất có thể vẫn sai nếu gửi lại ngay, nhưng nó vẫn là bằng chứng nguồn đang trả dữ liệu không dùng được.

| Điều xảy ra | Mã nội bộ | Đủ điều kiện retry? | Tăng failures nếu là lỗi cuối của vé hiện hành? |
|---|---|---|---|
| HTTP 502, 503, 504 | HTTP | Có | Có |
| HTTP 5xx khác, ví dụ 500 | HTTP | Không | Có |
| HTTP khác 200 và ngoài 5xx, gồm 302, 404, 429 | HTTP | Không | Không |
| HTTPX ConnectTimeout hoặc ReadTimeout | TIMEOUT | Có | Có |
| HTTPX PoolTimeout, tức chờ kết nối cục bộ | OVERLOAD | Không | Không |
| Timeout HTTPX khác, ví dụ WriteTimeout | TIMEOUT | Không | Có |
| ConnectError hoặc ReadError | TRANSPORT | Có | Có |
| NetworkError còn lại hoặc RemoteProtocolError | TRANSPORT | Không | Có |
| Sai encoding, quá dung lượng, JSON/schema sai hoặc dòng dữ liệu vi phạm quy tắc ở phần 2 | CONTRACT | Không | Có |
| Hết thời gian riêng của attempt | TIMEOUT | Có | Có |
| Hết ngân sách nguồn | TIMEOUT | Không | Có |
| Hàng đợi đầy hoặc đợi chỗ quá lâu | OVERLOAD | Không | Không |
| Breaker chặn | CIRCUIT_OPEN | Không | Không |

Trong adapter, `except httpx.PoolTimeout` đặt trước `except httpx.TimeoutException` vì lỗi chờ pool cũng thuộc họ timeout. Thứ tự này giúp nhận diện quá tải cục bộ. Các exception ngoài nhóm dự kiến đi tiếp lên caller. Cancellation cũng truyền lên, cho phép application hủy các task và các khối `finally` thu hồi tài nguyên.

### Bước 6 — finish cập nhật trạng thái đúng một lần cho vé đã cấp

`_fetch` đặt `result="excluded"` trước khi thử. Khi nhận được danh sách, kể cả danh sách rỗng, nó đổi thành `success`. Khi bắt được lỗi thuộc nhóm được tính ở bảng trên, nó đổi thành `failure`. Trong `finally`, `breaker.finish(ticket, result)` dùng kết quả này như sau.

- **Success** đặt `failures=0`. Nếu là probe, đóng breaker bằng `open_until=None` và tăng generation.
- **Failure** tăng `failures` một lần. Với mặc định, lỗi được tính thứ năm mở breaker trong 30 giây và tăng generation. Nếu probe thất bại thuộc nhóm này thì mở lại ngay với cooldown mới.
- **Excluded** giữ nguyên số lỗi tích lũy. Ví dụ, bốn lượt lỗi 503, một lượt 429, rồi một lượt lỗi 503 nữa vẫn đủ năm lỗi được tính. Nếu probe bị hủy hoặc có kết quả excluded, `finish` nhả quyền probe để lượt sau có thể thử.
- **Vé cũ** khiến `finish` trả về ngay. Giả sử A đã gửi HTTP ở generation 0. Trong lúc đợi A, B làm breaker mở và tăng lên generation 1. A có thể trả dữ liệu thành công cho caller của A. Tuy nhiên, kết quả đến muộn ấy không xóa lỗi hay đóng breaker của generation 1. Đây là lý do cần generation bên cạnh thời điểm cooldown.

## 4. Đọc trace và kết quả người dùng thấy

`fetch_documents` tạo span `provider.call` bao quanh cả lượt gọi khi có tracer. Nó ghi thời gian, kết quả `SUCCESS`, `EMPTY`, mã lỗi hoặc `CANCELLED`, đồng thời phát event `provider_call`. `_upstream` tạo span con `provider.attempt` cho mỗi lần thật sự đi vào adapter. Ở cấp attempt, nhận được danh sách rỗng vẫn là `SUCCESS`. Ở cấp call, code phân biệt `EMPTY` để biết nguồn đã trả lời nhưng không có tài liệu.

Trong hai hàm trên, nếu thiếu tracer, code đi thẳng vào hàm bên trong. Khi có tracer và metrics, `inflight` tăng trước và giảm sau mỗi lần vào adapter, `attempts` đếm các lần đó, `calls` và `provider_latency` đo cả lượt. `outcome` khởi đầu là `ERROR` để lỗi bất ngờ vẫn có kết quả quan sát được trong `finally`. Hai cờ `record_exception=False` và `set_status_on_exception=False` tắt việc tự ghi exception và tự đặt status trên các span này. Code tự ghi kết quả qua thuộc tính `provider.outcome`. Nhãn metric dùng nguồn và kết quả, tránh dùng VIN hay nội dung tài liệu.

`_record_breaker` cập nhật gauge nếu có metrics, kể cả khi khởi tạo. Giá trị 0 nghĩa là closed, 1 là open, 2 là probe đang chạy. Một lượt bị từ chối ngay vì breaker mở có thể có span call nhưng không có span attempt. [Truy vấn Grafana](GRAFANA_PROMQL.md)

Quay lại ví dụ đầu bài, giả sử còn thời gian và Sales thành công ở lần hai.

| Quan sát | Sales | Service |
|---|---|---|
| HTTP | Lần 1 trả 503, lần 2 trả 200 có một tài liệu | Một lần trả 200 với danh sách rỗng |
| Breaker nhận khi kết thúc | Một success | Một success |
| Application ghi cho nguồn | SUCCESS, document_count bằng 1 | EMPTY, document_count bằng 0 |

Kết quả chung là **COMPLETE, HTTP 200, tổng một tài liệu**. Nếu Sales trả 503 đến hết số lần thử, breaker Sales chỉ tính **một** failure. Khi đó Service vẫn thành công và kết quả chung là **PARTIAL, HTTP 200, tổng không tài liệu**. Người dùng cần thấy Sales đã lỗi vì danh sách vẫn có thể thiếu dữ liệu. Nếu cả hai nguồn đều lỗi dự kiến, API trả **UNAVAILABLE, HTTP 503**. Trong kết quả từng nguồn, lỗi có `document_count=null`, còn nguồn trả rỗng hợp lệ có `document_count=0`. [Logic tổng hợp](../../app/application/search.py)

## 5. Đọc test để kiểm tra lại cách hiểu

| Câu hỏi khi đọc code | Test nên mở |
|---|---|
| Hai nguồn có chạy chồng thời gian và dữ liệu được chuẩn hóa ra sao? | `test_providers_overlap_and_results_are_normalized` dùng đồng bộ giữa hai nhánh. [Test search](../../tests/test_search.py) |
| Tại sao cần cả vé probe lẫn generation? | `test_open_single_probe_and_stale_success` dựng tình huống một kết quả cũ về muộn. [Test resilience](../../tests/test_resilience.py) |
| Khi bị hủy hoặc quá tải, quyền probe và chỗ chạy có được trả lại? | `test_cancelled_probe_releases_reservation` và `test_bulkhead_isolation_and_no_permit_leak`. [Test resilience](../../tests/test_resilience.py) |
| Retry có bỏ khoảng nghỉ vượt deadline và breaker xử lý lỗi excluded thế nào? | `test_retry_skips_backoff_that_cannot_fit` và `test_excluded_failure_does_not_reset_breaker`. [Test resilience](../../tests/test_resilience.py) |
| Client của từng nguồn đóng ở đâu và telemetry được kiểm tra thế nào? | [Test lifespan](../../tests/test_quality.py) · [Test trace, metrics và redaction](../../tests/test_telemetry.py) |

Để theo dõi các trạng thái này trên stack Compose, xem [hướng dẫn chạy service](HUONG_DAN_CHAY_SERVICE.md) và [báo cáo demo Phase 09](../en/PHASE_09_REPORT.md).
