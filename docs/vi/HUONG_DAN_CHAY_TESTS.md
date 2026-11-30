# Hướng dẫn chạy các bài kiểm thử trong tests/

Nếu bạn vừa tải project và muốn biết toàn bộ test có chạy được không, hãy làm theo **mục 1** bằng Docker. Khi đang sửa một chức năng, dùng **mục 2** để chọn đúng file và **mục 3** để chạy riêng tình huống cần xem. **Mục 4** dành cho người muốn chạy trực tiếp trên Windows bằng Python 3.12.

## 1. Chạy toàn bộ bằng Docker Compose

**Bước 1.** Mở Docker Desktop trên Windows, chờ engine khởi động rồi mở PowerShell. Chuyển đến thư mục gốc của project. Nếu bạn clone project ở vị trí khác, thay đường dẫn ở dòng đầu.

```powershell
Set-Location 'D:\interview_projects\unified_documents_service'
Get-Item compose.test.yaml, Dockerfile.test, pyproject.toml
docker compose version
docker info
```

Khi ở đúng thư mục, `Get-Item` liệt kê đủ ba file. `docker info` cần hiển thị được thông tin Server. Các lệnh còn lại trong hướng dẫn đều chạy từ thư mục này.

**Bước 2.** Build image và chạy bộ test.

```powershell
docker compose -f compose.test.yaml run --build --rm tests
```

- `-f compose.test.yaml` chọn cấu hình dành cho test. Từ `tests` ở cuối là **tên service Compose**. Khi gọi đích danh service này, Compose chạy được service dù nó thuộc profile `pytest`.
- `--build` cập nhật image từ mã nguồn hiện tại. Lần build đầu cần tải base image và các gói Python nếu máy chưa có cache.
- `run` tạo container và chạy lệnh mặc định trong Dockerfile là `python -m pytest -q -p no:cacheprovider`. Pytest tìm các bài kiểm thử trong thư mục `tests/` theo cấu hình của project. `-q` rút gọn đầu ra. `-p no:cacheprovider` tắt việc tạo cache của pytest.
- `--rm` xóa container sau khi chạy xong. Image vẫn dùng được cho lần chạy sau. Container test chạy với `network_mode: none`. Các bài test dùng đối tượng giả hoặc gọi ứng dụng trong tiến trình nên bạn có thể chạy trực tiếp mà không cần khởi động backend, Sales, Service hay Grafana. [Compose](../../compose.test.yaml) · [Dockerfile test](../../Dockerfile.test) · [Cấu hình pytest](../../pyproject.toml)

**Bước 3.** Đọc các dòng cuối và kiểm tra mã thoát ngay sau lệnh.

```powershell
$LASTEXITCODE
```

Ví dụ, `57 passed, 1 warning` với mã thoát `0` nghĩa là cả 57 trường hợp đều đạt. Warning có nội dung riêng bên dưới phần tổng kết. Nếu có `FAILED tests/...::test_...`, lưu lại cả đường dẫn và tên hàm để chạy lại như mục 3. Một hàm dùng `pytest.mark.parametrize` được chạy nhiều lần với các đầu vào khác nhau, nên số trường hợp thường lớn hơn số hàm.

## 2. Chọn và chạy riêng từng file

Nếu đang tìm hiểu project, có thể đọc và chạy theo thứ tự trong bảng. Mỗi dòng lệnh dưới bảng chạy độc lập. Khi chỉ cần một nhóm, sao chép đúng một dòng. Dùng đường dẫn `tests/...` vì thư mục làm việc bên trong container là `/service`.

| File | Khi nào nên chạy |
|---|---|
| [test_foundation.py](../../tests/test_foundation.py) | Khi sửa vòng đời ứng dụng, health check hoặc cách API trả lỗi nội bộ cho client. |
| [test_mock_contract.py](../../tests/test_mock_contract.py) | Khi sửa mock Sales hoặc Service. Kiểm tra cấu trúc phản hồi, các chế độ giả lập lỗi và điều kiện môi trường để bật chúng. |
| [test_search.py](../../tests/test_search.py) | Khi sửa API tìm kiếm, chuẩn hóa tài liệu, xử lý VIN sai, kết quả rỗng hoặc lỗi từ một nguồn. Có bài kiểm tra hai nguồn thực sự chạy đồng thời. |
| [test_resilience.py](../../tests/test_resilience.py) | Khi sửa retry, deadline, giới hạn số lần gọi đồng thời hoặc circuit breaker. Cũng kiểm tra đăng ký provider và tổng hợp khi thêm nguồn thứ ba. |
| [test_telemetry.py](../../tests/test_telemetry.py) | Khi sửa cách truyền request ID, nối trace, ghi metric hoặc che dữ liệu nhạy cảm. |
| [test_quality.py](../../tests/test_quality.py) | Khi sửa việc đóng HTTP client theo lifespan hoặc cách benchmark phát hiện HTTP lỗi dù body có vẻ thành công. |
| [test_submission_demo.py](../../tests/test_submission_demo.py) | Khi sửa logic xác minh kết quả demo, chẳng hạn xử lý danh sách rỗng, thiếu provider hoặc HTTP status mâu thuẫn với nội dung. |

```powershell
docker compose -f compose.test.yaml run --build --rm tests python -m pytest -q -p no:cacheprovider tests/test_foundation.py
docker compose -f compose.test.yaml run --build --rm tests python -m pytest -q -p no:cacheprovider tests/test_mock_contract.py
docker compose -f compose.test.yaml run --build --rm tests python -m pytest -q -p no:cacheprovider tests/test_search.py
docker compose -f compose.test.yaml run --build --rm tests python -m pytest -q -p no:cacheprovider tests/test_resilience.py
docker compose -f compose.test.yaml run --build --rm tests python -m pytest -q -p no:cacheprovider tests/test_telemetry.py
docker compose -f compose.test.yaml run --build --rm tests python -m pytest -q -p no:cacheprovider tests/test_quality.py
docker compose -f compose.test.yaml run --build --rm tests python -m pytest -q -p no:cacheprovider tests/test_submission_demo.py
```

Phần `python -m pytest ...` sau tên service thay thế toàn bộ lệnh mặc định của container. Vì vậy các ví dụ ghi lại cả `python -m pytest` và tùy chọn tắt cache. Dockerfile dùng `COPY` để đưa source và test vào image. Giữ `--build` khi vừa sửa file để pytest nhận được phiên bản mới.

## 3. Chạy một hàm hoặc một bộ tham số để tìm lỗi

**Bước 1.** Liệt kê các trường hợp pytest tìm thấy trong file. `--collect-only` giúp lấy đúng tên trước khi chạy.

```powershell
docker compose -f compose.test.yaml run --build --rm tests python -m pytest -q -p no:cacheprovider --collect-only tests/test_resilience.py
```

**Bước 2.** Chọn một dòng. Pytest gọi chuỗi `đường_dẫn_file::tên_hàm` là *node ID*. Ví dụ dưới đây chỉ chạy tình huống breaker mở, cho phép một lượt thăm dò phục hồi và nhận kết quả muộn từ một lượt cũ.

```powershell
docker compose -f compose.test.yaml run --build --rm tests python -m pytest -vv -p no:cacheprovider tests/test_resilience.py::test_open_single_probe_and_stale_success
```

**Bước 3.** Với hàm có nhiều bộ tham số, truyền tên hàm để chạy tất cả các bộ của hàm đó. Muốn chỉ chạy một bộ, chép **nguyên node ID có phần nằm trong dấu ngoặc vuông** từ kết quả collect và đặt trong dấu nháy đơn. `-vv` hiện tên từng trường hợp và chi tiết assertion. Thêm `-x` nếu muốn dừng ngay ở lỗi đầu tiên.

## 4. Chạy trực tiếp bằng Python trên Windows

**Bước 1.** Tại thư mục gốc, kiểm tra Python 3.12. Nếu project chưa có môi trường ảo `.venv`, tạo nó bằng lệnh thứ hai. Nếu đã có thì dùng lại và kiểm tra phiên bản bằng lệnh cuối.

```powershell
py -3.12 --version
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe --version
```

**Bước 2.** Cài dependency vào đúng môi trường ảo. File requirements dành cho phát triển đã bao gồm các gói runtime và pytest. Gọi thẳng Python trong `.venv` giúp các lệnh dùng cùng interpreter mà không cần kích hoạt môi trường. [Danh sách dependency](../../requirements-dev.txt)

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

**Bước 3.** Chọn một trong ba lệnh theo phạm vi muốn chạy. Lần lượt là toàn bộ suite, một file và một hàm. Có thể thay đường dẫn bằng bất kỳ file nào trong mục 2.

```powershell
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
.\.venv\Scripts\python.exe -m pytest -v -p no:cacheprovider tests/test_search.py
.\.venv\Scripts\python.exe -m pytest -vv -p no:cacheprovider tests/test_search.py::test_providers_overlap_and_results_are_normalized
```

## 5. Nhìn vị trí lỗi để xử lý đúng bước

| Dấu hiệu | Cách kiểm tra |
|---|---|
| Compose báo thiếu file cấu hình hoặc pytest báo `file or directory not found` | Kiểm tra `Get-Location` và `Get-Item compose.test.yaml, tests`. Chạy lại từ thư mục gốc. |
| Docker báo không kết nối được `docker_engine` | Mở Docker Desktop, chờ engine sẵn sàng và kiểm tra phần Server của `docker info`. |
| Build dừng ở `load build context` với `.pytest_cache: Access is denied` | Lỗi xảy ra trước khi pytest khởi động. Kiểm tra đang dùng Dockerfile.test của repo với lệnh COPY ghi rõ hai file Python của observability, rồi chạy lại lệnh ở mục 1. Tùy chọn tắt cache của pytest chỉ có hiệu lực khi đã vào container. |
| Python báo `No module named pytest` | Chạy lại mục 4 bước 2 bằng chính `.venv\Scripts\python.exe` mà bạn sẽ dùng để chạy test. |
| Pytest báo `not found` cho tên hàm hoặc mã thoát 5 | Chạy `--collect-only` trên file, rồi sao chép node ID thực tế. Mã 5 nghĩa là pytest không thu thập được trường hợp nào. |
| Pytest báo `FAILED` | Chạy lại node ID bị lỗi với `-vv`. Đọc dòng assertion để đối chiếu giá trị mong đợi và giá trị thực tế. Sau khi sửa, chạy lại file liên quan rồi chạy toàn bộ suite ở mục 1. |
