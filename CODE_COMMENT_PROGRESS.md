# Tiến độ kiểm kê comment mã nguồn

## Cách đọc mã Anchor · cập nhật ngày 17/12/2026

Nếu mới học lập trình, bạn có thể bắt đầu bằng một lần **chọn ngày ở trang Lọc cổ phiếu**. Bốn đoạn mã dưới đây nối tiếp nhau trong cùng một thao tác.

1. Trong `frontend/src/pages/StockScreener.tsx`, tìm `onChange={e => ...}`. Khi bạn chọn ngày, trình duyệt đưa sự kiện vào biến `e`. `e.target.value` là giá trị vừa chọn. `setSession` lưu nó vào trạng thái của React. Ngày nằm trong `queryKey` nên giao diện biết cần kết quả của ngày nào.
2. Trong cùng tệp, tìm `queryFn`. Khi cần tải dữ liệu, hàm này gọi `/global-forecasts/context`. `async` cho biết hàm trả về một kết quả có thể phải chờ. `await` tạm dừng phần tiếp theo của hàm tới khi có phản hồi. Trình duyệt vẫn có thể xử lý các thao tác khác trong lúc chờ.
3. Mở `backend/app/api/v1/endpoints/global_forecasts.py`, tìm `@router.get("/context")`. Dòng bắt đầu bằng `@` gắn đường dẫn với hàm Python ngay bên dưới. `def context(...)` khai báo hàm. `return gold_screen(...)` gọi hàm đọc dữ liệu trong `backend/app/services/global_screen.py` rồi trả kết quả về cho FastAPI. Trong kết quả, `count` đếm các hàng phù hợp trước khi giới hạn số hàng gửi về.
4. Trở lại `frontend/src/lib/stockScreen.ts`, đọc `sessionRows` rồi `filterObservations`. Ví dụ, nếu danh mục gồm FPT và NSC nhưng bảng đầy đủ của phiên chỉ có giá FPT, giao diện thêm một hàng NSC có `close: null`. Nếu API cho biết còn hàng giá chưa tải hết, hàm trả về các hàng đã nhận. `filter` giữ các hàng hợp với lựa chọn của người dùng. Bạn có thể xem đầu vào và kết quả mong đợi ngay trong `frontend/tests/stockScreen.test.mjs`.

### Những ký hiệu gặp lại ở các phần khác

| Đoạn mã | Cách đọc |
| --- | --- |
| `row => row.symbol` | Nhận một hàng tên `row` rồi trả trường `symbol` của hàng đó. Khi truyền hàm này cho `map`, mỗi hàng cho ra một mã. |
| `const [session, setSession] = useState("")` | Tách hai giá trị React trả về. `session` là giá trị hiện tại. Gọi `setSession(...)` yêu cầu React cập nhật giá trị và hiển thị lại. |
| `snapshot?.rows ?? []` | Nếu đã có `snapshot` thì đọc thuộc tính `rows`. Nếu kết quả là `undefined` hoặc `null` thì dùng mảng rỗng. |
| `def repair_sessions(..., *, apply=False)` | Các dòng thụt vào thuộc thân hàm. Sau dấu `*`, người gọi phải ghi tên tham số như `apply=True`. Giá trị mặc định ở đây cho phép kiểm tra trước khi ghi dữ liệu. |
| `def reply(self, ...) -> dict[str, Any]` | Đây là phương thức của lớp Agent. `self` trỏ đến đối tượng đang xử lý. Phần sau mũi tên mô tả kiểu kết quả dự kiến, một từ điển có khóa kiểu chuỗi. |
| `for rank, key in enumerate(ranking)` | Với mỗi tài liệu trong bảng xếp hạng, lấy cùng lúc vị trí và mã tài liệu. Trong `backend/app/agent/retrieval.py`, vị trí này quyết định số điểm được cộng. |
| `assert ...` | Trong bài kiểm thử, điều kiện phải đúng. Nếu sai, Python báo lỗi tại phép kiểm tra để người đọc so kết quả thực tế với kết quả mong đợi. |

### Phạm vi của lượt rà soát hiện tại

- Đã rà 451 tệp Python. Tìm thấy chú thích tiếng Việt ngay trước khai báo hoặc ở đầu chuỗi mô tả cho 2.368 hàm/phương thức và 198 lớp, kể cả các hàm lồng nhau trong bài kiểm thử. Phép đếm này đo sự hiện diện của lời giải thích. Độ chi tiết phụ thuộc vào từng hàm.
- Đã rà 106 tệp JavaScript, TypeScript và TSX của dự án, gồm giao diện, bài kiểm thử và công cụ làm slide. Các luồng có nhiều bước được giải thích thêm cạnh đoạn mã, chẳng hạn lúc đọc phản hồi Agent theo từng phần, đổi bộ lọc theo ngày và ghép các mã còn thiếu.
- Các script vận hành và cấu hình có chú thích tại nơi định dạng cho phép. Notebook minh họa có chú thích tiếng Việt ở cả 14 ô mã. Tệp `package.json` ở gốc khai báo gói `pptxgenjs` dùng để tạo PowerPoint. Tệp `frontend/package.json` khai báo các thư viện và lệnh chạy web. JSON chuẩn yêu cầu giữ phần giải thích trong tài liệu.
- Phạm vi gồm tệp đang được Git theo dõi và tệp mới của dự án mà Git liệt kê. Thư viện cài sẵn, tệp khóa phiên bản sinh tự động, sản phẩm build và dữ liệu lưu trong kho nằm ngoài phạm vi chú thích. Các bảng bên dưới ghi lại những lần kiểm kê trước.

**Kiểm tra trong lượt này.** Giao diện qua kiểm tra kiểu TypeScript, build Vite và cả 9 bài kiểm thử. Nhóm 117 bài backend liên quan có 116 bài đạt và một bài bỏ qua vì cơ sở dữ liệu chưa khả dụng trong lần chạy. Cấu trúc Python và cây cú pháp TypeScript/JavaScript đã được đối chiếu qua các lượt sửa. Các script PowerShell đã được phân tích cú pháp và đối chiếu các thành phần lệnh.

## Phạm vi và phương pháp

- Ảnh chụp tại thời điểm kiểm kê ngày 2026-12-08. Nguồn danh sách: `git ls-files` và `git status --short --untracked-files=all`; lấy file tồn tại, đã theo dõi hoặc chưa theo dõi nhưng không bị Git ignore. Không dùng AST để công nhận tính đầy đủ hoặc chính xác của comment.
- Bao gồm mã, script, notebook và cấu hình phát triển/thực thi theo phần mở rộng hoặc tên file; bao gồm mẫu môi trường nhưng không ghi nội dung. Loại dependencies, lockfile sinh tự động, cache, build, dữ liệu, báo cáo dữ liệu, tài liệu thuần và file nhị phân. Các thư mục loại theo thành phần đường dẫn: `.git`, `.next`, `.pytest_cache`, `.ruff_cache`, `.venv`, `__pycache__`, `build`, `coverage`, `data`, `dist`, `logs`, `minio_data`, `node_modules`, `venv`.
- Giới hạn: phạm vi file bị Git ignore chưa được xác minh; không quét file bị Git ignore ngoài danh sách tracked; mã tự viết nằm trong thư mục bị loại, file không thuộc quy tắc tên/đuôi, hoặc file bị xóa không nằm trong bảng. Quy tắc tên/đuôi là phân loại theo đường dẫn, không xác minh quyền tác giả hay nội dung từng file. Không đọc hoặc công bố secrets.
- Đối chiếu cả diff chưa stage và đã stage, không dùng textconv/external diff. Dò dấu hiệu comment theo dòng thay đổi (`#`, `//`, `/*`, `*`, `<!--`, dấu docstring); đây là heuristic, có thể bỏ sót comment nội dòng hoặc nhầm với cú pháp khác. Theo ảnh chụp ban đầu, file trong phạm vi có thay đổi Git được xếp **ĐANG XỬ LÝ/RÀ SOÁT**, file khác là **CHƯA XỬ LÝ**; không suy luận hoàn thành từ thay đổi Git. Sáu file cập nhật trong lượt này được ghi **ĐÃ COMMENT — ĐANG RÀ SOÁT**: đã bổ sung comment nhưng chưa có kiểm tra độc lập về mức độ đầy đủ và chính xác.

## Số lượng và trạng thái Git

- Bảng có **542 file** đã được xử lý. Trong đó **539 file có chú thích trực tiếp** và **3 file cấu hình được giải thích bên dưới**. Trạng thái đang rà soát ghi nhận mức độ chi tiết khác nhau giữa các file.
- Diff chưa stage: 163 file; diff đã stage: 0 file. Git status trước khi tạo báo cáo: 163 file modified chưa stage, 1 file untracked (`.cursor/rules/code-comments.mdc`, là tài liệu quy tắc nên ngoài bảng). Không suy luận trạng thái hoàn thành từ modified.
- Heuristic phát hiện dấu comment trong 162 file thuộc phạm vi; những file modified còn lại vẫn cần rà soát. Phân bố theo đuôi: `(không đuôi)`: 13, `.bat`: 7, `.cmd`: 1, `.conf`: 1, `.css`: 1, `.example`: 3, `.html`: 1, `.ini`: 1, `.ipynb`: 1, `.js`: 2, `.json`: 4, `.mako`: 1, `.ps1`: 11, `.py`: 395, `.sh`: 5, `.toml`: 1, `.ts`: 22, `.tsx`: 65, `.txt`: 1, `.vbs`: 2, `.yml`: 4.
- Báo cáo này được tạo sau khi chụp status, nên chưa xuất hiện trong kết quả status trước đó.

## Cập nhật lượt này

- Sáu file được đánh dấu bên dưới đã được đọc và bổ sung comment cho các hàm và khối. Theo kết quả các agent đã kiểm tra, AST trước/sau và cú pháp đã được kiểm tra; `git diff --check` đạt. Các kiểm tra này không xác nhận độc lập độ đầy đủ hoặc chính xác của comment, nên cả sáu vẫn đang rà soát.
- Trạng thái Git và heuristic bên trên là số liệu của ảnh chụp ban đầu, không khẳng định là trạng thái Git hiện tại. Phạm vi ignore chưa được xác minh.

### Lượt tiếp theo: backtesting

- `portfolio.py`, `simulator.py`, `worker.py`: đã đọc toàn bộ, giữ comment hữu ích, bổ sung comment tiếng Việt cho hàm và các khối quan trọng; tự đối chiếu comment với mã. Đã sửa hai comment tiếng Anh có diễn giải sai về tổng chi phí mua và chi phí đóng vị thế.
- Đã chụp bản trước khi sửa ngoài repository; AST trước/sau của từng file giống nhau, `compile` thành công và `git diff --check` toàn repository đạt tại thời điểm kiểm tra. Chưa chạy test thực thi; AST và kiểm tra cú pháp không chứng minh hành vi hoặc độ đầy đủ comment. Chưa kiểm tra độc lập, nên ba file vẫn đang rà soát; các file backtesting khác không được xử lý trong lượt này.

### Lượt tiếp theo: engine và catalog

- `engine.py` và `strategy_catalog.py`: đã đọc toàn bộ, giữ comment hữu ích, bổ sung lần lượt 17 và 18 dòng comment tiếng Việt cho hàm và các khối xử lý; tự đối chiếu với mã. Hai file được ghi **ĐÃ COMMENT — ĐANG RÀ SOÁT**, chưa có kiểm tra độc lập về tính đầy đủ hoặc chính xác.
- Bản trước khi sửa được lưu ngoài repository trong vùng tạm của phiên. AST trước/sau giống nhau và `compile` thành công cho từng file; `git diff --check` giới hạn ba file của lượt này đạt. Chưa chạy test thực thi; các kiểm tra không chứng minh hành vi hoặc chất lượng và độ bao phủ comment. Số liệu Git và phạm vi vẫn theo ảnh chụp ban đầu, không phải kiểm kê mới.

### Luồng dữ liệu, dự báo và giao diện

- Bổ sung chú thích tiếng Việt trong 30 file thuộc các luồng khởi động API, pipeline Bronze → Silver → Gold, chỉ báo và đặc trưng, huấn luyện và dự báo, Walk-forward và các trang giao diện chính. Danh sách dưới đây ghi nhận file đã được bổ sung chú thích và vẫn đang rà soát.
- So sánh cấu trúc mã Python trước và sau khi bổ sung chú thích. Các trang TSX được đối chiếu mã JavaScript sinh ra sau khi bỏ chú thích trong lượt chỉnh sửa thứ hai. Kiểm tra TypeScript và build Vite đạt khi ghi vào thư mục tạm. Windows chặn ghi đè vào thư mục build cũ.
- Bộ kiểm thử backend chạy với lưu trữ cục bộ và tác vụ cập nhật nền tắt. Kết quả có 1.763 bài đạt, 22 bài bỏ qua và 5 cảnh báo.

- Vite trả về trang HTML cho cả bảy đường dẫn giao diện. Công cụ mở trình duyệt gặp lỗi khởi tạo trên Windows, nên chưa xác minh hiển thị và thao tác trên trang.
- API cục bộ đọc được giá và chỉ báo của AMGN, danh sách mã, trạng thái hệ thống, cấu hình backtest và báo cáo Walk-forward đã lưu. Dashboard và API trạng thái các tầng của AMGN quá thời gian chờ 15 giây. Dashboard và chỉ báo của VCB trả về thiếu dữ liệu lakehouse. API dự báo đã công bố báo cơ sở dữ liệu không khả dụng.
- Phiên chạy API dùng lưu trữ cục bộ và tắt tác vụ cập nhật nền. Chưa kiểm tra luồng tải giá bên ngoài, MinIO, MySQL hoặc làm mới theo lịch.

## Hoàn tất danh sách ngày 2026-12-08

- Trong lượt này, đã bổ sung chú thích trực tiếp cho 498 file thuộc API, tầng dữ liệu, dự báo, backtesting, giao diện, bộ kiểm thử, script và cấu hình. Các luồng chính được giải thích theo hàm và khối xử lý. Nhiều test và script phụ trợ chỉ có phần giải thích mục đích đầu file.
- Notebook demo có chú thích trong cả 14 ô mã. Các ô nguồn ban đầu thiếu ký tự xuống dòng giữa các phần tử của mảng JSON. Đã khôi phục xuống dòng, đối chiếu cấu trúc Python với các dòng gốc và kiểm tra cú pháp của từng ô. Đầu ra đã lưu và metadata được giữ nguyên. Notebook cần dữ liệu MinIO để chạy thực tế.
- TypeScript đọc chú thích theo định dạng JSONC trong hai file tsconfig. Frontend qua kiểm tra kiểu và build Vite vào thư mục tạm vì Windows chặn thao tác ghi đè vào thư mục dist cũ.
- Chạy lại pytest với lưu trữ cục bộ và tắt tác vụ nền. Kết quả có 1.763 bài đạt, 22 bài bỏ qua và 5 cảnh báo. Lượt này xác minh mã và bản build. Kiểm tra tương tác trình duyệt và các kết nối đến dịch vụ triển khai vẫn còn các giới hạn đã ghi ở trên.

### Các cấu hình được giải thích ngoài file

- `backend/.python-version` ghi phiên bản Python 3.12 cho công cụ quản lý phiên bản Python. Tệp dùng một dòng phiên bản thuần.
- `frontend/package.json` khai báo thông tin dự án npm, các lệnh dev, build và preview. dependencies dành cho thư viện giao diện và truy cập API. devDependencies chứa công cụ kiểm tra kiểu, đóng gói và xử lý CSS.
- `frontend/vercel.json` cấu hình Vercel dùng Vite, gọi npm run build, xuất thư mục dist và chuyển tiếp đường dẫn /api đến máy chủ backend được khai báo trong rewrites.
- Hai file JSON trên được giữ đúng định dạng JSON chuẩn.

## Lệnh kiểm tra

```sh
git status --short --untracked-files=all
git ls-files
git -c core.safecrlf=false diff --no-ext-diff --no-textconv --no-color --unified=0
git -c core.safecrlf=false diff --cached --no-ext-diff --no-textconv --no-color --unified=0
```

Các lệnh diff có thể chứa nội dung nhạy cảm trong môi trường cục bộ; báo cáo chỉ tổng hợp, không sao chép nội dung diff. Mã nguồn trong các lượt ghi trên được bổ sung hoặc sửa chú thích. Kết quả kiểm thử thực thi được ghi ở mục kiểm tra tương ứng.

## Danh sách từng file

| File | Trạng thái |
|---|---|
| `.env.example` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `.gitattributes` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `.github/workflows/checks.yml` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `.github/workflows/daily-ingest.yml` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `.gitignore` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/.gitignore` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/bench_pdf.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/build_full_thesis.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/build_thesis.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/check_citations.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/check_dup_images.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/check_mau5.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/check_numbering.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/check_pdf.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/check_pdf_layout.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/check_refs.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/check_refs_semantic.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/check_table_widths.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/check_thesis_standards.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/dbg_list.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/diff_body.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/diff_edited.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/docx_kit.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/export_pdf.ps1` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/export_pdf.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/fix_table_size.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/gen_figures.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/gen_figures_data.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/gen_figures_extra.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/inspect_edited.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/inspect_thesis.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/list_refs.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/part2_frontmatter.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/part2b_abstract.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/part3_intro_ch1.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/part4_ch2_ch3.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/part5_ch4_ch5.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/part6_ch6_conclusion.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/render_check.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/render_pages.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/render_preview.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/shared.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `KHOA_LUAN/show_toc.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `Makefile` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `anki/build_all.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `anki/deck_builder.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `anki/repair_json.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `anki/verify_build.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/.dockerignore` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/.env.local.example` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/.gitignore` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/.python-version` | GIẢI THÍCH TRONG BÁO CÁO |
| `backend/Dockerfile` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/alembic.ini` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/alembic/env.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/alembic/script.py.mako` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/alembic/versions/0001_initial.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/alembic/versions/0002_predictions.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/alembic/versions/0003_agent_mediumtext.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/alembic/versions/0004_prediction_scoring.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/alembic/versions/0005_prediction_staleness.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/alembic/versions/0006_prediction_revisions.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/alembic/versions/0007_forecast_provenance.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/alembic/versions/0008_prediction_precision.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/agent/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/agent/agent.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/agent/llm_client.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/agent/markdown_normalizer.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/agent/prompts.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/agent/tool_registry.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/agent/tools/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/agent/tools/fundamental_tools.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/agent/tools/stock_tools.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/agent/tools/system_tools.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/agent/tools/walkforward_tools.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/dependencies.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/endpoints/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/endpoints/admin.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/endpoints/agent.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/endpoints/backtesting.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/endpoints/dashboard.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/endpoints/data.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/endpoints/forecasting.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/endpoints/health.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/endpoints/indicators.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/endpoints/market.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/endpoints/pipeline.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/endpoints/quality.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/endpoints/stocks.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/api/v1/router.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/benchmark.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/engine.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/metrics.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/portfolio.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/simulator.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/strategies/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/strategies/ma_crossover.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/strategies/rsi_strategy.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/strategy_base.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/strategy_catalog.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/trade.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/walk_forward.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/backtesting/worker.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/core/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/core/config.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/core/constants.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/core/data_integrity.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/core/exceptions.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/core/heavy_worker.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/core/logging_config.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/core/quality_gate.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/core/request_gate.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/core/security.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/core/seeding.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/alpha_vantage_provider.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/base.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/enhanced_fundamental_provider.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/factory.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/finnhub_provider.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/macro_provider.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/market_index_provider.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/multi_source.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/orderbook_provider.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/ssi_vn_provider.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/stooq_provider.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/time_utils.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/web_scraper_provider.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/yahoo_http_provider.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/data_sources/yfinance_python_provider.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/base.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/models/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/models/agent_conversation.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/models/backtest_run.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/models/model_run.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/models/pipeline_run.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/models/prediction.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/models/prediction_revision.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/models/user.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/repositories/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/repositories/backtest_repository.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/repositories/conversation_repository.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/repositories/model_repository.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/repositories/pipeline_repository.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/repositories/prediction_repository.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/database/session.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/features/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/features/advanced_features.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/features/feature_engineering.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/features/macro_features.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/features/price_features.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/features/target_features.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/features/technical_features.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/arima.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/base.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/dataset.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/evaluator.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/light_forecast.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/linear_regression.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/lstm.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/lstm_network.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/model_registry.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/multistep.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/predictor.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/preprocessing.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/sessions.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/trainer.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/uncertainty.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/forecasting/universe_training.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/indicators/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/indicators/bollinger.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/indicators/ema.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/indicators/macd.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/indicators/rsi.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/indicators/service.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/indicators/sma.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/bronze.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/dedupe.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/exchange_timezone.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/forming_bar.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/frame_cache.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/fundamentals_silver.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/gold.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/local_storage.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/minio_storage.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/parallel_write.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/parquet_manager.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/pipeline.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/plausibility.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/scale_repair.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/session.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/silver.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/spark_session.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/storage_base.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/lakehouse/storage_factory.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/main.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/pipelines/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/pipelines/orchestrator.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/pipelines/worker.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/schemas/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/schemas/agent.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/schemas/backtesting.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/schemas/common.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/schemas/dashboard.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/schemas/forecasting.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/schemas/indicator.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/schemas/stock.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/__init__.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/agent_service.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/auto_refresh.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/backtest_service.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/crawler_service.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/dashboard_service.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/data_ingestion_service.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/forecast_backfill.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/forecast_scoring.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/forecasting_service.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/indicator_service.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/market_service.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/next_session_forecast.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/pipeline_service.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/quality_gate_service.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/symbol_catalog.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/universe_forecast.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/app/services/walk_forward_report_service.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/crontab` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/daily_refresh.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/entrypoint.sh` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/migrate_to_minio.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/pyproject.toml` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/requirements.txt` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/analyze_ohlc.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/audit_agent_symbol_smoke.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/audit_layer_coverage.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/audit_live_universe.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/audit_symbol_capabilities.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/audit_universe_coverage.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/audit_vn_dedupe.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/backfill_forecast_ledger.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/backfill_global.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/backfill_gold.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/backfill_missing_days.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/backfill_silver_gold.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/backfill_thin_history.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/backup_bronze.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/bootstrap_infrastructure.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_agent_name.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_api_sessions.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_backtest_params.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_brand_mark.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_coverage.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_day_coverage.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_dead_symbols.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_epoch_symbols.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_epoch_timestamps.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_forecast_shape.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_gap_rule_collisions.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_latest_date.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_layer_divergence.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_max_trade_date.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_minio_api.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_missing_symbols.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_mysql_counts.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_port_forward.sh` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_port_stability.sh` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_stale_banner.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_thesis_markdown.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_thesis_style.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_universe_alive.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_unserved_symbols.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_vn_data_loss.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/check_wsl_keepalive.sh` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/classify_mismatches.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/count_layer_objects.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/diagnose_calendar_gaps.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/diagnose_dst_stamps.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/diagnose_duplicates.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/diagnose_gold_calendar.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/diagnose_lstm_saturation.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/diagnose_missing_day.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/diagnose_row_sources.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/diagnose_silver_calendar.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/e2e_api_check.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/e2e_edge_check.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/e2e_feature_check.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/e2e_ui_check.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/e2e_web_check.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/e2e_write_check.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/enable_pagefile.ps1` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/experiment_cross_sectional.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/experiment_lstm_scalers.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/experiment_predictable_targets.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/fast_cross_sectional.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/ingest_all.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/ingest_historical.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/ingest_vn.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/init_database.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/inspect_layer_divergence.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/inspect_stored_rows.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/measure_forecast_bias.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/measure_forecast_shape.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/measure_lstm_drift.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/measure_lstm_ratio.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/measure_lstm_scaler.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/measure_parallel_training.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/probe_ceiling_across_symbols.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/probe_forecast_ceiling.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/probe_yahoo_period_boundary.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/publish_forecasts.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/purge_epoch_partitions.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/purge_fabricated_rows.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/purge_fake_predictions.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/purge_implausible_bronze.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/purge_impossible_predictions.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/purge_symbol_bronze_junk.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/read_lineage.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/rebuild_gold.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/reduce_em_dash.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/reingest_window.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/relay_diag.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/relay_ports.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/repair_bronze.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/repair_live_universe.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/repair_prediction_scores.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/replay_provider_for_day.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/resume_backfill.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/run_agent.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/run_multi_symbol_walkforward.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/run_pipeline.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/run_scheduled_job.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/run_spark_pipeline.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/scan_divergence_fast.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/schedule_batch.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/seed_database.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/show_multibar_days.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/smoke_all_routes.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/start_relay.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/sync_models_to_vps.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/test_alpha_vs_beta.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/test_cross_sectional.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/test_signal_as_strategy.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/train_models.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/train_representative_models.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/train_universe.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/transform_to_silver.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/update_thesis_results.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/validate_cross_sectional_signal.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/validate_session_fix.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/validate_uncertainty.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/verify_against_source.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/verify_cross_sectional.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/verify_latest_fast_path.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/verify_layers.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/verify_thesis_numbers.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/verify_vn_signal.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/verify_windowed_stats.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/walk_forward_alpha.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/wsl_keepalive.vbs` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/wsl_py.sh` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/wslc.cmd` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/scripts/wslc.vbs` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/start_backend.bat` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/_build_health_md.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/_system_audit.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/conftest.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/smoke_all.ps1` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/smoke_final.ps1` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/smoke_v2.ps1` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/smoke_v3.ps1` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_accuracy_report.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_agent_universe.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_audit_regressions.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_backtest_accounting.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_backtest_benchmark.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_backtest_validation.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_backtest_walk_forward.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_backtesting.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_chart_history.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_currency_consistency.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_dedupe.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_exchange_timezone.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_features.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_forecast_chart.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_forecast_plausibility.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_forecast_scoring.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_forecast_session_calendar.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_forecast_staleness.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_forecasting.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_forecasting_arima.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_forecasting_lstm.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_forming_bar.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_forming_snapshot_classification.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_frame_cache.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_fundamentals_pipeline.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_health.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_indicators.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_lakehouse_read_write_performance.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_launcher_config.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_light_path_matches_full_path.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_local_storage_prefix.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_no_fake_data.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_no_missing_imports.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_pipeline_run_status.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_plausibility.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_publication_integrity.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_quality_gate.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_refresh_watermark.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_restatement_propagation.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_scale_contaminated_training.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_scale_repair.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_session.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_silver_divergence_recovery.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_silver_validation.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_source_agreement_exclusions.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_status_freshness_warning.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_time_utils.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_uncertainty.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_validation.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/test_yahoo_http_boundary.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `backend/tests/verify_real_data.py` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `clean-c-drive.bat` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `docker-compose.minimal.yml` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `docker-compose.yml` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `docs/notebooks/lakehouse_demo.ipynb` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `enable-pagefile.bat` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `fix-pagefile.bat` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/.dockerignore` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/.env.example` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/.gitignore` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/Dockerfile` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/index.html` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/nginx.conf` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/package.json` | GIẢI THÍCH TRONG BÁO CÁO |
| `frontend/postcss.config.js` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/App.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/api/agent.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/api/backtesting.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/api/client.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/api/forecasting.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/api/indicators.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/api/quality.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/api/stocks.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/agent/ChatBox.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/agent/ChatMessage.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/agent/Markdown.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/agent/ToolCallDisplay.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/backtesting/BacktestParameterForm.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/backtesting/MultiSymbolWalkForward.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/backtesting/SingleSymbolBacktest.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/backtesting/SingleSymbolWalkForward.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/backtesting/VerdictPanel.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/charts/CandlestickChart.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/charts/DashboardCharts.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/charts/EquityCurve.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/charts/ForecastChart.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/charts/IndicatorChart.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/charts/PriceChart.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/charts/VerifiedForecastChart.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/BarIntervalSelector.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/BrandMark.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/ChartTimeControls.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/ChartViewToggle.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/DataTable.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/EmptyState.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/ErrorBoundary.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/ErrorState.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/Explainer.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/KeyStatistics.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/Loading.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/PageHeader.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/Panel.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/QuoteHeader.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/Sparkline.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/SubTabs.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/SymbolSearch.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/ThemeToggle.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/common/TimeRangeSelector.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/dashboard/LakehouseWatchlist.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/dashboard/MetricCard.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/dashboard/NextSessionCard.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/dashboard/RecentActivity.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/forecasting/ForecastBaselinePanel.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/forecasting/ForecastUncertaintyPanel.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/forecasting/ForecastVerification.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/forecasting/PublishedForecastComparison.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/layout/Header.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/layout/MainLayout.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/layout/MarketTape.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/layout/NavBar.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/quality/QualityGatePanel.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/ui/badge.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/ui/button.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/ui/checkbox.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/ui/input.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/components/ui/select.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/hooks/useBacktest.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/hooks/useForecast.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/hooks/useMarket.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/hooks/useMarketBusy.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/hooks/useStocks.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/hooks/useTheme.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/index.css` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/lib/i18n.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/lib/utils.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/main.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/pages/AIAgent.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/pages/Backtesting.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/pages/Dashboard.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/pages/Forecasting.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/pages/MarketData.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/pages/SystemStatus.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/pages/TechnicalAnalysis.tsx` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/types/agent.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/types/backtesting.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/types/forecasting.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/types/stock.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/utils/backtestLabels.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/utils/constants.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/utils/format.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/utils/resample.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/src/vite-env.d.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/tailwind.config.js` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/tsconfig.json` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/tsconfig.node.json` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `frontend/vercel.json` | GIẢI THÍCH TRONG BÁO CÁO |
| `frontend/vite.config.ts` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `make.ps1` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `minio/Dockerfile` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `scripts/wsl-command.ps1` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `start-all.bat` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `start-all.ps1` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `start-docker-daemon.bat` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `start-docker-daemon.ps1` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `stop-all.bat` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
| `stop-all.ps1` | ĐÃ COMMENT — ĐANG RÀ SOÁT |
