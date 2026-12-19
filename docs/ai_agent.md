# Anchor AI Agent

> **Cập nhật 18/12/2026:** Agent hiện có công cụ `market_news` đọc RSS VnExpress Kinh doanh theo yêu cầu. Đây là truy xuất trực tiếp, không lưu tin vào Lakehouse, không có route tin tức riêng và không dùng tin để huấn luyện dự báo. Các báo cáo cũ nói “gỡ tin tức” đang nói về pipeline lưu trữ và giao diện tin tức.

Anchor giữ luồng nhanh cho chào hỏi, định nghĩa đã biết, giá theo ngày và mô phỏng có tham số rõ ràng bằng Python. Khi Gemini sẵn sàng, các câu hỏi mở được gửi kèm lịch sử hội thoại có giới hạn để mô hình trả lời trực tiếp hoặc chọn công cụ. Câu trả lời không có lời gọi công cụ không còn bị bỏ đi mặc định. Các yêu cầu số liệu vẫn dùng công cụ và lớp kiểm chứng; câu hỏi kiến thức không cần quét danh mục MinIO. Luồng phân tích sâu kết hợp dữ liệu và tài liệu. Chẳng hạn, khi hỏi “Tại sao AAPL giảm và tin tức nào liên quan?”, Anchor tra giá và tìm tiêu đề tin song song. Tiêu đề chỉ cho biết có tin liên quan, chưa chứng minh nguyên nhân.

## Học từ lời sửa trong chat

Bạn có thể sửa ngay trong lượt kế tiếp. Khi thấy dòng “Mình đã ghi nhớ”, hãy mở cuộc trò chuyện mới trên cùng trình duyệt để thử lại.

| Bạn hỏi | Bạn sửa ở lượt kế tiếp | Lần sau thử hỏi |
| --- | --- | --- |
| giá nhà táo | ý mình là AAPL | giá nhà táo ngày 14/12 |
| chốt sổ FPT | ý mình là xem giá | chốt sổ BID ngày 14/12 |
| đọ sức FPT và BID | ý mình là so sánh | đọ sức AAPL và MSFT |
| hụt đỉnh là gì? | ý mình là drawdown | giải thích hụt đỉnh |

Trong [learning.py](../backend/app/agent/learning.py), hàm `_shape` giữ lại cách diễn đạt và thay vị trí từng mã bằng ký tự `#`. Hàm `resolve` điền mã và ngày từ câu mới. Chỉ khi `verified` kiểm tra được công cụ, tham số, mã, phiên và giá hợp lệ, dịch vụ mới lưu mẫu cùng lượt sửa trong MySQL. Lần hỏi tiếp theo vẫn chạy công cụ để lấy dữ liệu.

Anchor đọc tối đa 100 lượt gần nhất gồm lời sửa đã học và các lần áp dụng mẫu bị đánh giá 👎 theo định danh trình duyệt. Mẫu mới hơn được ưu tiên. Xóa cuộc trò chuyện trên web cũng xóa các mẫu và đánh giá trong đó. API hỗ trợ xóa riêng từng lượt. Nếu có bản cũ hơn, bản cũ có thể được dùng lại. Người dùng chung hồ sơ trình duyệt cũng dùng chung bộ nhớ này.

Phạm vi hiện tại gồm biệt danh nhiều từ khi hỏi giá, mẫu hỏi giá một mã, so sánh giá hai mã và cách gọi riêng của thuật ngữ. Với thuật ngữ, lời sửa cần trùng một tên trong `GUIDE_NAMES`. Anchor chỉ lưu liên kết tới chủ đề sau khi đối chiếu đúng nội dung đã duyệt. Phiếu 👎 trên lượt áp dụng sẽ ngừng dùng mẫu đó. Không tự cập nhật trọng số Gemini, không tự học từ câu do AI tạo và không ghi nhớ xuyên phiên khi mất kết nối MySQL.

## Bảy module

| Module | Cách vận hành |
| --- | --- |
| Gemini Orchestrator | `agent.py` và `orchestration.py` gửi câu hỏi, mã, ngữ cảnh rút gọn và schema cho Gemini Function Calling. Backend hợp nhất với các truy vấn bắt buộc, loại lệnh trùng và giới hạn sáu lệnh. |
| Structured Retrieval | `tool_registry.py` kiểm tra tham số qua Pydantic và gọi các dịch vụ Python hiện có để đọc Lakehouse, tính chỉ báo, dự báo hoặc backtest. Các lệnh độc lập dùng chung nhóm tám luồng. |
| Vector Retrieval | `retrieval.py` kết hợp từ khóa BM25, vector TF-IDF/SVD trong sqlite-vec và vector ngữ nghĩa E5 khi có mô hình. RRF cộng điểm theo thứ hạng, sau đó ưu tiên thuật ngữ tài chính. Agent lấy tối đa ba tài liệu mỗi truy vấn. |
| Conversation Memory | `memory.py` đọc nội dung hỏi/đáp có giới hạn và tham số từng công cụ của tối đa bốn lượt gần nhất theo chủ sở hữu và phiên. Mã/ngày/mô hình/số phiên được giữ riêng cho câu nối tiếp, không dùng lời trợ lý làm bằng chứng. MySQL lưu lịch sử lâu dài. Redis lưu tạm ngữ cảnh 15 phút và đối chiếu ID còn tồn tại trong MySQL khi đọc. |
| Evidence Aggregation | `evidence.py` kiểm tra mã, ngày phiên, giá, các giá trị hữu hạn, mô hình, số phiên dự báo, mốc tham chiếu và xung đột giữa các nguồn. Kết quả lỗi bị loại trước khi tổng hợp. |
| Response Generation | Gemini nhận câu hỏi và tối đa 1.100 ký tự mỗi nguồn được phép. Lượt này không có công cụ. Backend giữ nguyên số liệu đã kiểm tra và chỉ thêm phần diễn giải có mã nguồn hợp lệ như [E1]. Nếu Gemini lỗi hoặc câu trả lời vi phạm bộ lọc, Anchor hiển thị phần dữ liệu đã kiểm tra. |
| Agent Evaluation | [agent_quality.py](../backend/scripts/agent_quality.py) chạy hằng ngày qua Airflow, kiểm tra bộ câu hỏi có đáp án và tổng hợp đánh giá của người dùng. Chat ghi thời gian, tên công cụ, nguồn trả lời và số lỗi mỗi lượt mà không phải chờ bài kiểm tra này. |

## Lớp kiểm soát ý định và thông tin bắt buộc

Từ phiên bản hiện tại, `backend/app/agent/guardrails.py` chạy trước cả Gemini
và router Python. Lớp này không cố đoán mã. Nó phân biệt câu hỏi hội thoại,
câu hỏi kiến thức, câu hỏi thị trường, xếp hạng và thao tác tài chính. Với
thao tác tài chính, mã là một ô bắt buộc nếu người dùng chưa nói rõ phạm vi.

Ví dụ, `giá hôm nay`, `RSI là bao nhiêu` và `backtest với 1 triệu đồng` sẽ hỏi
lại mã. Mã đang chọn trên giao diện không được dùng thay cho mã bị thiếu.
`mã nào có giá thấp nhất` được chuyển sang luồng xếp hạng vì đây là câu hỏi
toàn danh mục. `giá HK` được xử lý bởi bộ định tuyến thị trường để hỏi người
dùng muốn xem thị trường Hồng Kông hay một mã cụ thể.

Guardrails cũng cho phép câu tiếp nối kế thừa một mã đã được xác nhận trong
lịch sử. Các mã lịch sử ngoài danh mục cấu hình vẫn được nhường cho
`_is_valid_ticker` và `stored_symbols` kiểm tra trước khi gọi công cụ. Vì vậy
lớp này chỉ ngăn trả lời sai im lặng, không tự biến một token lạ thành mã hợp
lệ.

Mục tiêu kỹ thuật là **không có câu trả lời số liệu sai do thiếu ô bắt buộc**.
Không mô hình nào bảo đảm hiểu đúng 100% mọi cách diễn đạt tự nhiên. Những
trường hợp không đủ chắc chắn phải hỏi lại, còn dữ liệu sau đó vẫn đi qua
Pydantic tool schema, kiểm tra bằng chứng và kiểm thử hồi quy.

Các kiểm thử tương ứng nằm trong
[`backend/tests/test_agent_guardrails.py`](../backend/tests/test_agent_guardrails.py).

## Hỏi tiếp trong cùng một cuộc trò chuyện

Bạn có thể thử chuỗi sau khi màn hình đang chọn ACAD.

| Câu hỏi | Cách Anchor xử lý |
| --- | --- |
| Giúp mình đối chiếu Apple với FPT hôm 14.12 xem mã nào tăng mạnh hơn? | Đổi tên Apple thành AAPL theo danh sách tên đã xác nhận và tra cả hai mã cùng ngày. |
| Giá của nó? | Hỏi lại AAPL hay FPT vì có hai đối tượng. |
| FPT | Tra FPT theo ngày 14/12 đã hỏi. |
| Không phải FPT mà là BID | Đổi mã và giữ ngày. |
| Giá của nó hôm nay? | Tra phiên mới nhất có dữ liệu của BID và ghi ngày thực tế. |

Để đọc code, bắt đầu ở [agent.py](../backend/app/agent/agent.py), hàm `reply`. [dialogue.py](../backend/app/agent/dialogue.py) xử lý các cách nói như “mã thứ hai” và lấy thứ tự mã từ tham số tra cứu đã lưu. Danh sách tên doanh nghiệp nằm trong `ALIASES` ở [retrieval.py](../backend/app/agent/retrieval.py), chỉ bao gồm một số tên đã đối chiếu.

Với câu cần Gemini lập kế hoạch, [orchestration.py](../backend/app/agent/orchestration.py) gửi kèm mã trong câu và mã của lượt trước. Gemini có thể yêu cầu `clarify_request` khi thiếu thông tin. Backend dừng kế hoạch đó trước khi tra cứu. [agent_service.py](../backend/app/services/agent_service.py) lưu trường `pending` để [memory.py](../backend/app/agent/memory.py) biết lượt trước đang chờ thông tin gì. Khi người dùng chọn mã, Anchor tra lại dữ liệu thay vì lấy giá trong lời trợ lý cũ.

Khi bạn nhập “giá HK”, “giá VN” hoặc “US”, Anchor hỏi bạn muốn xem tổng quan hay một mã cụ thể. Bạn có thể trả lời “cả thị trường” hoặc nhập mã như “0700.HK”. Nếu câu hỏi có ngày, Anchor giữ ngày đó. Với ký hiệu có hai nghĩa như TW, hãy viết “thị trường TW” để xem Đài Loan.

Phần tổng quan đếm các mã có mức thay đổi hợp lệ trong cùng phiên trên bảng **Lọc cổ phiếu**. Nếu thiếu ngày, Anchor tìm trong tối đa bảy phiên được lưu gần nhất và ghi ngày thực tế. Nếu bạn chỉ định ngày, Anchor chỉ đếm đúng ngày đó. Số liệu phản ánh phạm vi danh mục của Anchor. Để tra điểm chỉ số, nhập S&P 500, Dow Jones hoặc Nasdaq Composite. Anchor chưa có VN-Index và Hang Seng.

Trong mã nguồn, [markets.py](../backend/app/agent/markets.py) phân biệt thị trường, mã và chỉ số trước khi gọi Gemini. Hàm `parse_market` đọc yêu cầu, `route_market` xử lý câu hỏi nối tiếp và `_count_changes` đếm các mã tăng, giảm hoặc đứng giá.

Khi bạn hỏi “ngày 14.12 giá FPT như nào”, Anchor hiểu là ngày 14 tháng 12 của năm hiện tại theo giờ Việt Nam. Bạn cũng có thể viết “14/12” hoặc “14-12”. Nếu ngày đó chưa tới, Anchor hỏi lại năm cần tra. Nếu không có giá đúng ngày, Anchor ghi rõ ngày của phiên trước có dữ liệu.

Ví dụ, trên màn hình đang chọn ACAD, bạn có thể hỏi liên tiếp như sau.

| Bạn nhập | Anchor làm gì |
| --- | --- |
| So sánh AAPL và FPT | Tra từng mã và ghi lại cả hai bộ tham số. |
| Ngày 13-12 2026 á | Giữ cặp mã và tra lại theo ngày. Nếu ngày đó thiếu giá, câu trả lời ghi rõ phiên thực tế đã dùng cho từng mã. |
| Còn hôm qua thì sao? | Tính lại ngày theo giờ Việt Nam và tra lại cả hai mã. |
| Còn MSFT thì sao? | Chuyển sang MSFT và giữ ngày của lần tra trước. |

Khi đọc cuộc trò chuyện cũ chỉ lưu tham số của mã đầu tiên, Anchor tìm lại cặp mã trong yêu cầu so sánh ban đầu. Nếu bạn vừa nhập sai ngày rồi sửa, Agent có thể bỏ qua lượt sửa ngày chưa gọi được công cụ trong phạm vi bốn lượt gần nhất. Khi bắt đầu chủ đề khác, hãy nêu lại mã cần tra. Việc nối tiếp giữa các yêu cầu cần lịch sử của cùng trình duyệt và cuộc trò chuyện được lưu thành công.

## Nguồn và giới hạn

Chỉ mục xây theo nhu cầu cho từng tiến trình. Nguồn gồm hướng dẫn công khai của Anchor, tối đa 60 tiêu đề RSS Kinh doanh của VnExpress trong bảy ngày gần nhất và tối đa bốn kỳ kết quả kinh doanh qua Yahoo Finance. Chỉ mục tin được làm mới theo cửa sổ năm phút, chỉ mục báo cáo theo giờ. Agent không lưu đệm kết quả dự báo. Báo cáo ở dạng bản ghi theo kỳ, tin ở dạng tiêu đề. Kho này chưa hỗ trợ tìm toàn văn PDF hoặc các bài báo cũ. Mức độ bao phủ tin cho cổ phiếu quốc tế còn hạn chế.

Ngày tương đối tính theo giờ Việt Nam. Giá lịch sử ghi riêng ngày yêu cầu và phiên thực tế. Nếu bản ghi cách ngày tra cứu quá mười ngày lịch, Anchor báo thiếu dữ liệu. Ngưỡng này chỉ phát hiện khoảng trống lớn. Luôn xem ngày phiên khi cần xác định độ mới. Bộ lọc phần diễn giải kiểm tra trích dẫn, chữ số mới và một số phát biểu mâu thuẫn. Người đọc vẫn cần đối chiếu ý nghĩa với nguồn.

## Dữ liệu và quyền công cụ

Danh mục ở `backend/app/agent/tool_registry.py` gồm tra cứu giá, chỉ báo, báo cáo tài chính, chỉ số, sổ lệnh, dự báo, so sánh mô hình, backtest, walk-forward và thống kê hệ thống. Backtest trong chat trả kết quả tính trong bộ nhớ. Hướng dẫn công khai về storage, quyền truy cập, dự báo, đánh giá, chỉ báo và phạm vi được quản lý trong `PUBLIC_GUIDES`. Công cụ không nhận câu SQL, câu lệnh hệ điều hành, đường dẫn tệp hay tên biến môi trường để đọc tùy ý.

## API và lịch sử

Frontend tạo một UUID v4 ngẫu nhiên trong localStorage và gửi qua header `X-Anchor-Chat` với mọi yêu cầu `/api/v1/agent/*`. Client API tự tạo UUID riêng và giữ bí mật giống bearer token. Bảng `agent_conversations` lưu SHA-256 của UUID để lọc theo chủ sở hữu khi ghi, liệt kê, đọc và xóa. Ai có token đều có quyền truy cập tương ứng. Xóa localStorage sẽ mất quyền truy cập trên trình duyệt đó. Migration `0010_chat_owner` giữ nguyên các bản ghi cũ với chủ sở hữu NULL và API không hiển thị chúng.

`POST /api/v1/agent/chat` nhận thân JSON như sau.

```json
{"session_id":"demo-01","message":"So sánh AAPL và BID","symbol":"AAPL"}
```

Trường `data` của phản hồi chứa `session_id`, `message_id`, `assistant_message`, `tools`, `suggested_questions` và `tool_count`. Mỗi tin nhắn tối đa 4.000 ký tự. Mỗi tiến trình backend xử lý tối đa bốn lượt chat đồng thời. Tác vụ còn chạy sau timeout vẫn chiếm một chỗ cho đến khi hoàn tất.

Khi có `message_id`, React gọi `PUT /api/v1/agent/messages/{message_id}/feedback` để lưu đánh giá của chủ cuộc trò chuyện. Ví dụ `{"feedback":"down","reason":"date"}` báo sai ngày. Gửi `{"feedback":"up"}` để đổi sang hữu ích hoặc `{"feedback":null}` để bỏ phiếu. Lịch sử trả về `feedback` và `feedback_reason` để hiển thị lại lựa chọn.

React gọi `POST /api/v1/agent/chat/stream` với cùng header và nội dung. Mỗi dòng NDJSON chứa `evidence` nếu có bằng chứng sẵn sàng, sau đó là `data` hoặc `error`. Giao diện hiển thị bằng chứng trong lúc chờ Gemini. API chỉ gửi phần diễn giải sau khi kiểm tra toàn bộ. `planner` cho biết bên lập kế hoạch và `answer_source` cho biết nguồn câu trả lời cuối cùng.

`timings.first_content_ms` đo từ khi vào dịch vụ đến lúc có nội dung đầu tiên ở backend, `total_ms` đo đến khi dịch vụ hoàn tất. Luồng sâu có thêm thời gian lập kế hoạch, truy xuất và tổng hợp. Hai số đo chưa gồm thời gian truyền qua trình duyệt. Khi kiểm chuẩn, tách các nhóm câu hỏi và đo p50, p95 theo từng nhóm trên hạ tầng triển khai.

## Cấu hình

Cài các gói trong `backend/requirements.txt`. Đặt `LLM_PROVIDER=gemini` và `GEMINI_API_KEY` trong môi trường backend. Compose lấy khóa từ môi trường chạy Compose. Có thể chọn `GEMINI_MODEL`. Ngân sách mặc định cho lập kế hoạch dữ liệu và tổng hợp là `AGENT_PLANNER_SECONDS=5` và `AGENT_GENERATION_SECONDS=6`; lượt có thể trả lời hội thoại trực tiếp được dành ít nhất 18 giây, trong ngân sách toàn lượt. Chế độ `LLM_PROVIDER=local` dùng quy tắc Python, không phải LLM chạy trên máy và không thể trò chuyện tổng quát. Khi bật Gemini, tối đa bốn lượt hỏi/đáp rút gọn, trạng thái công cụ và phần bằng chứng được chọn có thể được gửi đến Google. Lịch sử được gửi theo thứ tự thời gian và không được dùng thay dữ liệu tài chính mới.

Compose cấp `AGENT_REDIS_URL` qua mạng nội bộ của backend. Backend chạy trực tiếp trên Windows có thể dùng Redis qua URL riêng. Nếu bỏ trống hoặc Redis lỗi, Agent đọc MySQL. Khi MySQL mất kết nối, chat vẫn chạy nhưng không khôi phục được ngữ cảnh các lượt trước.

## Phân biệt hỏi kiến thức, hỏi tính năng và chạy mô phỏng

[finance_guide.py](../backend/app/agent/finance_guide.py) nhận diện câu hỏi giải nghĩa trước khi [agent.py](../backend/app/agent/agent.py) xét lệnh mô phỏng. Khi câu có cả tên chức năng và tên chỉ số, trợ lý ưu tiên giải thích chỉ số. Nội dung lấy từ hướng dẫn có sẵn trong dự án. Ví dụ minh họa trong hướng dẫn độc lập với kết quả của từng mã.

[conversation.py](../backend/app/agent/conversation.py) nhận câu hỏi ngắn về khả năng của trợ lý. [simulation.py](../backend/app/agent/simulation.py) xử lý yêu cầu backtest, đọc số tiền và đơn vị trước khi chạy. Các ví dụ sau dùng Python cục bộ và dữ liệu lịch sử.

| Lời người dùng | Hành vi mong đợi |
| --- | --- |
| Bạn backtest đc ko? | Giải thích tính năng và hỏi mã. Không tra Coca-Cola. |
| Mô phỏng ABBV với 100 USD | Chạy chiến lược mặc định cho ABBV. |
| Mô phỏng với RSI | Nếu gửi ngay sau lượt trên, giữ ABBV và 100 USD, đổi chiến lược sang RSI. |
| So với mua và giữ thì sao? | Đối chiếu số tiền cuối kỳ và chênh lệch giữa hai tỷ suất trên cùng kỳ. |
| Mức giảm từ đỉnh là bao nhiêu? | Đọc mức giảm sâu nhất của danh mục từ kết quả mô phỏng vừa lưu. |
| Còn FPT? | Giữ chiến lược. Yêu cầu vốn mới bằng VND vì ABBV dùng USD. |
| Drawdown trong backtest là gì? | Giải thích mức giảm từ đỉnh, kèm ví dụ. Không chạy lại mô phỏng. |
| Backtest KO với 1k USD | Chạy mô phỏng cho KO với 1.000 USD. |
| Backtest RSI FPT với vốn 1 ngàng đồng | Hỏi lại số tiền vì không hiểu đơn vị. Giữ mã FPT và chiến lược RSI. |
| 1 ngàn đồng | Dùng 1.000 VND cho yêu cầu đang chờ trong cùng cuộc trò chuyện. |

### Vì sao trợ lý có thể hỏi tiếp hoặc trả lời ngay?

[domain.py](../backend/app/agent/domain.py) bổ sung 17 mục kiến thức. Khi câu hỏi diễn đạt khác tài liệu, [intent.py](../backend/app/agent/intent.py) so với ví dụ mẫu. Máy có E5 kết hợp 80% độ gần theo nghĩa và 20% độ giống cụm ký tự. Khi thiếu E5, Anchor dùng riêng độ giống cụm ký tự. Điểm cao nhất phải vượt ngưỡng và cách đủ xa chủ đề thứ hai. Điểm này dùng để chọn lời giải thích, không được dùng để quyết định mã hoặc số tiền.

Ví dụ, “Drawdown là gì?” lấy ví dụ minh họa từ hướng dẫn. Với “Mức giảm từ đỉnh là bao nhiêu?”, [backtest_context.py](../backend/app/agent/backtest_context.py) tìm lần chạy trong tối đa bốn lượt gần nhất. Python đối chiếu mã, chiến lược, ngày, vốn và phép tính **vốn cuối kỳ = vốn ban đầu × (1 + tỷ suất cả kỳ)**. Các câu giải thích lưu số thứ tự của lần chạy gốc. Khi mất lượt gốc, chuyển chủ đề hoặc đánh dấu kết quả sai, trợ lý dừng dùng kết quả đó. Một ví dụ minh họa 25% trong hướng dẫn không được dùng làm số liệu của tài khoản.

Trợ lý dùng vốn giả định 10 triệu đồng cho mã định giá bằng VND khi bỏ trống vốn. Với các đồng tiền khác, công cụ dùng mặc định 10.000 đơn vị. Người dùng có thể nhập mức khác. Mô phỏng cho phép mua một phần cổ phiếu nên kết quả với vốn nhỏ không cho biết liệu có đặt được lệnh thật. Để dùng toàn bộ chat ở chế độ không gọi API mô hình, đặt `LLM_PROVIDER=local` và khởi động lại backend. Chế độ này giới hạn khả năng trả lời câu hỏi mở. Với `gemini`, mức phí và hạn mức tùy thuộc dự án Google gắn với khóa.

## Khi nào Agent hỏi lại hoặc thử thêm nguồn?

Nếu chưa rõ mã, Anchor có thể hỏi lại trước khi gọi công cụ. Chẳng hạn, với “bạn nghĩ sao về ABV”, người dùng phải xác nhận ABBV hoặc gửi mã khác. Với “giá VN”, trợ lý hỏi bạn muốn xem thị trường hay một mã cụ thể. Một ngày đi kèm câu so sánh được áp dụng cho cả hai mã. Nếu dùng phiên trước ngày yêu cầu, câu trả lời nêu rõ ngày của dữ liệu.

Mẫu đã học chỉ tự chạy khi khớp sau chuẩn hóa. Khi mẫu mới gần nghĩa, [learning.py](../backend/app/agent/learning.py) so tối đa 32 mẫu cùng số mã của người dùng. Điểm tương đồng phải đạt 0,90. Nếu một đáp án khác cách dưới 0,03 điểm, Anchor bỏ qua gợi ý. Đây là ngưỡng kỹ thuật cần đánh giá thêm. Người dùng xác nhận gợi ý bằng cách chọn rồi gửi. Nút **Sửa cách Anchor hiểu câu hỏi** điền sẵn lời mở đầu cho lượt sửa.

Sau lượt tra đầu, [review.py](../backend/app/agent/review.py) có thể đề nghị Gemini chọn một nguồn thay thế khi tra giá hiện tại bị lỗi hoặc báo cáo không có kết quả. Backend giới hạn hai vòng lập kế hoạch, tổng cộng sáu lệnh. Gemini chỉ chọn số thứ tự hoặc dừng. Mã và tham số do backend kiểm soát. Không thay giá lịch sử hay dự báo bằng giá mới nhất. Nếu giá đã được khôi phục, nhật ký vẫn giữ lỗi lần đầu. Trên web, một nguồn được ẩn nhãn kỹ thuật, nhiều nguồn hiện “Nguồn 1”, “Nguồn 2”.

## Cài tìm kiếm theo nghĩa

Sau khi cài requirements, chạy trong thư mục backend rồi khởi động lại API.

```powershell
.\.venv\Scripts\python.exe -m scripts.setup_agent_embeddings
```

Script kiểm tra SHA-256 của hai tệp trong `data/agent_e5`. Các tệp này không đi kèm Git. E5 chạy trên CPU trong tiến trình riêng để tránh xung đột với thư viện huấn luyện. Khi thiếu mô hình, quá hạn hoặc đặt biến môi trường `ANCHOR_E5=0`, tìm kiếm vẫn dùng BM25 và vector cũ. Gợi ý học gần nghĩa khi đó tắt, mẫu khớp chính xác vẫn dùng được.

## Phản hồi và kiểm tra hằng ngày

**Nếu đang vội, bạn chỉ cần bấm 👎** dưới câu trả lời đã lưu. Bạn có thể chọn thêm **Sai mã**, **Sai ngày**, **Sai số liệu**, **Hiểu sai ý** hoặc **Khác**. Bấm 👍 nếu câu trả lời hữu ích. Bấm lại nút đang chọn để bỏ đánh giá. Mỗi câu trả lời chỉ có một đánh giá hiện hành.

| Khi nào | Anchor làm gì |
| --- | --- |
| Ngay sau khi bấm 👎 | Giữ câu bạn đã hỏi để hiểu lời sửa tiếp theo. Khi đọc lại lượt đó, trợ lý bỏ qua câu trả lời và tham số tra cứu vừa bị chê. Lịch sử trên màn hình vẫn còn. Nếu câu trả lời đã dạy hoặc dùng một mẫu, Anchor ngừng dùng mẫu đó cho đến khi bạn dạy lại hoặc gỡ đánh giá. |
| Khi bạn muốn dạy cách hỏi | Ở câu trả lời mới nhất, chọn **Sửa cách Anchor hiểu câu hỏi**. Ví dụ, sau “chốt sổ FPT”, gửi “Ý mình là xem giá”. Nếu thấy “Mình đã ghi nhớ”, thử “chốt sổ BID” trên cùng trình duyệt. Anchor sẽ tra giá BID mới. |
| 02:15 sáng giờ Việt Nam | Khi máy và các dịch vụ đang chạy, Airflow kiểm tra bộ câu hỏi mẫu và tổng hợp đánh giá trong 30 ngày gần nhất. Tác vụ chạy riêng, không gọi Gemini. |

**Vì sao bấm 👎 chưa thể tự sửa mọi lỗi?** Một phiếu cho biết câu trả lời chưa hữu ích. Anchor chưa biết bạn muốn đáp án nào. Với tối đa 50 lượt 👎 mới nhất trong 30 ngày, hệ thống ưu tiên lý do bạn chọn, tự phân nhóm các lượt còn lại và thử lại bằng công cụ mô phỏng. Kết quả cho biết cách chọn công cụ có đổi hay đã dùng lời sửa của bạn. Chỉ đổi cách tra chưa đủ để kết luận câu trả lời đã đúng.

**Xem kết quả** trong Airflow bằng cách mở `anchor_agent_quality` → `evaluate_agent` → **Logs**. Mục `feedback` đếm đánh giá, `benchmark` là kết quả bài kiểm tra có đáp án, còn `regressions` liệt kê phần bị giảm chất lượng. Báo cáo chỉ chứa số liệu tổng hợp. Xóa cuộc trò chuyện sẽ loại phiếu khỏi những lần đếm tiếp theo. Các báo cáo cũ vẫn còn trong MySQL.

Tác vụ báo lỗi nếu bộ kiểm tra chọn công cụ có dưới 400 ca, bộ hội thoại có dưới 25 ca hoặc một trong hai bộ có ca sai. Bộ hội thoại kiểm tra cả chủ đề giải thích, mã, chiến lược, vốn và kết quả cũ không khớp phép tính. Với tìm hướng dẫn, cần ít nhất 20 câu và tìm đúng tài liệu trong ba kết quả đầu ở ít nhất 95% số câu. Tỷ lệ này cũng không được thấp hơn lần đo của ngày trước gần nhất có báo cáo nếu cùng số câu và cùng trạng thái bật/tắt E5. Airflow lưu kết quả trước khi báo lỗi. Cơ chế này giúp phát hiện lỗi lặp lại, không tự viết lại mã nguồn hay huấn luyện Gemini.

Nếu muốn xem bảy báo cáo mới nhất trong MySQL, dùng truy vấn sau.

```sql
SELECT day, metrics FROM agent_quality_daily ORDER BY day DESC LIMIT 7;
```

## Đánh giá ngoại tuyến

Chạy tại thư mục `backend` bằng PowerShell.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m scripts.evaluate_agent
.\.venv\Scripts\python.exe -X utf8 -m scripts.benchmark_agent
$env:ANCHOR_E5 = '1'
.\.venv\Scripts\python.exe -X utf8 -m scripts.audit_agent
.\.venv\Scripts\python.exe -X utf8 -m scripts.audit_agent --fresh
.\.venv\Scripts\python.exe -X utf8 -m scripts.audit_agent --threads
```

Tập mẫu `tests/fixtures/agent_eval.json` kiểm tra định tuyến, nối tiếp theo ngày, phát hiện dữ liệu lỗi, Hit@3 và MRR@3 của chỉ mục kiến thức. Lệnh trả mã lỗi khi có ca sai hoặc thiếu tài liệu cần tìm trong ba kết quả đầu. Công cụ thị trường dùng dữ liệu mô phỏng. Thời gian ngoại tuyến chỉ dùng để phát hiện thay đổi khi chạy lại cùng điều kiện.

## Đọc kết quả đo ngày 17/12/2026

### Kiểm tra hội thoại trước và sau nâng cấp

| Bộ câu hỏi | Trước nâng cấp | Lần đầu sau nâng cấp | Sau khi xem và sửa lỗi |
| --- | ---: | ---: | ---: |
| [40 câu tập trung vào các điểm yếu](../backend/tests/fixtures/agent_challenge_v1.json) | [11/40](audits/agent_before.json) | [35/40](audits/agent_after.json) | [40/40](audits/agent_regression.json) |
| [20 câu viết thêm sau vòng sửa đầu](../backend/tests/fixtures/agent_fresh_v1.json) | Chưa đo | [15/20](audits/agent_fresh.json) | [20/20](audits/agent_fresh_regression.json) |

Mỗi báo cáo lưu mã băm SHA-256 của tệp câu hỏi và danh sách câu sai. Hai bộ đều do người phát triển soạn, có bật E5 và tắt Gemini. Đây là đánh giá nội bộ. Các kết quả ở cột cuối chỉ cho biết các lỗi đã biết có lặp lại hay không. Muốn đánh giá độc lập, cần câu hỏi chưa từng xem do người khác đặt và chấm cả nội dung.

[Chương trình chấm](../backend/scripts/audit_agent.py) kiểm tra tên công cụ, tham số được yêu cầu hoặc cụm từ trong câu trả lời. Các câu nối tiếp dùng cùng một lần chạy MSFT giả lập với vốn 200 USD. Kết quả mong đợi được xác định trước. Mỗi câu bắt đầu lại từ cùng ngữ cảnh, do đó kết quả không đo khả năng giữ mạch qua nhiều lượt liên tiếp.

Trong 20 câu bổ sung, lần đầu đạt 3/5 câu kiến thức, 4/5 câu đổi tham số, 3/5 câu giải thích kết quả và 5/5 câu kiểm tra cơ bản. Ví dụ, câu hỏi về dùng giá ngày mai để huấn luyện đã dẫn tới tra nhầm giá AAPL. Sau lần đo này, phần hướng dẫn phân biệt giá cần dự đoán với dữ liệu được phép đưa vào mô hình.

### Agent giữ mạch hội thoại được bao lâu?

[Năm cuộc trò chuyện](../backend/tests/fixtures/agent_threads_v1.json) do người phát triển soạn, mỗi cuộc có bốn lượt. Chương trình gọi dịch vụ chat, lưu từng lượt vào SQLite tạm và dùng chính lịch sử đó cho câu tiếp theo. Nếu Agent hiểu nhầm ở đầu cuộc trò chuyện, các câu sau cũng có thể sai theo. Dữ liệu thị trường được mô phỏng, E5 bật và Gemini tắt.

| Chỉ tiêu | [Lần đầu](audits/agent_threads.json) | [Chạy lại sau sửa](audits/agent_threads_regression.json) |
| --- | ---: | ---: |
| Lượt đạt yêu cầu | 14/20 | 20/20 |
| Cuộc trò chuyện đạt cả bốn lượt | 2/5 | 5/5 |

Ba chuỗi từng sai khi người dùng hỏi số tiền lãi, sửa vốn bằng câu “Vậy 3,5 triệu đồng nhé” hoặc hỏi “Còn chỉ số này của lần chạy vừa rồi?” sau khi tìm hiểu mức giảm từ đỉnh. Khi đọc lại mô phỏng, Agent tìm trong bốn lượt gần nhất. Kết quả trên chưa đo được khả năng theo sát hội thoại dài hơn.

### Kiểm tra trên API đang chạy

Ngày 17/12/2026, sau khi nạp lại backend, một phiên riêng gọi `POST /api/v1/agent/chat/stream` trên kho dữ liệu của Anchor. Mã trên giao diện giữ nguyên là AAPL. Cả năm lượt đều xử lý cục bộ. Thời gian dưới đây là tổng thời gian do backend ghi nhận ở một lần thử, chưa tính thời gian hiển thị trên trình duyệt.

| Câu hỏi | Kết quả quan sát | Thời gian |
| --- | --- | ---: |
| Mô phỏng ABBV đi | Chạy chiến lược mặc định cho ABBV | 5.891 ms |
| Mô phỏng với RSI | Giữ ABBV và vốn 10.000 USD, đổi sang RSI | 453 ms |
| Drawdown trong backtest là gì | Giải thích mức giảm từ đỉnh bằng ví dụ | 16 ms |
| Còn chỉ số này của lần chạy vừa rồi? | Đọc lại đúng mức giảm sâu nhất 40,71% của ABBV theo RSI | 15 ms |
| Thắng bao nhiêu lệnh trên tổng số? | Đọc lại 12 lệnh có lãi trên 13 giao dịch đã đóng | 16 ms |

Một lần thử chưa đủ để tính thời gian phản hồi điển hình. Các số liệu mô phỏng phụ thuộc vào dữ liệu và thời điểm chạy.

### Xếp hạng mã có giá thấp

Các câu như “mã nào giá thấp nhất”, “mã có giá thấp nhất” và “cổ phiếu nào thấp tiền nhất để học sinh đầu tư” được định tuyến cục bộ vào cùng một hàm xếp hạng. Từ “đầu tư” chỉ được xem là mục đích của câu hỏi, không được ghi đè ý định tìm giá thấp. Anchor chỉ so các mã có cùng đồng tiền và cùng phiên trên dải bảng giá hiện có. Giá thấp không phải là khuyến nghị mua và không cho biết doanh nghiệp tốt hơn.

### Kiểm tra số liệu trước khi trả lời

Khi chạy mô phỏng và khi đọc lại, [hàm kiểm tra kết quả](../backend/app/agent/backtest_context.py) đối chiếu mã, chiến lược, vốn, thời gian và phép tính lãi lỗ. Ví dụ, vốn 100 USD tăng 20% phải thành 120 USD. Nếu công cụ trả về 150 USD thì Agent loại kết quả. Khi so sánh giá đóng cửa của một nhóm mã, Anchor tách các phiên và đồng tiền khác nhau để tránh xếp chung giá bằng VND và USD.

Bộ kiểm tra hằng ngày phiên bản 5 được chạy thủ công trên máy khi bật E5, đạt 400/400 ca định tuyến, 25/25 ca hội thoại và 20/20 ca tìm tài liệu trong ba vị trí đầu. Lượt chạy này chưa xác nhận lịch Airflow tự kích hoạt.

### Các lần đo tìm kiếm trước đó

Lệnh benchmark kiểm tra 20 mẫu × 20 mã với công cụ giả lập. Cả 400 trường hợp chọn đúng công cụ, mã và tham số được kiểm tra. Đây là các biến thể có chung mẫu. Kết quả không cho biết độ chính xác dự báo hay tỷ lệ trả lời đúng mọi cách diễn đạt.

Trên 20 câu tìm hướng dẫn, Hit@3 là tỷ lệ có đúng tài liệu trong ba vị trí đầu. MRR@3 tính trung bình điểm 1, 1/2, 1/3 hoặc 0 tùy vị trí tài liệu đúng.

| Cách tìm | Hit@3 | MRR@3 |
| --- | ---: | ---: |
| Từ khóa BM25 | 19/20 | 0,842 |
| BM25 và vector TF-IDF/SVD | 19/20 | 0,875 |
| Kết hợp thêm E5 | 20/20 | 0,950 |

Bảng trên và lần chạy Airflow với 16 ca hội thoại được đo trước khi cập nhật cách nhận diện thuật ngữ. Lần chạy Airflow đó đạt 400/400 ca chọn công cụ, 16/16 ca hội thoại và 19/20 câu tìm hướng dẫn.

Với bộ hội thoại phiên bản 3, lần đo cục bộ sau khi cập nhật đạt 400/400 ca chọn công cụ, 18/18 ca hội thoại và 20/20 câu tìm hướng dẫn trong ba kết quả đầu khi tắt E5. Cách gọi “giá chốt phiên” đã được bổ sung sau khi xem lỗi trong bộ câu hỏi này. Cần thử thêm câu mới để đánh giá khả năng hiểu các cách diễn đạt khác.

Muốn đo với dữ liệu thật, chạy `scripts.benchmark_agent` với tùy chọn `--live`. Lệnh dùng hạn mức Gemini. Trên Windows cần đặt biến môi trường `STOCK_LH_WSL_IP` bằng địa chỉ WSL hiện tại mà start-all hiển thị cho MinIO, chỉ lấy phần IP. Nếu dùng sai địa chỉ, các công cụ có thể báo lỗi dù web vẫn hoạt động.

Trong lần đo sau khi sửa truy vấn xu hướng, nhánh Python khớp chính xác 6/6 kế hoạch, Anchor đầy đủ 5/6 và Gemini lập kế hoạch riêng 0/6. Thước đo này rất chặt. Một hàm lấy giá khác cũng bị tính sai. Anchor gọi thêm chỉ số cơ bản cho FPT ở câu hỏi xu hướng. Để phân biệt, trường `covered` đếm việc có đủ cặp công cụ và mã yêu cầu kể cả khi gọi thêm. Cần xem riêng lỗi công cụ, tài liệu rỗng và nội dung trả lời. Bộ sáu câu đã dùng để chỉnh hệ thống, chưa đủ để kết luận phương án nào tốt hơn trên câu hỏi mới.

Ba lượt Anchor dùng Gemini mất 2,55–3,84 giây trong lần đo đó. Ba lượt còn lại chạy cục bộ dưới 0,1 giây khi bộ nhớ đệm đã ấm. Đây là thời gian của hàm trả lời, chưa gồm truyền qua web. API ghi riêng thời gian đến nội dung đầu tiên và tổng thời gian. [usage.py](../backend/app/agent/usage.py) đếm token theo lượt. Chỉ ước tính USD khi có thông tin sử dụng, đúng model cấu hình và đã khai báo cả `AGENT_INPUT_USD_PER_MILLION` lẫn `AGENT_OUTPUT_USD_PER_MILLION`.

Tài liệu tham khảo gồm [Gemini Function Calling](https://ai.google.dev/gemini-api/docs/function-calling), [ReAct](https://arxiv.org/abs/2210.03629), [RAG](https://arxiv.org/abs/2005.11401) và [Multilingual E5](https://arxiv.org/abs/2402.05672). Anchor áp dụng vòng phản hồi giới hạn và tìm kiếm kết hợp theo phạm vi dữ liệu của đồ án.

## Chạy thử

Từ thư mục backend, lệnh sau chạy cục bộ và không lưu lịch sử.

```powershell
.\.venv\Scripts\python.exe scripts\run_agent.py --fallback "So sánh AAPL và BID"
```

Khi triển khai, cập nhật cả frontend và backend. Entrypoint Docker chạy `alembic upgrade head` và FastAPI cũng thử migration lúc startup. Kiểm tra MySQL đã áp dụng migration hiện tại bằng `alembic current` và đạt `0013_lineage_indexes`. Bảng `agent_conversations` cần có `owner_hash`, `selected_symbol`, `feedback`, `feedback_reason` và `feedback_at`. Bảng `agent_quality_daily` lưu một báo cáo cho mỗi ngày.
