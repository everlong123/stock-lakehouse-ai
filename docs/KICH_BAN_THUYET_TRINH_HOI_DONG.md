# Kịch bản bảo vệ khóa luận Anchor

**Đề tài:** Xây dựng nền tảng Data Lakehouse phân tích và dự báo chứng khoán thời gian thực ứng dụng học sâu và AI Agent  
**Sinh viên:** Phan Hoàng An · **Giảng viên hướng dẫn:** ThS. Trần Quang Khải

*Các đoạn xưng “em” là lời trình bày. Các dòng in nghiêng là thao tác khi demo. Giữ mã AAPL xuyên suốt để hội đồng theo được cùng một cổ phiếu từ bản ghi giá đến kết quả kiểm định. Phần 11 dành cho trao đổi sau bài nói. Các kết quả thực nghiệm có ghi bảng hoặc ngày đo để phân biệt với số liệu thay đổi theo lần chạy trên web.*

**Nếu có 15 phút để trình bày**, có thể dùng các mốc tập nói dưới đây. Bản đầy đủ bên dưới dành cho buổi có thêm thời gian hoặc khi hội đồng muốn dừng ở một quyết định kỹ thuật.

| Thời gian | Thao tác và ý cần nói thành lời |
|---|---|
| 0–3 phút | Mở Tổng quan và đặt câu hỏi về dự báo của hôm qua. Dùng hai phiên AAPL 09–10/07 để diễn giải Bronze giữ dấu vết, Silver xác định phiên, Gold tạo đặc trưng và nhãn. |
| 3–5 phút | Mở Thị trường, đọc một cây nến. Sang Phân tích, giải thích vì sao RSI 63,85 ở ví dụ lịch sử vẫn có thể đi trước một phiên giảm giá. |
| 5–8 phút | Mở Dự báo. Nêu ba cách ước lượng, cách giữ riêng tập kiểm tra và sự khác nhau giữa kết quả chạy thử với dự báo đã công bố. Dùng MAE và tỷ lệ đúng hướng AAPL để giải thích kết quả. |
| 8–12 phút | Mở lần lượt ba thẻ Chiến lược. Giải thích vì sao tín hiệu hôm nay khớp ở phiên sau, cửa sổ kiểm tra cần dữ liệu khởi tạo và vì sao 60,8% mã có lãi nhưng chỉ 9,8% mã vượt mua và giữ với giao cắt SMA. |
| 12–14 phút | Hỏi AI Agent về RSI của AAPL, mở kết quả công cụ. Sang Hệ thống, đọc thời điểm kiểm tra và một kết quả chất lượng thực tế của máy đang chạy. |
| 14–15 phút | Nêu một kiểm thử mà em đã dùng để phát hiện sai lệch. Kết luận về khả năng kiểm chứng, giới hạn của lợi nhuận trên mẫu và phép đo em sẽ mở rộng tiếp theo. |

## 1. Mở đầu bằng một câu hỏi có thể kiểm chứng

Kính thưa quý thầy cô trong Hội đồng, em là Phan Hoàng An. Dưới sự hướng dẫn của thầy Trần Quang Khải, em đã xây dựng Anchor, một nền tảng phục vụ nghiên cứu dữ liệu chứng khoán. Em xin bắt đầu từ một tình huống cụ thể. Cuối phiên hôm nay, nếu một hệ thống dự báo giá cổ phiếu Apple cho phiên ngày mai, đến khi nào ta mới biết dự báo ấy đúng đến đâu?

Ta cần giữ lại con số đã công bố hôm nay, biết nó dành cho phiên nào, rồi chờ phiên đó đóng cửa để lấy giá thực tế đối chiếu. Nếu đến ngày mai ta mới mở mô hình, chạy lại và lấy kết quả làm dự báo của hôm qua, phép so sánh đã mất ý nghĩa. Khi ấy mô hình có thể đã được cập nhật bằng chính dữ liệu mà ta định dùng để kiểm tra. Anchor được xây dựng để theo dõi đầy đủ trình tự này.

Em chọn làm một nền tảng vì sai số có thể xuất hiện trước cả bước huấn luyện. Chỉ cần một cổ phiếu có hai dòng cho cùng một phiên, đường trung bình 20 phiên đã có thể đếm một ngày hai lần. Nếu tiếp tục dùng đường trung bình đó để phát lệnh, hậu quả sẽ đi từ một dòng dữ liệu sai đến tận con số lợi nhuận cuối báo cáo. Vì vậy, em xin trình bày theo đường đi của dữ liệu. Em sẽ đưa một phiên giao dịch qua ba tầng của kho, mở lần lượt bảy trang web, rồi dùng kết quả ngoài mẫu để trả lời hai câu hỏi khác nhau. Mô hình ước lượng giá chính xác đến đâu? Và một quy tắc mua bán có đem lại kết quả tốt hơn việc mua rồi giữ cổ phiếu hay không?

Trong tên đề tài có cụm “thời gian thực”. Phạm vi em đã triển khai là hệ thống tự cập nhật theo lịch và trả lời tương tác bằng dữ liệu mới nhất đã lưu. Đơn vị quan sát dùng để huấn luyện và kiểm định là **một phiên giao dịch ngày**. Vì vậy, khi đọc một mức giá trên web, em luôn đọc kèm ngày của phiên. Một báo giá cập nhật trong lúc sàn còn mở và giá đóng cửa đã xác lập là hai quan sát có ý nghĩa khác nhau.

## 2. Từ nhà cung cấp đến backend

*Mở trang Tổng quan, chọn AAPL ở thanh chọn mã. Giữ màn hình này khi giới thiệu hạ tầng. Nếu trình chiếu sơ đồ kiến trúc trong khóa luận, lần theo đúng chiều nhà cung cấp → Bronze → Silver → Gold.*

Trên màn hình, AAPL là mã giao dịch của Apple. Một dòng lịch sử của mã này có năm đại lượng thường viết tắt là **OHLCV**. Open và Close là giá mở cửa và đóng cửa. High và Low là mức cao nhất và thấp nhất trong phiên. Volume là khối lượng giao dịch. Bốn mức giá mô tả diễn biến trong ngày theo đơn vị tiền của mã, còn khối lượng cho biết có bao nhiêu đơn vị tài sản được giao dịch. Giữ riêng cả năm đại lượng giúp em trả lời được những câu hỏi mà một chuỗi giá đóng cửa đơn thuần sẽ bỏ qua, chẳng hạn hai phiên đóng cửa ngang nhau nhưng phiên nào dao động mạnh hơn.

Để có những dòng này, backend, tức phần chương trình chạy trên máy chủ, yêu cầu lịch sử theo mã, khoảng thời gian và tần suất dữ liệu. Dự án có bộ kết nối tới các nguồn như Yahoo Finance và SSI iBoard. Nguồn phù hợp phụ thuộc thị trường. Khi nguồn ưu tiên lỗi hoặc bị giới hạn lượt truy cập, bộ lấy dữ liệu có thể thử nguồn kế tiếp. Tên nguồn thực sự trả về dữ liệu cần đi cùng bản ghi, vì hai nhà cung cấp có thể xử lý chia tách cổ phiếu khác nhau. Nếu không biết nguồn, về sau ta rất khó giải thích tại sao giá của cùng một ngày lại chênh nhau.

Máy demo dùng FastAPI để nhận yêu cầu và gọi các hàm Python xử lý nghiệp vụ. MySQL và MinIO chạy trong môi trường Linux trên Windows qua WSL. Em dùng **MinIO** để lưu các tệp lịch sử theo từng mã. Em dùng **MySQL** để tra những bản ghi có quan hệ cụ thể, chẳng hạn dự báo này thuộc mã nào, do mô hình nào lập và cần chấm ở phiên nào. Hai kiểu lưu trữ đáp ứng hai cách đọc khác nhau. Tính RSI cần đọc cả một đoạn lịch sử giá. Chấm một dự báo lại cần tìm đúng một bản ghi theo mã, mô hình và phiên mục tiêu.

```mermaid
flowchart LR
    S["Nhà cung cấp giá"] --> B["Bronze · giá và nguồn"]
    B --> V["Silver · một bản ghi hợp lệ mỗi phiên"]
    V --> G["Gold · đặc trưng và nhãn"]
    G --> M["Huấn luyện và dự báo"]
    M --> P["MySQL · dự báo đã công bố"]
    G --> C["Chấm bằng giá thật của phiên mục tiêu"]
    P --> C
    G --> H["Dịch vụ giá và chỉ báo"]
    H --> T["Backtest và walk-forward"]
    H --> A["FastAPI"]
    T --> A
    C --> A
    P --> A
    A --> W["Frontend React · bảy trang web"]
```

Em xin giải thích chỗ đường đi tách nhánh trong sơ đồ. Giá đã xử lý có thể dùng ngay để tính chỉ báo và mô phỏng chiến lược. Riêng nhánh dự báo có hai thời điểm. Ngày lập dự báo, mô hình tạo con số để lưu. Ngày chấm, backend mới ghép con số đó với giá thực tế của phiên mục tiêu. Hai mũi tên đi vào bước chấm biểu thị hai bản ghi có nguồn gốc và thời điểm khác nhau. Phía cuối là **frontend**, phần người dùng nhìn thấy và thao tác trong trình duyệt.

Quá trình nạp và biến đổi dữ liệu qua nhiều bước có thứ tự gọi là **pipeline**. Khi làm mới, backend có thể lấy lại một khoảng chồng lên phần cuối lịch sử. Việc đọc lại có chủ đích này giúp phát hiện cả trường hợp nhà cung cấp sửa số của phiên trước. Trên cấu hình máy demo, backend có tác vụ làm mới định kỳ. Ở cấu hình triển khai có bật bộ lập lịch cron, tác vụ cuối phiên có thể kích hoạt nạp dữ liệu và lập dự báo. Tần suất thực tế phụ thuộc cấu hình đang chạy. Đồng hồ trên máy đến giờ chỉ cho phép bắt đầu công việc, còn ngày phiên và kết quả ghi dữ liệu mới cho biết hệ thống đã cập nhật tới đâu.

## 3. Ba tầng dữ liệu và một ví dụ AAPL đi xuyên suốt bài

### 3.1. Bronze giữ căn cứ để đối chiếu

Bronze là nơi tiếp nhận dữ liệu từ nguồn sau những kiểm tra đầu vào cơ bản. Mỗi lần nạp để lại thông tin về nguồn và thời điểm thu thập. Dữ liệu giá được lưu ở định dạng **Parquet**, tức định dạng tổ chức theo cột, rồi chia theo mã, năm và tháng. Khi cần đọc giá đóng cửa tháng 7 của AAPL, chương trình có thể tìm đến phân vùng liên quan. Khi cần tính lợi suất, công cụ đọc Parquet cũng có thể chọn các cột cần thiết.

Nếu lần nạp hôm nay chứa lại một bản ghi đã lấy hôm qua, bộ ghi ghép dữ liệu trong phân vùng rồi loại trùng theo khóa thời gian tương ứng. Cách xử lý đó có hai tác dụng thực tế. Chạy lại sau gián đoạn sẽ tránh nhân đôi số phiên. Nếu nguồn đã sửa giá, phân vùng liên quan có thể nhận bản mới để các bước sau dựng lại kết quả.

### 3.2. Silver xác định một phiên hợp lệ

Ở **Silver**, em phải trả lời câu hỏi “Dòng nào đại diện cho phiên giao dịch này?”. Máy tính lưu mốc thời gian theo chuẩn thống nhất, nhưng ngày giao dịch phải hiểu theo múi giờ của sàn. Silver chuẩn hóa phiên, xử lý dòng trùng, rồi kiểm tra quan hệ giữa các cột. Chẳng hạn, một dòng khai giá cao nhất là 98 nhưng giá đóng cửa là 100 đã tự mâu thuẫn. Nếu đưa dòng đó vào biểu đồ nến, giá đóng cửa sẽ nằm ngoài chính khoảng dao động mà biểu đồ mô tả.

Một ví dụ khó hơn là chia tách cổ phiếu theo tỷ lệ hai đổi một. Giả sử trước khi tách, nhà đầu tư có một cổ phiếu giá 100. Ngay sau khi tách, hai cổ phiếu giá 50 vẫn đại diện cho cùng giá trị nắm giữ nếu bỏ qua biến động thị trường. Ghép trực tiếp hai mức giá vào chuỗi sẽ tạo ra một khoản lỗ 50% trên giấy. Hệ thống kiểm tra bước nhảy thang giá và đối chiếu thông tin chia tách khi có dữ liệu. Sự khác biệt này quan trọng vì một phiên giảm giá do giao dịch và một lần đổi đơn vị cổ phần đòi hỏi hai cách giải thích khác nhau.

### 3.3. Gold biến chuỗi giá sạch thành dữ liệu học được

Ở **Gold**, từ cùng một chuỗi giá đã chuẩn hóa, em tính thêm các **đặc trưng**. Đặc trưng là đại lượng giúp mô tả điều ta biết ở thời điểm lập dự báo. Ví dụ, giá đóng cửa cho biết cuối phiên cổ phiếu giao dịch ở mức nào. Đường trung bình 20 phiên cho biết mức đó đang cao hay thấp so với một đoạn lịch sử gần đây. Gold cũng có các cột **mục tiêu**, tức đáp án dùng để huấn luyện hoặc chấm sau khi phiên kế tiếp đã xảy ra.

Em xin đọc hai dòng thật trong tệp mẫu Gold của đồ án. Ngày **09/07/2026**, AAPL đóng cửa ở **316,22 USD**, đường trung bình 20 phiên xấp xỉ **296,92 USD**, RSI 14 phiên xấp xỉ **63,85**. Ta có thể nói giá đóng cửa cao hơn mức trung bình gần đây khoảng 19,30 USD. Sang ngày **10/07**, giá đóng cửa là **315,32 USD**, thấp hơn phiên trước 0,90 USD. Khi dựng tập học từ lịch sử, ta có thể đặt 315,32 vào cột “giá phiên kế tiếp” của dòng ngày 09/07. Nhưng đứng tại thời điểm tối 09/07, con số ấy chưa tồn tại trong thông tin có thể sử dụng. Do đó, cột mục tiêu phải được tách khỏi các đầu vào. Đây là một ví dụ cụ thể của việc ngăn **rò rỉ dữ liệu**, tức để thông tin tương lai lọt vào phép dự báo quá khứ. [Hai phiên AAPL trong bản xuất Gold](exports/AAPL_gold_sample.csv)

Đó cũng là lý do em giữ cả ba tầng. Khi RSI trên web có vẻ bất thường, em có thể tính lại từ chuỗi Silver. Nếu giá tại Silver đã khác thường, em quay về Bronze để xem giá và nguồn đã nhận. Người vận hành có thể tìm được bước phát sinh sai lệch, rồi sửa từ bước đó. Bây giờ em xin trở lại web để trình bày người dùng thực sự đọc những dữ liệu này như thế nào.

## 4. Ba trang đầu tiên trên web đi từ giá đến chỉ báo

### 4.1. Tổng quan — đọc đúng mã, đúng phiên và đúng loại dữ liệu

*Trên Tổng quan, chỉ mã AAPL, đơn vị tiền và phiên giá mới nhất. Chuyển giữa phần giá, Dự báo và Hoạt động ngay trong trang nếu cần minh họa.*

Điều đầu tiên em kiểm tra là mã cổ phiếu, ngày phiên và đơn vị tiền. Mức thay đổi của một phiên được tính so với giá đóng cửa phiên trước. Vì vậy, giá có thể cao hơn lúc mở cửa hôm nay nhưng vẫn thấp hơn mức đóng cửa hôm qua. Hai nhận xét ấy cùng đúng vì chúng dùng hai mốc so sánh khác nhau.

Khi em chọn AAPL, giao diện React gửi một yêu cầu đến FastAPI để lấy dữ liệu tổng quan cho mã đó. API là giao diện có quy ước giữa hai chương trình. Ở đây, trình duyệt gửi mã và khoảng thời gian, máy chủ trả các trường có tên như thời điểm, giá và khối lượng. React dùng kết quả để vẽ. TanStack Query giúp giao diện quản lý việc chờ, lỗi và kết quả đã tải theo từng truy vấn. Nhờ đó, khi đổi mã, biểu đồ và nhãn mã có thể được cập nhật theo cùng lựa chọn.

Trong phần Dự báo của Tổng quan, em đọc bản dự báo đã công bố cùng phiên mục tiêu nếu máy chủ có bản ghi. Phần Hoạt động cho biết công việc dữ liệu hoặc mô hình gần đây. Hai phần này trả lời hai câu hỏi khác nhau. Một lần cập nhật giá thành công xác nhận có thao tác trên kho. Muốn xác nhận đã phát hành dự báo, em phải tìm bản ghi dự báo riêng.

### 4.2. Thị trường — giải thích một cây nến và đường so sánh

*Mở Thị trường. Giữ AAPL, chọn biểu đồ nến ngày, đưa con trỏ vào một nến rồi đối chiếu với dòng cùng ngày trong bảng phiên. Ở phần so sánh, thêm một mã có dữ liệu, chẳng hạn MSFT.*

Thân nến nối giá mở cửa và đóng cửa. Hai đầu râu đánh dấu mức cao nhất và thấp nhất. Cột khối lượng bên dưới cho biết mức độ giao dịch trong phiên. Đối chiếu nến với bảng cho phép em giải thích từng điểm trên hình bằng một bản ghi cụ thể. Đường giá dạng nét cho ta thấy xu hướng đóng cửa gọn hơn, còn nến giữ được cả diễn biến giữa mức cao và thấp.

Khi vẽ hai mã lên cùng biểu đồ so sánh, backend quy giá đầu khoảng của mỗi chuỗi về **100**. Giả sử đường của AAPL đi từ 100 lên 110, ta đọc là tăng 10% từ điểm gốc của chuỗi. Người xem có thể so mức biến động tương đối của hai cổ phiếu có thị giá rất khác nhau. Đổi khoảng quan sát cũng đổi điểm gốc, nên cùng một mã có thể tăng trong ba tháng mà vẫn giảm trong một năm.

Phía máy chủ, dịch vụ giá ưu tiên đọc Gold, sau đó thử Silver rồi Bronze nếu tầng trước chưa có dữ liệu cho mã. Điều này giải thích một tình huống thường gặp khi vận hành. Một mã có thể đã xem được bảng giá nhưng chưa đủ lịch sử sạch hoặc chưa có mô hình để lập dự báo. Khả năng hiển thị giá và khả năng dự báo cần được kiểm tra riêng.

### 4.3. Phân tích — biến giá thành một nhận xét có căn cứ

*Mở Phân tích, lần lượt chọn SMA và RSI. Giữ chu kỳ RSI bằng 14 để lát nữa đối chiếu với AI Agent.*

**SMA** là trung bình cộng giá đóng cửa trong một số phiên liên tiếp. SMA 20 lấy tổng giá đóng cửa của 20 phiên gần nhất chia cho 20. Mỗi khi có phiên mới, cửa sổ bỏ phiên cũ nhất và thêm phiên mới nhất. Vì làm trơn những dao động riêng lẻ, đường này giúp nhận ra xu hướng, đồng thời có độ trễ. **EMA** cũng tính trung bình nhưng dành trọng số lớn hơn cho giá gần đây, nên phản ứng nhanh hơn với biến động mới.

**RSI** đo tương quan giữa mức tăng và mức giảm giá gần đây rồi quy về thang từ 0 đến 100. Chẳng hạn, RSI 63,85 ở dòng Gold vừa nêu cho thấy phía tăng chiếm ưu thế theo cách tính này. Con số 63,85 không có đơn vị phần trăm xác suất. Trong hai phiên mẫu, giá phiên sau vẫn giảm 0,90 USD. Đó là một lý do thực nghiệm để tách việc mô tả động lượng vừa qua khỏi việc dự báo ngày mai.

Trang này còn có **MACD** và **dải Bollinger**. MACD lấy chênh lệch giữa hai đường EMA nhanh và chậm. So sánh nó với đường tín hiệu giúp quan sát đà tăng hoặc giảm đang thay đổi. Dải Bollinger đặt các biên quanh đường trung bình dựa trên độ lệch chuẩn của giá trong cửa sổ. Khi giá phân tán mạnh hơn, dải rộng ra. Cùng một chuỗi đóng cửa, em có thể mô tả ba tính chất riêng là xu hướng, động lượng và độ biến động. Máy chủ tính các chỉ báo theo tham số được gửi lên rồi trả cả chuỗi lẫn phần tóm tắt, nên hai phần trên trang dùng cùng một phép tính.

## 5. Trang Dự báo — từ bài toán học máy đến một dự báo có ngày chấm

*Chọn AAPL và mở Dự báo. Đọc ngày công bố và phiên đích T+1. Mở một bản ghi đã chấm, đối chiếu giá thật, giá dự báo và giá giữ nguyên. Sau đó mở hồi cứu 5 phiên để minh họa cách đo sai số theo kỳ hạn trên dữ liệu cũ.*

### 5.1. Mô hình được phép biết gì khi học?

Đại lượng em muốn ước lượng là giá đóng cửa của phiên giao dịch kế tiếp. Backend sắp xếp dữ liệu từ cũ đến mới rồi mặc định chia thành ba đoạn liên tiếp. Khoảng 70% đầu dùng để học tham số. 15% tiếp theo giúp kiểm tra trong quá trình phát triển, chẳng hạn quyết định lúc dừng huấn luyện LSTM. 15% cuối được giữ riêng để đánh giá. Nếu trộn ngẫu nhiên, một quan sát tháng 12 có thể tham gia huấn luyện cho phép thử tháng 7. Con số sai số khi đó sẽ trả lời một bài toán khác với tình huống sử dụng thật.

Em còn kiểm soát hai chỗ dễ bỏ sót. Thứ nhất, những đại lượng dùng để chuẩn hóa đầu vào, như giá trị trung bình và độ lệch chuẩn, phải được ước lượng từ phần huấn luyện. Thứ hai, khi yêu cầu chỉ dùng lịch sử đến một ngày xác định, backend cắt lịch sử **trước khi** tạo lại nhãn phiên kế tiếp. Ví dụ, nếu ngày cuối được phép đọc là 09/07 thì dòng cuối chưa có đáp án 10/07. Làm đúng thứ tự giúp ngăn đáp án lọt qua ranh giới chỉ vì hai dòng đứng cạnh nhau trong tệp.

### 5.2. Vì sao có ba mô hình?

**Hồi quy tuyến tính** học các hệ số để kết hợp những đặc trưng như giá và chỉ báo thành một ước lượng. Mỗi hệ số cho biết đầu vào đó tham gia vào công thức dự báo như thế nào khi giữ các đầu vào còn lại cố định. Ưu điểm thực dụng là huấn luyện nhanh, vì vậy em dùng nó làm mốc so sánh và để triển khai dự báo trên nhiều mã.

**ARIMA** khai thác cấu trúc theo thời gian của chính chuỗi giá. Với cấu hình (5, 1, 0), mô hình lấy sai phân một lần để xét biến động giữa hai phiên liên tiếp, dùng năm độ trễ tự hồi quy và đặt bậc trung bình trượt của sai số bằng không. Khi đánh giá một bước, nó dự báo phiên sắp tới bằng lịch sử đến phiên trước. Chỉ sau bước đó quan sát mới được bổ sung cho lần dự báo kế tiếp. Cách đánh giá này gần với việc mỗi tối chỉ phải dự báo thêm một phiên.

**LSTM** là mạng nơ-ron hồi tiếp có cơ chế học phần thông tin nào cần giữ hoặc quên khi đọc một chuỗi. Cấu hình trong khóa luận dùng hai tầng và cửa sổ 60 phiên. Mạng ước lượng mức thay đổi tương đối, sau đó quy về giá bằng giá tham chiếu. Nếu giá tham chiếu là 100 USD và tỷ suất dự báo là 1%, mức giá tương ứng là 101 USD. Học trên thay đổi tương đối giúp mô hình xử lý một cổ phiếu đã chuyển sang vùng giá cao hơn nhiều so với giai đoạn học. Khi sai số trên tập kiểm định ngừng cải thiện qua số vòng quy định, việc dừng sớm giúp hạn chế học quá sát dữ liệu cũ.

### 5.3. Đọc biểu đồ và trả lời câu hỏi “đúng đến đâu?”

Em tách hai câu hỏi. Thứ nhất, dự báo đã công bố trước phiên lệch bao nhiêu khi có giá đóng cửa thật? Em đọc số phiên đã chấm và so MAE của từng mô hình với giữ nguyên giá trên cùng các phiên. Thứ hai, khi thử lại trên dữ liệu lịch sử, sai số thay đổi ra sao từ T+1 đến T+5? Em mở mục hồi cứu, đọc số cửa sổ và so từng kỳ hạn với mốc giữ nguyên giá. Kết quả hồi cứu được báo cáo riêng.

Em dùng bốn thước đo vì chúng trả lời những câu hỏi riêng. **MAE** là độ lệch tuyệt đối trung bình, cùng đơn vị với giá. **RMSE** bình phương sai số trước khi lấy trung bình rồi khai căn, nên nhạy hơn với những lần lệch lớn. **MAPE** lấy độ lệch tuyệt đối so với giá thực tế để biểu diễn theo phần trăm. **Tỷ lệ đúng hướng** xét giá dự báo và giá thật cùng tăng hay cùng giảm so với giá đóng cửa phiên trước. Ví dụ, hôm nay đóng cửa ở 100, mô hình đoán 101, ngày mai thực tế là 99. Sai số tuyệt đối là 2 đơn vị, còn dự báo hướng là sai.

Trong **Bảng 5.1 của khóa luận**, hồi quy tuyến tính đạt MAE **3,018 USD** trên 375 điểm AAPL, ARIMA đạt **2,994 USD** trên 383 điểm, còn LSTM đạt **3,277 USD** trên 320 điểm. Tỷ lệ đúng hướng lần lượt là **52,53%**, **51,17%** và **44,69%**. Mỗi mô hình cần lượng lịch sử đầu vào khác nhau nên số điểm chấm cũng khác. Các số này mô tả từng tập kiểm tra riêng. Để so trực tiếp các mô hình, em cần chấm lại trên **cùng các phiên mục tiêu**. Trên web, em đối chiếu từng mô hình với giữ nguyên giá trên các phiên mà mô hình đó có dự báo hợp lệ. Em cũng dùng mốc dự báo đơn giản là giữ nguyên giá cuối phiên trước. Nếu mô hình phức tạp chỉ đạt sai số tương tự quy tắc đó, chừng ấy bằng chứng chưa đủ để khẳng định mô hình đã học được khả năng dự báo có giá trị.

Cuối cùng, muốn đánh giá bản đã **công bố**, em tìm đúng mã, mô hình và phiên mục tiêu trong sổ dự báo. Backend ghi dự báo trước, sau đó bộ chấm đọc giá đóng cửa của đúng phiên từ Gold. Nếu phiên chưa có giá thì bản ghi tiếp tục chờ. Hồi cứu tính lại từ dữ liệu quá khứ phục vụ nghiên cứu. Bằng chứng về điều hệ thống đã dự báo hôm qua nằm ở bản ghi được lưu lúc công bố. Đến đây em có thể đánh giá một ước lượng giá. Muốn đánh giá một quyết định dùng tiền, em phải bổ sung quy tắc vào lệnh, giá khớp và chi phí.

## 6. Trang Chiến lược — kiểm tra từ một giao dịch đến 102 mã

### 6.1. Thẻ “Một mã cổ phiếu” — tiền thay đổi như thế nào?

*Mở Chiến lược → Một mã cổ phiếu. Chọn giao cắt hai đường trung bình, dùng AAPL và ghi nhận hai chu kỳ đang chọn. Sau khi chạy, chỉ một lần mua hoặc bán trong bảng giao dịch, rồi lần theo đường vốn và đường mua và giữ.*

**Backtest** là phát lại lịch sử theo đúng thứ tự để mô phỏng điều xảy ra nếu ta tuân thủ một bộ quy tắc. Hai chiến lược ở đây phát tín hiệu từ chỉ báo giá. Chúng chạy độc lập với ba mô hình dự báo vừa trình bày. Nhờ vậy, nếu kết quả thay đổi khi sửa quy tắc vào lệnh, em có thể quy việc thay đổi cho chính phép mô phỏng đó.

Với giao cắt SMA, giả sử em chọn chu kỳ 20 và 50 phiên. Khi đường 20 phiên cắt từ dưới lên trên đường 50 phiên, quy tắc phát tín hiệu mua. Lập luận của chiến lược là mặt bằng giá gần đây đã tăng tương đối so với lịch sử dài hơn. Giao cắt ngược lại phát tín hiệu bán. Chiến lược thứ hai dùng RSI 14 phiên, với ngưỡng dưới 30 và ngưỡng trên 70. Nó tìm cơ hội mua sau khi đà giảm tương đối mạnh và thoát khi đà tăng tương đối mạnh. Hai quy tắc theo đuổi hai giả thuyết khác nhau về chuyển động giá, nên em kiểm tra riêng từng quy tắc trên cùng phương án mua và giữ.

Ở cả hai chiến lược, tín hiệu cuối phiên hôm nay chỉ được xét khớp ở **giá mở cửa phiên kế tiếp**. Giả sử đến cuối ngày em mới biết hai đường vừa cắt nhau ở mức giá 100 USD. Sáng hôm sau cổ phiếu mở cửa ở 103 USD. Dùng 100 USD làm giá mua sẽ cho chiến lược hưởng phần tăng đã xảy ra trước lúc có thể thực hiện lệnh. Trong mô phỏng, giá mở cửa 103 USD là căn cứ khớp. Với mức trượt giá giả định 0,05%, giá mua mô phỏng xấp xỉ 103,0515 USD một cổ phiếu. Phí giao dịch 0,1% tính thêm trên giá trị khớp. Phí là khoản trả cho giao dịch, còn trượt giá là phần chênh bất lợi giữa giá tham chiếu và giá thực hiện.

Sau mỗi phiên, giá trị danh mục bằng tiền mặt còn lại cộng giá trị số cổ phiếu đang giữ. Nối các giá trị này theo thời gian ta có **đường vốn**. Nếu đường vốn từng lên 12.000 rồi giảm còn 9.000, mức sụt giảm từ đỉnh là 25%, kể cả khi tài khoản sau đó hồi phục. Đó là điều **max drawdown**, mức sụt giảm lớn nhất từ một đỉnh đến đáy sau đỉnh, cho người đọc biết. Tỷ lệ thắng lại đếm số giao dịch có lãi trong các giao dịch đã đóng. Hai giao dịch thắng nhỏ và một giao dịch thua lớn vẫn có thể tạo ra tổng lỗ. Vì thế em đọc cả quy mô lãi lỗ lẫn tỷ lệ thắng.

Đường thứ hai là **mua và giữ**. Backend mô phỏng mua ở cơ hội đầu theo quy ước khớp của bộ máy, giữ vị thế và tất toán cuối kỳ với cùng giả định phí, trượt giá. Ví dụ trong **Bảng 6.2**, với cấu hình SMA **30/80** trên AAPL, vốn đầu 10.000 tăng lên **41.695**, tức lãi **316,95%** sau 19 giao dịch đã đóng. Nhưng mua và giữ cùng kỳ lãi **1.117,86%**. Khoảng cách là **800,91 điểm phần trăm**. Nếu chỉ trình bày 316,95%, em sẽ bỏ qua phần quan trọng nhất của phép thử. Trên đoạn lịch sử này, nhà đầu tư giao dịch theo quy tắc đã bỏ lỡ một phần lớn mức tăng mà việc tiếp tục nắm giữ mang lại. Khi demo với chu kỳ 20/50 hoặc dữ liệu cập nhật, em đọc kết quả của đúng lần chạy đang hiển thị.

### 6.2. Thẻ “Walk-forward một mã” — chiến lược có lặp lại được qua các giai đoạn?

*Chuyển sang Walk-forward một mã. Chỉ ba tham số là độ dài giai đoạn trước, độ dài giai đoạn kiểm tra và bước dịch. Chọn một cửa sổ để diễn giải trước khi đọc chỉ số tổng hợp.*

Một đường vốn mười năm gộp cả những giai đoạn thị trường rất khác nhau. **Walk-forward**, hay kiểm định cuốn chiếu, chia lịch sử thành nhiều lần thử theo thứ tự thời gian. Chẳng hạn, em lấy 365 ngày lịch trước đó làm đoạn trong mẫu, lấy 90 ngày kế tiếp làm đoạn kiểm tra rồi dịch điểm bắt đầu thêm 90 ngày. Các thông số chiến lược trong phép đo đa mã được giữ cố định. Từ “huấn luyện” ở tên cửa sổ chỉ đoạn dữ liệu phía trước dành cho việc xây dựng hoặc đánh giá quy tắc. Trong thực nghiệm này em chưa tìm bộ tham số tối ưu ở từng cửa sổ.

Một lỗi em đã sửa giúp giải thích vì sao ranh giới này cần được thiết kế cẩn thận. SMA 50 cần ít nhất 50 giá đóng cửa. Một cửa sổ kiểm tra dài 30 ngày lịch thường chỉ có khoảng 21 phiên. Nếu bắt đầu tính từ ngày đầu cửa sổ, chiến lược có thể báo không có giao dịch chỉ vì chỉ báo chưa đủ dữ liệu. Em cho phép mượn đoạn cuối ngay **trước** cửa sổ để khởi tạo chỉ báo. Khi bước vào ngày kiểm tra đầu tiên, tài khoản vẫn bắt đầu từ số vốn ban đầu và chưa mở vị thế. Như vậy, hệ thống giữ được trí nhớ về giá mà không mang lợi nhuận hay cổ phiếu từ giai đoạn trước sang.

Trong lần thử AAPL ở **Bảng 5.2**, cấu hình 180/30 ngày có 41 giao dịch và 13,2% cửa sổ có lãi. Cấu hình 365/90 có 120 giao dịch và 34,5% cửa sổ có lãi. Em không dùng hai con số đó để chọn ngay cấu hình tốt hơn cho ngày mai, vì thay độ dài cửa sổ cũng thay thời gian quan sát và số cơ hội giao dịch. Kết quả cho thấy đánh giá trên một đoạn duy nhất phụ thuộc mạnh vào cách chọn giai đoạn. Để biết kết luận ấy có giới hạn ở Apple hay không, em mở rộng sang nhiều mã.

### 6.3. Thẻ “Walk-forward đa mã” — kết quả nào bảo vệ được trước hội đồng?

*Chọn Walk-forward đa mã, đọc ngày lập báo cáo và chiến lược đang chọn. Chỉ số cửa sổ ghép cặp, sau đó chuyển giữa giao cắt SMA và RSI. Khi mở biểu đồ theo nhóm thị trường, đọc một nhóm cụ thể để người nghe hiểu mỗi cụm cột đại diện cho ai.*

Kết quả em trích trong khóa luận được tạo ngày **20/11/2026**. Danh mục khi lấy mẫu có **1.005 mã**. Em lấy tối đa tám mã mỗi nhóm thị trường, thu được **102 mã thuộc 14 nhóm**. Danh mục cấu hình mô tả ở thời điểm hoàn thiện đồ án là **966 mã**. Hai con số danh mục thuộc hai thời điểm khác nhau. Mẫu thực sự tham gia phép kiểm định đang bàn là 102. Em gọi là “nhóm thị trường” vì chẳng hạn các mã Việt Nam được gộp thành một nhóm khi dữ liệu niêm yết theo từng sàn chưa được xác minh độc lập.

Mỗi cửa sổ có hai kết quả được ghép thành một cặp. Một bên giao dịch theo quy tắc, bên kia mua và giữ **đúng mã đó, đúng những phiên đó**, với cùng vốn 10.000, phí 0,1% và trượt giá 0,05%. Sau 3.722 cửa sổ ghép cặp, em có thể trả lời hai câu hỏi có mẫu số khác nhau. “Trong bao nhiêu **cửa sổ** chiến lược tốt hơn?” phản ánh kết quả theo giai đoạn. “Trên bao nhiêu **mã** chiến lược tốt hơn?” xét kết quả sau khi tổng hợp các cửa sổ của từng mã.

| Cách đọc kết quả đợt 20/11/2026 | Giao cắt SMA | RSI | Mua và giữ |
|---|---:|---:|---:|
| Tỷ lệ cửa sổ vượt mua và giữ | 38,0% | 48,3% | Mốc so sánh |
| Tỷ lệ mã vượt mua và giữ | 9,8% | 14,7% | Mốc so sánh |
| Tỷ lệ mã có lợi nhuận dương | 60,8% | 67,6% | 88,2% |
| Trung vị lợi nhuận kiểm tra bình quân của từng mã | 0,25% | 0,38% | 2,28% |
| Trung vị mức sụt giảm lớn nhất bình quân qua các cửa sổ của từng mã | −4,71% | −2,12% | −12,14% |

Em xin diễn giải hàng thứ hai và thứ ba bằng số mã thực tế. Trong 102 mã, có **62 mã** cho lợi nhuận kiểm tra bình quân dương khi dùng giao cắt SMA. Chỉ **10 mã** đạt lợi nhuận cao hơn mua và giữ. Một chiến lược sinh lời và một chiến lược tạo thêm lợi nhuận so với phương án đơn giản là hai tiêu chuẩn riêng. Với RSI, khoảng cách lợi nhuận trung vị **theo từng cửa sổ ghép cặp** là **−0,56 điểm phần trăm**. Với SMA, khoảng cách đó là **−2,45 điểm phần trăm**. Em tính chênh lệch trong mỗi cặp rồi mới lấy trung vị, nhờ đó mỗi lần so đều diễn ra trên cùng một đoạn thị trường.

Đổi lại, hai quy tắc có mức sụt giảm nhỏ hơn trong mẫu khảo sát. Chẳng hạn với RSI, backend lấy mức sụt giảm lớn nhất ở từng cửa sổ, tính trung bình cho từng mã rồi lấy trung vị giữa các mã, thu được −2,12%. Một nhà đầu tư cụ thể vẫn có thể trải qua mức giảm lớn hơn nhiều. Ở nhóm Đài Loan, trung vị lợi nhuận kiểm tra của SMA là 0,92% so với 4,51% của mua và giữ. Ví dụ này cho thấy chênh lệch vẫn xuất hiện khi so trong một nhóm, dù quy mô chênh lệch thay đổi theo thị trường. Trong mẫu này, hai chiến lược giảm được mức sụt giảm điển hình và thua mua và giữ về lợi nhuận trên phần lớn mã.

Báo cáo đa mã được tính theo lô và lưu theo chiến lược. Khi em mở thẻ, API đọc báo cáo đã lập cùng thời điểm tạo. Quyết định này giúp thao tác mở trang không phải chờ phát lại hàng nghìn cửa sổ. Nếu báo chưa có kết quả, em chỉ ra trạng thái thiếu báo cáo của chiến lược đó. Bây giờ em sẽ minh họa một cách khác để truy vấn cùng hệ thống, dành cho người biết câu hỏi mình cần trả lời nhưng chưa quen tìm đúng trang.

## 7. Trang AI Agent — kiểm tra căn cứ của một câu trả lời

*Mở AI Agent. Hỏi “Tính RSI 14 phiên của AAPL”. Mở chi tiết lần gọi công cụ dưới câu trả lời. Đối chiếu mã, kết quả RSI và lựa chọn RSI 14 trên trang Phân tích ở cùng thời điểm dữ liệu.*

Ở đây, người dùng đặt câu hỏi bằng tiếng Việt. Mô hình ngôn ngữ giúp hiểu yêu cầu và diễn đạt câu trả lời. Để lấy một con số như RSI, backend cung cấp một danh sách công cụ có tên, tham số và đầu ra. Cơ chế mô hình đề nghị chạy một hàm cụ thể được gọi là **tool calling**, tức gọi công cụ. Với câu hỏi này, công cụ tính chỉ báo có tên `calculate_indicators`. Hàm nhận mã AAPL, gọi dịch vụ chỉ báo và lấy trường RSI 14 từ kết quả. Trang Phân tích cũng gọi dịch vụ chỉ báo đó. Như vậy, em có hai cách kiểm tra một phép tính trên cùng chuỗi dữ liệu.

Ngay dưới câu trả lời, em mở tên công cụ để xem phần **Arguments** và **Result**. Phần đầu cho biết backend đã thực sự được yêu cầu tra mã nào. Phần sau cho biết con số mà công cụ trả về trước khi được diễn đạt thành lời. Nếu chọn nhầm mã hoặc hai số lệch nhau, em kiểm tra mã, tham số và phiên dữ liệu trước. Đó là lợi ích cụ thể của việc giữ dấu vết lần gọi. Giá trị 63,85 trong phần ví dụ thuộc ngày 09/07. Khi demo câu hỏi về phiên mới nhất, em đọc giá trị mới nhất mà công cụ vừa trả.

Hệ thống có **17 công cụ** trải trên các nhóm giá thị trường, chỉ báo, dự báo, kiểm định chiến lược, báo cáo tài chính và thông tin vận hành. Ví dụ, hỏi về lợi nhuận mô phỏng cần gọi bộ backtest, còn hỏi về báo cáo lưu chuyển tiền tệ của một doanh nghiệp Việt Nam cần công cụ báo cáo tài chính và phụ thuộc độ phủ của nguồn đó. Khi Gemini không khả dụng, bộ định tuyến cục bộ có thể nhận các mẫu yêu cầu đã hỗ trợ và gọi hàm tương ứng. Lịch sử các lượt trao đổi được lưu theo phiên hội thoại trong MySQL để có thể mở lại. Nếu một hàm trả lỗi hoặc nguồn thiếu dữ liệu, em đọc trạng thái đó và chỉ rõ phần chưa có căn cứ để kết luận.

## 8. Trang Hệ thống — khi giá hoặc kết quả có vẻ sai, kiểm tra từ đâu?

*Mở Hệ thống. Đọc trạng thái API, kho lưu trữ, lần chạy gần nhất và kết quả cổng chất lượng. Nếu có cảnh báo, chọn đúng một cảnh báo đang hiển thị và giải thích nó bằng mã, phiên, tầng dữ liệu hoặc thời điểm kiểm tra.*

Khi một biểu đồ hiện lên, ta mới biết trình duyệt đã nhận được dữ liệu. Muốn biết chuỗi đó có đủ mới và nhất quán để phân tích hay chưa, em phải kiểm tra thêm. Trang Hệ thống định kỳ lấy trạng thái dịch vụ, thống kê các tầng và kết quả **cổng chất lượng**. Đây là tập hợp bảy phép kiểm tra, mỗi phép tìm một dạng lỗi khác nhau.

Thứ nhất là **giá trị hợp lệ**. Nó phát hiện những giá trị vô lý ngay từ bản ghi. Thứ hai là **nhất quán giữa các tầng**. Nếu một phiên có giá khác nhau ở Bronze và Gold, em truy theo Silver để tìm bước phát sinh khác biệt và xét liệu đó có phải điều chỉnh hợp lệ. Thứ ba là **toàn vẹn theo phiên**, gồm thứ tự thời gian, dòng trùng và quan hệ mở, cao, thấp, đóng. Cả ba phép này đều có thể thực hiện bằng dữ liệu đã có trong kho.

Thứ tư là **độ mới**. Một chuỗi có thể hoàn toàn hợp lệ nhưng kết thúc ở tuần trước, nên ngày phiên cuối phải được đối chiếu với kỳ hạn mong đợi. Thứ năm là **nhất quán giữa các nguồn**, giúp phát hiện hai nhà cung cấp báo lệch cho cùng mã và phiên. Thứ sáu là **bản ghi giữa phiên**, vì tại buổi trưa khối lượng có thể thấp và khoảng dao động hẹp hơn khi phiên đã kết thúc. Thứ bảy là **truy vấn lại nguồn** để so giá đã lưu với dữ liệu nhà cung cấp trả về lúc kiểm tra. Đây là cách phát hiện nguồn đã sửa lịch sử sau lần nạp ban đầu.

Cổng kiểm tra luân phiên các nhóm mã. Em luôn đọc phạm vi và thời điểm kiểm tra cùng với trạng thái. Giả sử API hoạt động bình thường nhưng giá đóng cửa một mã chênh giữa các tầng. Em kiểm tra đó có đúng cùng ngày giao dịch theo giờ sàn, có lẫn bản ghi giữa phiên, hoặc có điều chỉnh chia tách hay không. Sau khi xác định nguyên nhân, em có thể nạp lại hoặc dựng lại tầng liên quan, rồi chạy lại phép đối chiếu. Đó là cách em đi ngược từ một con số đang bị nghi ngờ trên giao diện về bản ghi nguồn.

## 9. Em đã kiểm thử hệ thống như thế nào?

Trong đợt kiểm thử ghi ở Chương 6, khóa luận thống kê **1.782 trường hợp**. Trong đó 999 trường hợp kiểm tra nhận diện mã và 355 trường hợp kiểm tra việc nạp thư viện, được sinh theo danh mục mã và tệp. Em nêu cách đếm vì số lượng lớn chủ yếu thể hiện độ bao phủ trên các đầu vào lặp lại. Để đánh giá nghiệp vụ, em xin trình bày ba tính chất mà bộ kiểm thử phải bảo vệ.

Thứ nhất, **tiền phải đối soát được**. Sau khi đóng hết vị thế, tổng lãi lỗ các giao dịch sau phí phải khớp với chênh lệch giữa vốn cuối và vốn đầu trong phạm vi sai số số học. Khi tính lượng mua từ tiền mặt có sẵn, làm tròn số trên máy từng khiến tổng chi phí vượt số dư khoảng 0,0000000000018 đơn vị. Chỉ một sai khác nhỏ như vậy đã có thể làm cả lệnh mua bị từ chối. Bộ mô phỏng dùng dung sai tỷ lệ với quy mô số dư. Trong chuỗi dùng để kiểm tra lỗi này, số giao dịch được ghi nhận tăng từ 1 lên 29 sau khi sửa. Đây là thử nghiệm riêng của lỗi hạch toán.

Thứ hai, **khởi tạo chỉ báo và khởi tạo tài khoản phải độc lập**. Em kiểm tra cửa sổ walk-forward có thể dùng giá trước kỳ để tính SMA ngay đầu kỳ, đồng thời vẫn bắt đầu đánh giá với vị thế trống. Bộ kiểm định cũng phải tiếp tục xét các cửa sổ sau nếu một cửa sổ có quá ít phiên. Nếu dừng toàn bộ ở một tháng có nhiều ngày nghỉ, ta sẽ vô tình loại khỏi kết quả những giai đoạn thị trường vẫn còn đủ dữ liệu ở phía sau.

Thứ ba, **phương án mua và giữ phải chạy trên đúng điều kiện của chiến lược**. Em kiểm tra cả ngày khớp, mức phí và tập phiên được ghép cặp. Nếu cho phương án thứ nhất mua ngay tại giá đóng cửa vừa phát tín hiệu còn phương án thứ hai chờ đến sáng hôm sau, phần chênh lợi nhuận có thể đến từ cách lập trình phép so sánh. Kiểm thử điều kiện ghép cặp giúp em bảo vệ được ý nghĩa của những tỷ lệ vừa trình bày.

Về hiệu năng, khóa luận ghi nhận thao tác đọc một mã đã có trong bộ nhớ đệm mất dưới 0,1 giây ở môi trường thử nghiệm. Bộ nhớ đệm giữ lại kết quả vừa dùng nên lần đọc sau bớt truy cập MinIO. Huấn luyện LSTM mất khoảng 15–25 giây trên CPU, còn kiểm định 102 mã mất khoảng hai phút mỗi chiến lược. Vì vậy backend tách các tác vụ tính toán nặng và lưu sẵn báo cáo đa mã để giao diện có thể đọc lại. Khi tác vụ nền ghi nhiều dữ liệu, độ trễ truy vấn vẫn tăng. Các thời gian em vừa nêu gắn với cấu hình và trạng thái bộ nhớ của lần đo.

## 10. Kết luận và hướng phát triển

Kính thưa Hội đồng, em xin quay lại câu hỏi mở đầu. Với Anchor, để kiểm tra một dự báo về Apple, em có thể xác định phiên cuối mà hệ thống đã quan sát, tìm bản dự báo đã công bố, rồi lấy giá đóng cửa thật của đúng phiên mục tiêu để chấm. Để kiểm tra một chiến lược, em có thể đi thêm một bước, từ tín hiệu đến lệnh khớp, chi phí, đường vốn và kết quả đối chiếu với mua và giữ. Đó là phần em đã xây dựng xuyên suốt từ kho dữ liệu đến giao diện.

Về kết quả, trên tập AAPL của khóa luận, tỷ lệ đúng hướng của ba mô hình nằm trong khoảng 44,69% đến 52,53%. Trong phép kiểm định 102 mã, hai chiến lược chỉ vượt mua và giữ ở 9,8% và 14,7% số mã, dù mức sụt giảm điển hình thấp hơn. Với bằng chứng hiện có, em bảo vệ được khả năng đo và kiểm chứng hai kết quả ấy. Để khẳng định lợi thế giao dịch trên thị trường tương lai, em cần thêm các kỳ đánh giá độc lập và một chuỗi dự báo công bố đủ dài.

Nếu tiếp tục đề tài, ưu tiên đầu tiên của em là mở rộng mẫu, chọn tham số chiến lược chỉ trong phần dữ liệu trước mỗi kỳ kiểm tra, rồi cố định chúng khi đánh giá kỳ sau. Ưu tiên thứ hai là so các mô hình đúng trên cùng tập phiên, thử dự báo trực tiếp tỷ suất và đánh giá cả chi phí giao dịch theo từng thị trường. Bản nghiên cứu hiện mô phỏng một vị thế mua trên một mã, chưa xét thuế, vay ký quỹ hay phân bổ vốn giữa nhiều tài sản. Khi mở rộng cho một nhóm người dùng, em cũng cần bổ sung xác thực, phân quyền và khả năng phục hồi của kho lưu trữ.

Em xin kết thúc phần trình bày. Em kính mời quý thầy cô đặt câu hỏi. Em xin cảm ơn Hội đồng.

## 11. Trao đổi với hội đồng

### Nếu SMA, RSI và thư viện học máy đã có sẵn, em đã đóng góp phần nào?

Em sử dụng các công thức và thư viện đã có để tập trung vào hệ thống kiểm chứng. Phần em xây dựng kết nối dữ liệu theo phiên từ nguồn tới kho, áp dụng cùng quy tắc đọc giá cho các chức năng, lưu và chấm dự báo đúng ngày, rồi ghép chiến lược với mốc mua và giữ trong từng cửa sổ. Một ví dụ là lỗi thiếu lịch sử khởi tạo SMA 50. Thư viện tính trung bình hoàn toàn đúng, nhưng nếu chương trình chỉ cấp 21 phiên, toàn bộ kỳ kiểm định vẫn có thể trả về không giao dịch. Việc em phải giải quyết là cách các thành phần phối hợp để kết quả cuối có ý nghĩa.

### Tại sao gọi kiến trúc này là Data Lakehouse? Phạm vi triển khai đến đâu?

Ở quy mô khóa luận, em triển khai kho tệp phân tầng cho phân tích. MinIO cung cấp nơi lưu đối tượng, Parquet tổ chức dữ liệu dạng cột. Trên kho đó, chương trình áp dụng lược đồ, quy tắc làm sạch, phân vùng, kiểm tra và truy vết từ Gold về Bronze. Đó là các tính năng cụ thể em có thể minh họa. Bản hiện tại chưa triển khai lớp bảng giao dịch như Iceberg. Nếu nhiều tiến trình cần cập nhật đồng thời cùng một bảng hoặc cần truy vấn lại trạng thái kho tại một thời điểm cũ, em sẽ phải bổ sung cơ chế giao dịch và quản lý phiên bản phù hợp.

### Nếu web hiện số khác Bảng 5.1, em sẽ đối chiếu điều gì đầu tiên?

Em so mã, phiên cuối của dữ liệu, phiên bản mô hình, số điểm kiểm tra và tập phiên được dùng để so sánh. Chẳng hạn, kết quả hồi quy tuyến tính ghi trong bảng có MAE 3,018 USD trên 375 điểm. Kho mô hình có lưu lại phiên bản cho ra chính bộ số đó. Một lần huấn luyện sau với 377 điểm là một phép đo khác. Nếu muốn tái lập, em cần cùng phiên bản dữ liệu, mô hình và cấu hình, rồi mới so đến độ chính xác của phép tính. [Bản hồi quy tuyến tính AAPL dùng để đối chiếu](../backend/data/model_versions/AAPL/linear_regression/1d8381e1bfa14a2bac54ad2311aab66e/registry.json)

### Tại sao LSTM phức tạp hơn mà dự báo AAPL lại kém hơn ARIMA?

LSTM có nhiều tham số hơn nên linh hoạt hơn, nhưng cũng cần đủ dữ liệu đại diện để học các quan hệ có thể lặp lại. Trên bài toán giá đóng cửa phiên kế tiếp, chính mức giá gần nhất đã là một mốc khó vượt vì hai phiên liên tiếp thường có mức giá gần nhau. Trong lần đo đã báo cáo, LSTM có MAE 3,277 USD và đúng hướng 44,69%. Em có thể kết luận cấu hình đó chưa cho thấy ưu thế trên mẫu đã thử. Để xác định nguyên nhân, em cần thay từng yếu tố như đặc trưng hoặc độ dài cửa sổ, giữ cố định các phiên chấm và so cả với mốc giữ nguyên giá hôm trước.

### Sharpe, lợi nhuận và sụt giảm cung cấp ba thông tin gì?

Lợi nhuận trả lời cuối kỳ còn bao nhiêu tiền so với vốn đầu. Trong bộ mô phỏng, Sharpe lấy lợi suất mỗi phiên từ đường vốn, chia lợi suất trung bình cho độ lệch chuẩn mẫu rồi quy đổi theo năm. Với cổ phiếu, mặc định phép quy đổi dùng căn bậc hai của 252 phiên. Công thức này dùng mốc lợi suất phi rủi ro bằng 0. Sụt giảm lại đo khoản mất từ đỉnh đã đạt đến đáy sau đó. Hai chiến lược có thể kết thúc cùng mức lãi nhưng một chiến lược từng mất gần một phần ba giá trị từ đỉnh. Người dùng cần cả ba chỉ tiêu để hiểu quá trình tạo ra kết quả.

### Vì sao có 3.722 cửa sổ mà em vẫn giới hạn kết luận?

Nhiều mã có thể cùng chịu tác động của một sự kiện thị trường. Ba nghìn bảy trăm hai mươi hai phép so sánh ghép cặp vì vậy không đồng nghĩa với chừng ấy biến cố độc lập. Mẫu cũng chỉ gồm các mã có dữ liệu trong danh mục và hai bộ quy tắc có tham số cố định. Em dùng kết quả để mô tả những gì xảy ra trong tập đã khảo sát. Muốn mở rộng kết luận, em sẽ chọn thêm các giai đoạn chưa dùng, công bố cách chọn mẫu và kiểm tra độ nhạy khi thay giả định về phí.

### Nếu nhà cung cấp dữ liệu hoặc dịch vụ AI gián đoạn ngay lúc demo thì sao?

Em phân biệt dữ liệu đã lưu với yêu cầu đang cần nguồn bên ngoài. Người dùng vẫn có thể mở lịch sử sẵn có nếu kho và backend còn phục vụ, kèm theo ngày phiên cuối để nhận biết độ mới. Khi chưa lấy được giá thật của phiên mục tiêu, dự báo giữ trạng thái chờ chấm. Với AI Agent, yêu cầu thuộc các mẫu hỗ trợ có thể chạy bằng bộ định tuyến cục bộ. Em có thể mở kết quả công cụ hoặc quay lại trang Phân tích để kiểm chứng. Ở mỗi trường hợp, điều em báo cho người dùng là phần dữ liệu nào đã có, mốc thời gian nào được xác nhận và thao tác nào đang gặp lỗi.

## 12. Bảng tra khi cần mở mã nguồn trong buổi bảo vệ

Các đường dẫn API dưới đây có tiền tố chung `/api/v1`. Cột cuối dẫn tới nơi xử lý thao tác vừa trình bày. Khi cần giải thích một kết quả, bắt đầu từ màn hình hoặc bản ghi đã lưu rồi lần về đoạn xử lý tương ứng.

| Màn hình hoặc công việc | Yêu cầu tiêu biểu | Điểm đối chiếu |
|---|---|---|
| Nạp và kiểm tra một mã | `POST /pipeline/run`, `GET /pipeline/layers/AAPL` | [Bộ điều phối nạp dữ liệu](../backend/app/api/v1/endpoints/pipeline.py) · [Bronze](../backend/app/lakehouse/bronze.py) · [Silver](../backend/app/lakehouse/silver.py) · [Gold](../backend/app/lakehouse/gold.py) |
| Tổng quan | `GET /dashboard/AAPL` | [Trang Tổng quan](../frontend/src/pages/Dashboard.tsx) · [Dịch vụ tổng quan](../backend/app/services/dashboard_service.py) |
| Thị trường | `GET /stocks/AAPL`, `GET /stocks/compare` | [Trang Thị trường](../frontend/src/pages/MarketData.tsx) · [Dịch vụ đọc giá](../backend/app/services/market_service.py) |
| Phân tích | `GET /stocks/AAPL/indicators` | [Trang Phân tích](../frontend/src/pages/TechnicalAnalysis.tsx) · [Dịch vụ tính chỉ báo](../backend/app/services/indicator_service.py) |
| Dự báo | `GET /forecast/published/AAPL`, `GET /forecast/verified/AAPL`, `GET /forecast/path-replay/AAPL` | [Trang Dự báo](../frontend/src/pages/Forecasting.tsx) · [Huấn luyện và lập tập kiểm tra](../backend/app/forecasting/trainer.py) |
| Công bố và chấm dự báo | `GET /forecast/published/AAPL`, `GET /forecast/accuracy` | [Lập dự báo phiên kế tiếp](../backend/app/services/next_session_forecast.py) · [Đối chiếu với giá thực tế](../backend/app/services/forecast_scoring.py) |
| Chiến lược | `POST /backtests/run`, `POST /backtests/walk-forward`, `GET /backtests/multi-symbol-report` | [Ba thẻ trên web](../frontend/src/pages/Backtesting.tsx) · [Bộ mô phỏng](../backend/app/backtesting/simulator.py) · [Kiểm định cuốn chiếu](../backend/app/backtesting/walk_forward.py) · [Báo cáo đa mã](../backend/app/services/walk_forward_report_service.py) |
| AI Agent | `POST /agent/chat` | [Khung hội thoại và kết quả công cụ](../frontend/src/components/agent/ChatBox.tsx) · [Danh mục hàm được phép gọi](../backend/app/agent/tool_registry.py) |
| Hệ thống | `GET /system/status`, `GET /quality/gate` | [Trang Hệ thống](../frontend/src/pages/SystemStatus.tsx) · [Cổng chất lượng](../backend/app/services/quality_gate_service.py) |

Số liệu AAPL dùng trong lời nói được trích từ Bảng 5.1, 5.2 và 6.2. Để đối chiếu tỷ lệ đa mã, mở trường `head_to_head` trong hai báo cáo ngày 20/11/2026. Trường `paired_windows` ghi số cửa sổ thực sự ghép cặp. Trường `symbols_compared` ghi số mã thực sự được so. [Bản khóa luận hiệu đính](../KHOA_LUAN/KLTN_04_HIEU_DINH.docx) · [Báo cáo giao cắt SMA](../backend/data/multi_symbol_walkforward.json) · [Báo cáo RSI](../backend/data/multi_symbol_walkforward_rsi.json)

## Câu hỏi bổ sung cho slide 6 và 7

**Cả 966 mã đều có dự báo cho phiên này chưa?**

Lúc 07:41 ngày 16/12, em kiểm tra được 927 mã đủ điều kiện công bố, trong đó 62 mã có cả ba mô hình. Với 29 mã Đức, sổ có dự báo nhưng em chưa xác nhận được nến tham chiếu đã chốt. Mười mã còn lại thiếu dự báo trong sổ cho phiên này.

**Em đo độ chính xác sau công bố thế nào?**

Em kiểm tra giờ công bố và giá tham chiếu, rồi đợi nến sau giờ chốt. Đến 07:20 ngày 16/12, em xác minh được 1.448 lượt qua các phiên đã qua. Sau khi loại 38 lượt đứng giá, có 704 trên 1.410 lượt đúng hướng, tương ứng 49,93%. Với riêng AZN chỉ có một lượt đủ điều kiện. Em mở hàng chi tiết để Hội đồng kiểm tra vì sao mô hình dự báo tăng mà giá thực tế giảm.

[Đối chiếu ngày 16/12/2026](audits/settlement_2026-12-16/README.md)

## Slide 13 · Dự báo toàn danh mục

Global Multi-task LSTM học chung trên cửa sổ 20 phiên và dự báo trực tiếp T+1, T+5, T+10, T+20. Lúc 08:41 ngày 16/12/2026, hệ thống xét 966 mã và công bố đủ bốn kỳ hạn cho 811 mã, tổng cộng 3.244 dự báo. Có 15 mã thiếu cửa sổ liên tục và 140 mã đã qua giờ mở cửa phiên kế tiếp. Đây là kết quả của riêng đợt công bố đó. Khi trình bày sổ tích lũy, em đọc lại số lượt và số ngày đích tại thời điểm demo.

Trong hai đợt kiểm định cuốn chiếu trên FPT, VCB, AAPL và MSFT, mỗi mô hình có 202 dự báo cho mỗi kỳ hạn. Ở T+5, MAE lợi suất trung bình đều theo mã và đợt là 2,590 điểm phần trăm với Global LSTM, 2,557 với mô hình giữ nguyên giá và 2,449 với LSTM riêng. Kết quả hồi cứu trên bốn mã cho thấy việc tăng độ phủ chưa đồng thời cải thiện sai số.

Khi demo, em mở Bộ lọc cổ phiếu, chọn một phiên có FPT và thị trường VN. Em so biến động của FPT với trung bình các mã cùng thị trường trong phiên. Nếu thiếu phân ngành, em dừng ở cấp thị trường. Em mở Kiểm chứng Global LSTM và đọc số lượt đã chấm cùng số ngày đích. Nhiều mã trong một ngày chỉ phản ánh một phiên thị trường. Nếu T+5 chưa có giá thực tế, sai số còn để trống.
