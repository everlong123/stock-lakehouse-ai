
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const root=process.cwd(), tmp='C:/Users/acer/AppData/Local/Temp/kltn-defense-revision', base='C:/Users/acer/.codex/plugins/cache/openai-primary-runtime/presentations/26.1209.12334/skills/presentations', rt='C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1209-1414-0_26.1209.1414.0_x64__3k8sg7r9htsxt/dependencies';
process.env.RUNTIME_NODE_MODULES=rt+'/node/node_modules';
// Đổi đường dẫn tệp thành URL rồi nạp mô-đun bằng import() khi script cần dùng.
const lib=p=>import(pathToFileURL(p).href);
const {Presentation,PresentationFile}=await lib(rt+'/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs');
const {defineLayoutSlot,fillLayoutSlot,addSlideNumber}=await lib(base+'/container_tools/native_layout_slots.mjs');
const {makeSpeakerNotesParagraphs,finalizePresentation}=await lib(base+'/container_tools/artifact_tool_utils.mjs');
const p=Presentation.create({slideSize:{width:1280,height:720}});
const C={navy:'#173451',deep:'#0A2336',teal:'#0B5F8A',mint:'#2A8F7A',paper:'#FFFFFF',ink:'#0E2433',slate:'#1A3540',gold:'#C49A3C',light:'#E4EEEA',white:'#FFFFFF',rust:'#9D443B'};
const font='Arial', fontPolicy={basis:'design',families:[font]};
// return chuyển giá trị của biểu thức ({left,top,width,height}) về chỗ gọi pos.
const pos=(left,top,width,height)=>({left,top,width,height});
// Gom phông, cỡ chữ và màu thành một đối tượng. Các thuộc tính trong other có thể ghi đè giá trị mặc
// định.
const sty=(size,color=C.ink,bold=false,other={})=>({fontSize:size+'pt',typeface:font,color,bold,insets:{left:0,top:0,right:0,bottom:0},verticalAlignment:'middle',...other});
const nil={style:'solid',fill:'none',width:0};
// Thêm hình chữ nhật vào slide theo vị trí, kích thước và màu đã truyền.
function rect(s,x,y,w,h,color,name='Hình nền'){return s.shapes.add({name,geometry:'rect',position:pos(x,y,w,h),fill:color,line:nil});}
// return chuyển giá trị của biểu thức t về chỗ gọi txt.
function txt(s,v,x,y,w,h,size,color=C.ink,bold=false,name='Nội dung',opts={}){let t=s.shapes.add({name,geometry:'textbox',position:pos(x,y,w,h),fill:'none',line:nil});t.text=v;t.text.style=sty(size,color,bold,opts);return t;}
const master=p.masters.add('Nội dung');const layout=p.layouts.add('Trang nội dung');layout.setParentLayoutId(master.id);
const title=defineLayoutSlot(layout,{name:'Title',type:'title',index:0,position:pos(70,62,1150,68),style:sty(32,C.ink,true)});
const sub=defineLayoutSlot(layout,{name:'Subtitle',type:'subtitle',index:1,position:pos(72,144,1136,68),style:sty(18,C.slate)});
const kicker=defineLayoutSlot(layout,{name:'Chủ đề',type:'body',index:2,position:pos(72,26,1060,29),style:sty(11,C.teal,true)});
addSlideNumber(master,{position:pos(1175,661,42,32),style:sty(11,C.slate,false,{alignment:'right'})});
// return chuyển giá trị của biểu thức s về chỗ gọi body.
function body(k,t,st){let s=p.slides.add({layoutId:layout.id});s.background.fill=C.paper;fillLayoutSlot(s,title,t);fillLayoutSlot(s,kicker,k.toLocaleUpperCase('vi'));if(st)fillLayoutSlot(s,sub,st.replace(/\u002e$/u,""));return s;}
// Ghi lời nhắc trình bày và nguồn tham khảo vào ghi chú diễn giả của slide.
function notes(s,cues,sources){s.speakerNotes.text=makeSpeakerNotesParagraphs({cues,sources})}
// Thêm dòng trích nguồn ở cuối slide theo cùng một kiểu chữ.
function source(s,v){txt(s,v,72,652,1085,41,10,C.slate,false,'Nguồn',{italic:true})}
// Đặt tiêu đề, đường phân cách và phần diễn giải vào cùng một vùng của slide.
function panel(s,x,y,w,label,copy){txt(s,label,x,y,w,46,21,C.ink,true,'Panel heading');rect(s,x,y+53,w,2,C.mint);txt(s,copy,x,y+76,w,113,17.5,C.slate,false,'Diễn giải',{verticalAlignment:'top'});}
// Đặt nhãn ngắn tại tọa độ được truyền vào.
function marker(s,v,x,y,w=350){txt(s,v,x,y,w,30,12,C.teal,true);}
// Hiển thị giá trị nổi bật với kích thước và màu chữ được chọn.
function val(s,v,x,y,w,size=49,col=C.teal){txt(s,v,x,y,w,96,size,col,true);}
// return chuyển giá trị của biểu thức T về chỗ gọi table.
function table(s,values,widths,x,y,rowH){let w=widths.reduce((a,b)=>a+b,0);let T=s.tables.add({rows:values.length,columns:widths.length,left:x,top:y,width:w,height:values.length*rowH,values});T.styleOptions={headerRow:false,bandedRows:false};T.borders.assign({style:'solid',fill:C.paper,width:1});widths.forEach((ww,j)=>{T.columns.get(j).width=ww});values.forEach((r,i)=>{T.rows[i].height=rowH;r.forEach((v,j)=>{let cell=T.getCell(i,j);cell.fill=i===0?C.navy:(i%2?C.light:'#EFF3EE');cell.text.style=sty(i===0?15:18,i===0?C.white:C.ink,i===0||j===0,{alignment:j===0?'left':'right',insets:{left:14,right:16,top:5,bottom:5}});});});return T;}
const doc='Báo cáo khóa luận, KHOA_LUAN/KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx';
const wf='backend/data/multi_symbol_walkforward.json và backend/data/multi_symbol_walkforward_rsi.json, lần đo ngày 20/11/2026.';
// Chờ đọc ảnh PNG từ đĩa rồi chèn ảnh vào slide tại tọa độ và kích thước đã định.
const chartImg=async(s,file,x,y,w,h)=>{let data=await fs.readFile(path.join(root,file));s.images.add({blob:data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength),contentType:'image/png',fit:'contain',alt:'Giao diện Anchor trong ảnh chụp kiểm tra của dự án',position:pos(x,y,w,h)});};

let s=p.slides.add();s.background.fill=C.white;
rect(s,0,0,1280,10,C.navy);
const logo=await fs.readFile(tmp+'/1-image1.png');
s.images.add({blob:logo.buffer.slice(logo.byteOffset,logo.byteOffset+logo.byteLength),contentType:'image/png',alt:'Biểu trưng HCMUTE',fit:'contain',position:pos(70,37,88,113)});
txt(s,'TRƯỜNG ĐẠI HỌC CÔNG NGHỆ KỸ THUẬT TP. HCM',193,49,1012,46,20,C.navy,true);
txt(s,'Khoa Công nghệ Thông tin',195,104,960,34,17,C.slate);
rect(s,72,173,1132,2,'#D8DFE2');
txt(s,'BẢO VỆ KHÓA LUẬN TỐT NGHIỆP',72,208,1130,41,15,C.teal,true);
txt(s,'Xây dựng nền tảng Data Lakehouse\nphân tích và dự báo chứng khoán thời gian thực\nứng dụng học sâu và AI Agent',69,261,1141,208,37,C.navy,true,'Title');
rect(s,0,504,1280,216,C.navy);
txt(s,'SINH VIÊN THỰC HIỆN',74,530,565,32,12,C.gold,true);
txt(s,'Phan Hoàng An',72,573,542,50,27,C.white,true);
txt(s,'MSSV 22110095   /   Ngành CNTT · Chuyên ngành Hệ thống thông tin',74,638,572,42,13,C.white);
txt(s,'GIẢNG VIÊN HƯỚNG DẪN',720,530,480,32,12,C.gold,true);
txt(s,'ThS. Trần Quang Khải',718,573,489,50,27,C.white,true);
notes(s,['Kính thưa Hội đồng, em là Phan Hoàng An, sinh viên ngành Hệ thống thông tin. Em xin trình bày khóa luận do thầy Trần Quang Khải hướng dẫn.'],[doc+', trang bìa. Ngành, họ tên, MSSV và giảng viên theo xác nhận của sinh viên.','Biểu trưng HCMUTE trích từ trang bìa khóa luận tham khảo trong thư mục KHOA_LUAN.']);
const sections=['Tổng quan đề tài','Nghiệp vụ và thiết kế hệ thống','Phương pháp dự báo và kiểm định','Kết quả thực nghiệm','Kết luận và hướng phát triển'];
const roman=['I','II','III','IV','V'];
// return chuyển giá trị của biểu thức 'Phần '+roman[i]+'. '+sections[i] về chỗ gọi part.
const part=i=>'Phần '+roman[i]+'. '+sections[i];
s=body('Báo cáo khóa luận tốt nghiệp','Mục lục','');
const ranges=['03–06','07–23','24–31','32–36','37–38'];
txt(s,'PHẦN',76,168,120,35,12,C.slate,true);txt(s,'NỘI DUNG',193,168,870,35,12,C.slate,true);txt(s,'TRANG',1070,168,127,35,12,C.slate,true,'Cột trang',{alignment:'right'});
sections.forEach((name,i)=>{const y=205+80*i;rect(s,72,y,1130,1,'#C8D4D8');txt(s,roman[i],75,y+9,113,61,23,C.teal,true);txt(s,name,191,y+8,885,61,22,C.navy,true,'Mục lục '+roman[i]);txt(s,ranges[i],1068,y+10,130,58,17,C.slate,false,'Phạm vi trang',{alignment:'right'});});
notes(s,['Em sẽ trình bày bài toán trước, sau đó đi vào thiết kế hệ thống và phương pháp kiểm định. Ở phần kết quả, em tách riêng sai số dự báo giá với hiệu quả của chiến lược giao dịch.'],[]);
s=body(part(0),'Mục tiêu và phạm vi nghiên cứu','Đề tài xây dựng một hệ thống thông tin phục vụ phân tích và đánh giá dự báo chứng khoán');
panel(s,72,243,533,'Mục tiêu','Tổ chức dữ liệu giá có thể truy vết tới nguồn. Dùng cùng kho dữ liệu để dự báo, mô phỏng giao dịch và tra cứu kết quả.');
panel(s,671,243,533,'Phạm vi thực nghiệm','Đánh giá ba mô hình dự báo trên mã AAPL. So sánh hai chiến lược giao dịch với mua và giữ trên mẫu 102 mã cổ phiếu.');
rect(s,72,522,1132,85,C.light);
txt(s,'Người dùng có thể kiểm tra dữ liệu, theo dõi dự báo từng phiên và đối chiếu kết quả ngay trên giao diện web.',92,529,1093,71,17,C.ink);
notes(s,['Bài toán của ngành Hệ thống thông tin ở đây là tổ chức đường đi của thông tin từ dữ liệu nguồn tới người sử dụng. Người dùng cần biết con số đến từ đâu và phép đo nào đã tạo ra nó.','Hai thực nghiệm có phạm vi khác nhau: dự báo giá dùng ví dụ AAPL, còn kiểm thử chiến lược sử dụng mẫu 102 mã.'],[doc+', phần Mở đầu và chương 6.']);
s=body(part(0),'Chiến lược có lãi đã đủ để kết luận?','Ví dụ mở đầu là chiến lược giao cắt hai đường trung bình trên cổ phiếu Apple (AAPL).');
marker(s,'CHIẾN LƯỢC GIAO CẮT',74,244,490);marker(s,'MUA VÀ GIỮ CÙNG MÃ',646,244,500);
val(s,'+316,95%',70,278,545,53,C.ink);val(s,'+1.117,86%',640,278,572,53,C.teal);
txt(s,'Lợi nhuận tích lũy trong lần mô phỏng được ghi ở báo cáo ngày 24/11/2026.',73,399,1110,58,17,C.slate);
rect(s,72,497,8,96,C.gold);txt(s,'Làm thế nào để so sánh hai cách đầu tư trên cùng dữ liệu, cùng thời điểm và cùng chi phí?',101,486,1060,115,23,C.ink,true);
source(s,'Nguồn số liệu: báo cáo khóa luận, mục đánh giá chiến lược trên một mã.');notes(s,['Cả hai cách đầu tư bắt đầu với cùng số vốn. Nếu chỉ nhìn vào con số hơn 300%, ta sẽ bỏ qua việc chính cổ phiếu này đã tăng mạnh trong kỳ.','Từ ví dụ đó, em đặt ra hai mục tiêu: xây dựng dữ liệu có thể truy vết và dùng lại dữ liệu ấy để đánh giá mô hình, chiến lược.'],[doc+', chương 6, bảng kết quả backtest AAPL ngày 24/11/2026. Tệp latest hiện tại đã được cập nhật cho một giai đoạn khác.']);

s=body(part(0),'Khoảng trống nằm ở tính nhất quán của phép đo','Dự báo, backtest và giao diện cần dựa trên cùng dữ liệu đã kiểm soát chất lượng.');
panel(s,72,241,350,'Dữ liệu phân tán','Nguồn thị trường khác nhau về định dạng, lịch giao dịch và cách cập nhật. Bản ghi lỗi có thể làm sai chỉ báo.');
panel(s,465,241,350,'Đánh giá dễ lệch','Nếu dùng dữ liệu tương lai hoặc khớp lệnh ngay tại giá đã biết, kết quả mô phỏng có thể lạc quan hơn thực tế.');
panel(s,858,241,350,'Khó truy nguyên','Một con số trên màn hình cần chỉ ra mã, khoảng thời gian, dữ liệu đầu vào, mô hình và cách tính.');
rect(s,72,516,1132,80,C.light);txt(s,'Đề tài tập trung xây dựng một quy trình thông tin thống nhất từ tiếp nhận dữ liệu đến đối chiếu kết quả.',92,522,1090,66,17,C.ink,true);
notes(s,['Khoảng trống nghiên cứu trong phạm vi khóa luận là khả năng kết nối các khâu phân tích thành một hệ thống có thể kiểm chứng. Các phần mềm riêng lẻ có thể cho ra kết quả nhưng khó kiểm tra phép đo và nguồn dữ liệu.','Đóng góp được đánh giá bằng tính nhất quán, truy vết và kết quả thực nghiệm, không phải tuyên bố dự báo thị trường chính xác.'],[doc+', phần Mở đầu và tổng quan đề tài.']);

s=body(part(0),'Phạm vi chức năng bao quát quy trình phân tích','Hệ thống phục vụ tra cứu và nghiên cứu dữ liệu cổ phiếu, không thực hiện giao dịch thật.');
const scope=[['Dữ liệu','Thu thập OHLCV, chuẩn hóa phiên, theo dõi chất lượng và phân vùng lưu trữ.'],['Phân tích','Tính chỉ báo, tạo đặc trưng, huấn luyện và chấm điểm mô hình dự báo.'],['Đánh giá','Mô phỏng chiến lược với chi phí, so sánh benchmark và chạy kiểm định trượt.'],['Khai thác','Giao diện Anchor để tra cứu; Agent dùng công cụ backend để trả lời câu hỏi định lượng.']];
scope.forEach(([h,d],i)=>{const y=222+i*94;if(i)rect(s,72,y,1132,1,'#CFDADB');txt(s,h,74,y+9,235,68,19,C.navy,true);txt(s,d,326,y+7,867,73,16.5,C.slate);});
notes(s,['Đối tượng sử dụng là người nghiên cứu hoặc người dùng muốn xem dữ liệu và kết quả phân tích. Phạm vi không bao gồm gửi lệnh mua bán đến sàn.','Các chức năng được trình bày tiếp theo theo đúng luồng: dữ liệu, xử lý, đánh giá rồi khai thác.'],[doc+', chương 1 và 3.','docs/architecture.md và docs/ai_agent.md.']);

s=body(part(1),'Yêu cầu hệ thống xuất phát từ nhu cầu sử dụng','Mỗi chức năng được gắn với yêu cầu về chất lượng, khả năng tái lập và truy vết.');
panel(s,72,235,350,'Dữ liệu đáng tin cậy','Nạp dữ liệu từ nhiều nguồn, phát hiện bản ghi sai và chuẩn hóa phiên giao dịch trước khi tính chỉ báo.');
panel(s,465,235,350,'Đánh giá công bằng','Dự báo theo trật tự thời gian; mô phỏng khớp ở phiên sau và tính chi phí giao dịch.');
panel(s,858,235,350,'Kết quả có thể kiểm tra','Tra cứu đồ thị, mô hình và chiến lược trên giao diện. Trợ lý AI lấy số liệu từ công cụ hệ thống.');
rect(s,72,502,1132,102,C.light);
txt(s,'Yêu cầu xuyên suốt',92,510,220,34,15,C.teal,true);
txt(s,'Không dùng dữ liệu tương lai, truy lại nguồn và thời điểm, chạy lại cho kết quả nhất quán',92,547,1080,48,17,C.ink,true);
notes(s,['Chương khảo sát trong báo cáo chuyển nhu cầu người sử dụng thành các yêu cầu chức năng và phi chức năng. Ba cụm trên tóm lược phần cốt lõi.','Điểm cần nhấn mạnh là hệ thống không chỉ tạo biểu đồ hay dự báo. Mỗi kết quả phải được giải thích bằng dữ liệu và quy tắc đã dùng.'],[doc+', chương 1, mục 1.3.']);

s=body(part(1),'Hai tác nhân, một chuỗi giá trị phân tích','Anchor kết hợp thao tác của người nghiên cứu với các công việc dữ liệu do hệ thống thực hiện.');
marker(s,'NGƯỜI NGHIÊN CỨU',75,224,400);marker(s,'HỆ THỐNG ANCHOR',75,419,420);
const userSteps=[['Khám phá','Chọn mã và khoảng thời gian'],['Phân tích','Đọc giá, khối lượng và chỉ báo'],['Đánh giá','Dự báo hoặc thử chiến lược'],['Diễn giải','Đối chiếu số liệu và giới hạn']];
userSteps.forEach(([h,d],i)=>{const x=72+i*285;rect(s,x,268,260,128,i===3?C.navy:(i%2?C.light:'#EFF3EE'));txt(s,String(i+1).padStart(2,'0'),x+15,279,46,34,13,i===3?C.gold:C.teal,true);txt(s,h,x+15,316,230,34,18,i===3?C.white:C.navy,true);txt(s,d,x+15,352,230,38,13.5,i===3?C.mint:C.slate);});
const sysSteps=[['Nạp','Lấy giá từ nguồn dữ liệu'],['Kiểm soát','Chuẩn hóa và kiểm tra chất lượng'],['Cung cấp','Đưa dữ liệu phân tích lên giao diện'],['Đối chiếu','Chấm dự báo khi có giá thực tế']];
sysSteps.forEach(([h,d],i)=>{const x=72+i*285;rect(s,x,449,260,111,i===3?C.navy:(i%2?C.light:'#EFF3EE'));txt(s,h,x+15,457,230,34,17,i===3?C.white:C.navy,true);txt(s,d,x+15,496,230,52,13.5,i===3?C.mint:C.slate);});
txt(s,'Kết quả phục vụ nghiên cứu và ra quyết định có thông tin; Anchor không gửi lệnh giao dịch.',74,590,1126,44,16,C.ink,true);
notes(s,['Người dùng hệ thống trong phạm vi đồ án là người nghiên cứu hoặc nhà đầu tư tự tìm hiểu dữ liệu. Vai trò hệ thống tự động gồm nạp dữ liệu, quản lý chất lượng và đối chiếu kết quả.','Đây là mô tả tác nhân nghiệp vụ, không phải phân quyền tài khoản. Prototype hiện chưa triển khai xác thực người dùng.'],[doc+', chương 1 và chương 3.','docs/ai_agent.md và docs/architecture.md.']);

s=body(part(1),'Từ bối cảnh thị trường đến phân tích từng mã','Người dùng dùng cùng mã và khoảng thời gian để nối biểu đồ, chỉ báo và phép so sánh.');
const research=[['01 · Chọn phạm vi','Chọn mã cổ phiếu và khoảng thời gian cần khảo sát.'],['02 · Xem diễn biến','Đọc giá đóng cửa, khối lượng và hồ sơ biến động theo kỳ.'],['03 · Phân tích kỹ thuật','Bật SMA, EMA, RSI, MACD hoặc Bollinger trên chuỗi giá.'],['04 · Đối chiếu mã','So sánh tối đa 5 mã bằng chỉ số hóa tại mốc 100; xem hoặc xuất bảng phiên.']];
research.forEach(([h,d],i)=>{const x=72+i*285;rect(s,x,239,260,257,i===3?C.navy:(i%2?C.light:'#EFF3EE'));txt(s,h,x+16,257,226,61,16,i===3?C.white:C.navy,true);rect(s,x+16,324,48,3,i===3?C.gold:C.teal);txt(s,d,x+16,346,226,130,15,i===3?C.mint:C.slate,false,'Bước nghiệp vụ',{verticalAlignment:'top'});});
rect(s,72,528,1132,73,C.light);txt(s,'Đầu ra là bức tranh diễn biến có ngữ cảnh, không phải tín hiệu mua hoặc bán.',91,535,1090,59,17,C.ink,true);
notes(s,['Dashboard trả lời câu hỏi về một mã đang theo dõi. Trang Thị trường cho phép xem toàn lịch sử, hồ sơ thống kê, so sánh tối đa năm mã đã quy về cùng mốc 100 và xuất bảng phiên. Trang Phân tích chồng các chỉ báo kỹ thuật lên giá.','Cách demo dễ theo dõi là chọn AAPL, giữ một khoảng thời gian xuyên suốt, rồi giải thích ý nghĩa của chỉ báo và phép so sánh. Các chỉ báo chỉ hỗ trợ quan sát.'],['frontend/src/pages/Dashboard.tsx, MarketData.tsx và TechnicalAnalysis.tsx.','docs/HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md, mục 10.8.']);

s=body(part(1),'Dự báo đã công bố và thử mô hình có mục tiêu riêng','Mỗi đường đi trả lời một câu hỏi khác nhau nhưng đều gắn kết quả với mã và phiên mục tiêu.');
marker(s,'A · THEO DÕI DỰ BÁO ĐÃ CÔNG BỐ',74,215,530);marker(s,'B · TỰ THỬ MÔ HÌNH',660,215,520);
const forecastA=[['Chọn mã','Xem dự báo lưu sẵn cho phiên tới'],['Đọc kết quả','Giá dự báo và khoảng bất định'],['Chờ phiên đóng cửa','Có giá thực tế mới chấm sai số']];
forecastA.forEach(([h,d],i)=>{const y=260+i*92;rect(s,72,y,537,76,i%2?C.light:'#EFF3EE');txt(s,h,89,y+6,166,62,16,C.navy,true);txt(s,d,270,y+6,323,62,14.5,C.slate);});
const forecastB=[['Cấu hình','Chọn mã, Linear Regression / ARIMA / LSTM và số phiên'],['Thực hiện','Train mô hình mới hoặc dùng mô hình đã có'],['Đọc kết quả','Xem sai số hold-out, đường dự báo và vùng dự báo']];
forecastB.forEach(([h,d],i)=>{const y=260+i*92;rect(s,671,y,533,76,i%2?C.light:'#EFF3EE');txt(s,h,687,y+6,149,62,16,C.navy,true);txt(s,d,840,y+6,346,62,14.5,C.slate);});
rect(s,72,551,1132,61,C.navy);txt(s,'Dự báo chỉ hỗ trợ tham khảo; không tự tạo lệnh và không bảo đảm giá sẽ đạt mức dự báo.',91,555,1090,53,16,C.white,true);
notes(s,['Trang Dự báo có hai nghiệp vụ. Người dùng có thể xem dự báo đã được batch công bố và kiểm chứng sau khi có giá đóng cửa thực tế, hoặc tự chọn mô hình để train và dự báo cho mục tiêu nghiên cứu.','Khi tự thử, người dùng chọn mã, mô hình và horizon. Có thể train lại từ đầu hoặc tái sử dụng mô hình đã lưu. Hold-out đo chất lượng trên lịch sử chưa dùng huấn luyện. Dự báo tương lai có khoảng bất định.'],['frontend/src/pages/Forecasting.tsx.','docs/HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md, mục 11.4.']);

s=body(part(1),'Backtest so sánh chiến lược trên cùng đối chứng','Backtest trả lời điều gì đã xảy ra trong một mô phỏng lịch sử theo quy tắc đã chọn.');
const bt=[['Cấu hình thử nghiệm','Mã · MA Crossover / RSI · tham số · vốn · phí · trượt giá'],['Sinh tín hiệu','Tính mua / bán trên dữ liệu đã biết tại thời điểm đó'],['Mô phỏng khớp lệnh','Khớp ở phiên kế tiếp, cập nhật tiền mặt và vị thế'],['Đánh giá kết quả','Đọc lợi nhuận, drawdown, đường vốn và giao dịch'],['So sánh công bằng','Đối chiếu Buy & Hold trên cùng mã, kỳ và chi phí']];
bt.forEach(([h,d],i)=>{const y=213+i*73;rect(s,72,y,1132,64,i===4?C.navy:(i%2?C.light:'#EFF3EE'));txt(s,h,90,y+5,267,54,16,i===4?C.white:C.navy,true);txt(s,d,375,y+5,804,54,14.5,i===4?C.mint:C.slate);});
txt(s,'Walk-forward lặp phép đo qua các cửa sổ thời gian và nhiều mã để xem kết quả có ổn định hay không.',74,590,1125,47,15.5,C.ink,true);
notes(s,['Form cho phép chọn mã, chiến lược, tham số, vốn ban đầu, phí và trượt giá. MA Crossover mua khi đường trung bình ngắn cắt lên đường dài và bán khi cắt xuống. RSI dùng ngưỡng quá bán/quá mua.','Tín hiệu cuối phiên được khớp tại phiên sau để tránh nhìn trước. Buy & Hold là đối chứng trên cùng kỳ và cùng chi phí. Walk-forward mở rộng kiểm tra qua nhiều cửa sổ, không đồng nghĩa chiến lược chắc chắn có lãi trong tương lai.'],['frontend/src/pages/Backtesting.tsx.','docs/HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md, mục 11.5.']);

s=body(part(1),'AI Agent biến câu hỏi thành thao tác nghiệp vụ','Agent lấy số liệu từ công cụ của hệ thống rồi diễn giải kết quả theo ngữ cảnh câu hỏi.');
const agentFlow=[['Câu hỏi','“RSI của VCB là bao nhiêu?”'],['Nhận diện ý định','Mã VCB · nghiệp vụ chỉ báo RSI'],['Gọi công cụ','Đọc dữ liệu và tính toán từ backend'],['Trả lời có căn cứ','Nêu kết quả, thời điểm và dấu vết công cụ']];
agentFlow.forEach(([h,d],i)=>{const x=72+i*285;rect(s,x,256,260,191,i===3?C.navy:(i%2?C.light:'#EFF3EE'));txt(s,String(i+1).padStart(2,'0'),x+15,270,48,34,13,i===3?C.gold:C.teal,true);txt(s,h,x+15,311,230,42,16,i===3?C.white:C.navy,true);txt(s,d,x+15,357,230,77,14,i===3?C.mint:C.slate,false,'Mô tả nghiệp vụ',{verticalAlignment:'top'});});
rect(s,72,486,1132,104,C.light);txt(s,'Nhóm yêu cầu hỗ trợ',91,492,247,34,14,C.teal,true);txt(s,'Tra cứu dữ liệu  ·  Phân tích kỹ thuật  ·  Dự báo  ·  Backtest / walk-forward',91,528,1086,39,17,C.ink,true);txt(s,'Kết luận đầu tư và lệnh giao dịch nằm ngoài phạm vi hệ thống.',91,565,1086,24,13,C.rust,true);
notes(s,['Người dùng có thể hỏi giá, chỉ báo, so sánh mô hình, dự báo, backtest hoặc kết quả walk-forward. Agent chọn một hay nhiều công cụ thuộc 17 công cụ nghiệp vụ; backend thực hiện phép tính và trả dữ liệu có cấu trúc. Mô hình ngôn ngữ diễn đạt kết quả chứ không tự bịa số liệu thị trường.','Hệ thống lưu lịch sử hội thoại và dấu vết gọi công cụ. Câu hỏi về việc nên mua hay bán không phải đầu ra nghiệp vụ được bảo đảm.'],['frontend/src/pages/AIAgent.tsx.','docs/ai_agent.md và docs/HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md, mục 11.6.']);

s=body(part(1),'Dữ liệu được kiểm soát trước khi khai thác','Dữ liệu đi từ nguồn qua kiểm tra và chuẩn hóa rồi mới phục vụ biểu đồ, mô hình và backtest.');
const dataFlow=[['Nguồn thị trường','Giá và khối lượng theo lịch giao dịch'],['Tiếp nhận','Lưu bản gốc cùng nguồn và thời điểm'],['Kiểm soát','Chuẩn hóa phiên, kiểm tra lỗi và độ mới'],['Cấp dữ liệu','Tạo dữ liệu phân tích cho các nghiệp vụ'],['Hiển thị / chấm','Web đọc dữ liệu; dự báo chấm sau khi có giá thật']];
dataFlow.forEach(([h,d],i)=>{const x=72+i*227;rect(s,x,252,207,202,i===4?C.navy:(i%2?C.light:'#EFF3EE'));txt(s,String(i+1).padStart(2,'0'),x+13,267,41,32,12,i===4?C.gold:C.teal,true);txt(s,h,x+13,308,180,49,15.5,i===4?C.white:C.navy,true);txt(s,d,x+13,364,180,73,13.5,i===4?C.mint:C.slate,false,'Quy tắc nghiệp vụ',{verticalAlignment:'top'});});
rect(s,72,505,1132,90,C.light);txt(s,'Khi dữ liệu chưa đủ hoặc có cảnh báo, người dùng cần thấy trạng thái và mốc cập nhật để diễn giải đúng kết quả.',91,514,1091,70,16,C.ink,true);
notes(s,['Quy trình lưu bản gốc để truy vết, chuẩn hóa về phiên giao dịch, kiểm tra chất lượng rồi tạo dữ liệu phân tích. Dashboard và các nghiệp vụ phía sau dùng dữ liệu đã lưu trong Lakehouse.','Trang Hệ thống hiển thị sức khỏe dịch vụ và báo cáo chất lượng. Cảnh báo freshness hoặc đối chiếu nguồn là thông tin quan trọng để người dùng hiểu bối cảnh dữ liệu. Khi phiên mục tiêu chưa đóng cửa, forecast verification chưa chấm kết quả đó.'],['backend/app/lakehouse/bronze.py, silver.py, gold.py.','frontend/src/pages/SystemStatus.tsx và docs/data_verification.md.']);

s=body(part(1),'Kiến trúc tổng thể của hệ thống','Triển khai: lưu trữ trong WSL; ứng dụng chạy trực tiếp trên Windows');
const st=[['Thu thập','Yahoo Finance, SSI iBoard','Tiếp nhận dữ liệu giá, khối lượng và thông tin nhà cung cấp.'],['Lưu trữ','MinIO + MySQL (WSL)','Docker trong WSL: MinIO lưu Parquet; MySQL lưu metadata và lịch sử.'],['Xử lý','FastAPI trên Windows','Tính đặc trưng, tạo dự báo, chạy mô phỏng và cung cấp kết quả qua API.'],['Khai thác','React + Vite trên Windows','Người dùng chọn mã, đọc đồ thị, xem dự báo hoặc hỏi trợ lý AI.']];
st.forEach(([h,tech,desc],i)=>{const y=226+i*97;if(i>0)rect(s,72,y,1133,1,'#CFDADB');txt(s,h,72,y+13,194,63,20,C.navy,true);txt(s,tech,280,y+13,345,63,17.5,C.teal,true);txt(s,desc,635,y+7,565,74,16,C.slate);});
notes(s,['Khi chạy start-all.bat, Docker Compose trong WSL khởi động MySQL và MinIO. Backend FastAPI và frontend Vite chạy trực tiếp trên Windows.','MinIO lưu Parquet và MySQL lưu metadata; đây là mô tả cấu hình khởi động, không khẳng định trạng thái chạy thực tế.'],['start-all.ps1, docker-compose.yml.','backend/app/lakehouse và frontend/src.']);

s=body(part(1),'Các dịch vụ được chia theo trách nhiệm','start-all.ps1: Docker trong WSL; API và giao diện chạy trên Windows');
const services=[['React','Vite trên Windows','Gửi yêu cầu REST, hiển thị trạng thái tác vụ và kết quả.'],['FastAPI','FastAPI trên Windows','Kiểm tra tham số, gọi service và chuẩn hóa phản hồi JSON.'],['Services','Nghiệp vụ hệ thống','Điều phối dữ liệu, dự báo, backtest, walk-forward và Agent.'],['Làm mới dữ liệu','Theo cấu hình','Dừng scheduler container; refresh nền tùy cấu hình, task Windows nếu có.'],['MinIO + MySQL','Docker trong WSL','Parquet cho chuỗi OHLCV; MySQL cho metadata và lịch sử chạy.']];
services.forEach(([h,m,d],i)=>{const y=210+i*79;if(i)rect(s,72,y,1132,1,'#CFDADB');txt(s,h,74,y+4,200,66,17,C.navy,true);txt(s,m,286,y+4,274,66,16,C.teal,true);txt(s,d,574,y+3,624,67,15.5,C.slate);});
notes(s,['React và FastAPI chạy trực tiếp trên Windows; MySQL và MinIO chạy trong Docker trên WSL khi dùng start-all.bat.','Launcher dừng scheduler container; refresh nền phụ thuộc cấu hình và Windows Scheduled Task chỉ được kích hoạt nếu đã tồn tại.'],['start-all.ps1 và backend/app/services/auto_refresh.py.']);
s=body(part(1),'Dữ liệu đi qua ba tầng của Lakehouse','Nguồn giá quốc tế và Việt Nam đi vào cùng một quy trình. Mỗi tầng đảm nhiệm một bước xử lý.');
[['Bronze','Dữ liệu nguồn','Ghi giá, khối lượng, nhà cung cấp và thời điểm thu thập.'],['Silver','Dữ liệu theo phiên','Chuẩn hóa phiên giao dịch, loại bản ghi trùng và xử lý điểm gãy thang giá.'],['Gold','Dữ liệu phân tích','Tính chỉ báo kỹ thuật và đặc trưng dùng cho dự báo, kiểm thử chiến lược.']].forEach(([h,label,d],i)=>{const x=72+i*387;rect(s,x,241,359,58,[C.navy,'#22545F',C.teal][i]);txt(s,h,x+16,243,328,55,23,C.white,true);txt(s,label,x,328,359,41,20,C.ink,true);txt(s,d,x,384,353,129,17.5,C.slate,false,'Vai trò',{verticalAlignment:'top'});});
rect(s,72,538,1133,68,C.light);txt(s,'MinIO lưu tệp Parquet theo mã, năm và tháng. FastAPI cung cấp dữ liệu cho giao diện React.',90,543,1101,58,16,C.ink);
notes(s,['Tại Bronze, em có thể xác định bản ghi đến từ nguồn nào và được thu thập lúc nào. Silver quy các dấu thời gian khác nhau về đúng phiên của sàn.','Một ví dụ ở Gold là đường trung bình động. Cùng chuỗi dữ liệu đã xử lý có thể phục vụ biểu đồ, mô hình và bộ mô phỏng. MySQL lưu metadata và lịch sử vận hành.'],[doc+', chương 3 và 4.','backend/app/lakehouse/bronze.py, silver.py, gold.py và docker-compose.yml.']);
s=body(part(1),'Một phiên bị ghi sai có thể đổi tín hiệu','Hai tình huống thực tế cho thấy vì sao cần kiểm tra dữ liệu trước khi tính đặc trưng.');
panel(s,72,249,532,'Giá giữa phiên bị giữ lại','Một bản ghi lấy khi thị trường còn mở có thể mang giá đóng cửa tạm thời. Hệ thống đối chiếu với dữ liệu trong phiên để phát hiện bản ghi bất thường.');
panel(s,671,249,532,'Chuỗi giá bị gãy thang','Sau khi chia tách cổ phiếu, hai đoạn lịch sử có thể dùng hai thang giá. Bước làm sạch dò điểm gãy để hiệu chỉnh chuỗi trước khi tính chỉ báo.');
rect(s,72,531,1132,70,C.light);txt(s,'Cổng chất lượng ghi nhận nguyên nhân lỗi để người vận hành lần về mã, phiên và nguồn dữ liệu.',90,536,1097,60,16,C.ink);
notes(s,['Nếu lấy nhầm giá giữa phiên làm giá chốt ngày, cả chỉ báo lẫn nhãn đánh giá phiên sau đều có thể bị ảnh hưởng.','Báo cáo mô tả bảy lớp kiểm tra, trong đó có tính mới, độ toàn vẹn và đối chiếu nguồn. Khi phản biện, em có thể dẫn các kiểm thử về thang giá và bản ghi đóng băng giữa phiên.'],[doc+', chương 4 và 6, phần cổng chất lượng.','backend/app/core/quality_gate.py, backend/app/services/quality_gate_service.py.']);

s=body(part(1),'Cổng chất lượng kiểm tra bảy khía cạnh','Mỗi phép kiểm tra trả trạng thái và nguyên nhân để hỗ trợ xử lý dữ liệu bất thường.');
const qchecks=[['Tính hợp lý','plausibility','Phát hiện giá hoặc chuỗi OHLCV bất thường.'],['Khớp giữa tầng','layer_agreement','Đối chiếu bản ghi Bronze, Silver và Gold.'],['Toàn vẹn','integrity','Kiểm tra ràng buộc và tính nhất quán dữ liệu.'],['Tính mới','freshness','Đánh giá cập nhật theo lịch sử phiên.'],['Đối chiếu nguồn','source_agreement','So sánh dữ liệu nội bộ với nguồn tham chiếu.'],['Ảnh chụp giữa phiên','forming_snapshots','Phát hiện giá đóng cửa tạm thời bị giữ lại.'],['Đối chiếu nhà cung cấp','provider_agreement','So sánh nguồn trong một nhóm mã luân phiên.']];
qchecks.forEach(([h,key,d],i)=>{const col=i<4?0:1,row=i<4?i:i-4,x=col?655:72,y=207+row*99;rect(s,x,y,549,85,row%2?C.light:'#EFF3EE');txt(s,h,x+14,y+5,245,35,16,C.navy,true);txt(s,key,x+265,y+6,270,31,11.5,C.teal,true);txt(s,d,x+14,y+40,520,39,13.5,C.slate);});
notes(s,['Quality gate tổng hợp kết quả theo từng nhóm mã và đưa ra verdict theo kiểm tra có trạng thái nghiêm trọng nhất. Kiểm tra đối chiếu nhà cung cấp chạy theo lô luân phiên để cân bằng chi phí.','Tên phép kiểm tra lấy trực tiếp từ QualityGateReport. Trạng thái unavailable được phân biệt với kết quả passed khi một nguồn không sẵn sàng.'],['backend/app/core/quality_gate.py, hàm run_quality_gate và các hàm check_*.','backend/app/services/quality_gate_service.py.']);

s=body(part(1),'Mỗi dự báo gắn với một mốc dữ liệu và phiên mục tiêu','Người dùng có thể biết kết quả dự báo được tạo khi nào, dành cho phiên nào và bằng mô hình nào.');
const trace=[['Mốc dữ liệu','Dữ liệu đến thời điểm nào','Giới hạn thông tin được dùng khi tạo dự báo.'],['Phiên mục tiêu','Dự báo cho phiên nào','Mốc để sau đó đối chiếu với giá đóng cửa thực tế.'],['Mô hình sử dụng','Kết quả do mô hình nào tạo','Thông tin phiên bản để so sánh các lần dự báo.']];
trace.forEach(([head,field,desc],i)=>{const y=245+i*108;rect(s,72,y,1132,88,i===1?C.light:'#EFF3EE');txt(s,head,92,y+6,180,34,17,C.navy,true);txt(s,field,282,y+6,280,34,16,C.teal,true);txt(s,desc,574,y+6,600,70,16,C.slate,false,'Diễn giải',{verticalAlignment:'top'});});
rect(s,72,588,1132,44,C.navy);txt(s,'Khi có giá đóng cửa thực tế, hệ thống mới chấm dự báo cho phiên đích.',89,589,1092,42,16,C.white,true);
notes(s,['Các trường này được bổ sung cho bản ghi dự báo trong migration forecast provenance. Kết hợp với sổ kiểm chứng, chúng trả lời ba câu hỏi: mô hình nào tạo kết quả, dữ liệu kết thúc ở đâu, và kết quả dành cho phiên nào.','An có thể lần theo ví dụ dự báo AAPL trên giao diện rồi chỉ vào các mốc này trong database/API. Bản ghi thực tế có thể để giá trị trống khi chưa được backfill, nên hãy chọn dự báo đã công bố và đã được chấm khi demo.'],[doc+', chương 3 mục 3.3 và 3.4.','backend/alembic/versions/0007_forecast_provenance.py và backend/app/services/forecast_scoring.py.']);
s=body(part(1),'Tra cứu cổ phiếu trên giao diện Anchor','Trang Tổng quan hiển thị giá và khối lượng theo mã cổ phiếu.');
await chartImg(s,'powerpoint/anchor-dashboard-temp.png',70,210,638,445);
panel(s,758,242,444,'Đọc diễn biến giá','Chọn mã và khoảng thời gian để quan sát đường giá, sau đó đối chiếu với khối lượng giao dịch bên dưới.');
txt(s,'Từ cùng mã cổ phiếu, người dùng có thể chuyển sang trang dự báo hoặc kiểm thử chiến lược.',758,453,430,136,17.5,C.slate,false,'Luồng thao tác',{verticalAlignment:'top'});
notes(s,['Khi demo, em mở Tổng quan, chọn AAPL và đổi khoảng thời gian. Em chỉ vào hai đồ thị giá và khối lượng để giải thích dữ liệu đã đi từ Gold lên giao diện ra sao.','Tiếp theo, em giữ cùng mã khi mở trang dự báo. Cách này giúp Hội đồng theo dõi một ví dụ xuyên suốt.'],['docs/audits/screens/redesign-dashboard.png, ảnh chụp giao diện của dự án.','frontend/src và báo cáo khóa luận, chương 4.']);

s=body(part(1),'Bảy trang giao diện dẫn từ tổng quan tới kiểm chứng','Anchor tổ chức chức năng theo câu hỏi người dùng về dữ liệu và kết quả.');
const pages=[['Tổng quan','Giá, khối lượng và diễn biến mã đang theo dõi'],['Thị trường','Lịch sử, thống kê, so sánh nhiều mã và bảng phiên'],['Phân tích','Biểu đồ giá cùng các chỉ báo kỹ thuật'],['Dự báo','Dự báo đã công bố, thử mô hình và kiểm chứng'],['Chiến lược','Backtest một mã và walk-forward đa mã'],['AI Agent','Hỏi dữ liệu bằng ngôn ngữ tự nhiên'],['Hệ thống','Trạng thái dịch vụ và chất lượng dữ liệu']];
pages.forEach(([h,d],i)=>{const x=72+(i%2)*574,y=208+Math.floor(i/2)*103;rect(s,x,y,548,87,i%2?C.light:'#EFF3EE');txt(s,String(i+1).padStart(2,'0'),x+14,y+8,52,69,20,C.teal,true);txt(s,h,x+75,y+7,179,35,16.5,C.navy,true);txt(s,d,x+255,y+7,276,70,14.5,C.slate);});
notes(s,['Trang Tổng quan là điểm vào để chọn mã, khoảng thời gian và đọc giá. Các trang tiếp theo tách dự báo khỏi chiến lược, vì hai phép đo trả lời câu hỏi khác nhau.','Khi demo, hãy chọn cùng một mã cổ phiếu rồi đi qua Tổng quan, Dự báo và Backtest để người nghe theo dõi mối liên hệ giữa dữ liệu và kết quả.'],['frontend/src và báo cáo khóa luận, chương 4.']);
s=body(part(1),'Người dùng đi từ khám phá đến chọn hướng phân tích','Cùng một mã và khoảng thời gian được giữ xuyên suốt khi chuyển giữa các trang.');
const discovery=[
 ['Tổng quan','Chọn mã trong danh mục hoặc watchlist; đọc giá, khối lượng và thông tin phiên gần nhất.'],
 ['Thị trường','Chọn khoảng thời gian; xem thống kê và bảng phiên; so sánh tối đa 5 mã hoặc xuất dữ liệu.'],
 ['Phân tích','Bật các chỉ báo cần xem; quan sát xu hướng, động lượng và biến động trên chuỗi giá.'],
];
discovery.forEach(([h,d],i)=>{const y=225+i*116;rect(s,72,y,1132,98,i===1?C.light:'#EFF3EE');txt(s,String(i+1).padStart(2,'0'),90,y+8,57,78,21,C.teal,true);txt(s,h,165,y+6,235,82,18,C.navy,true);txt(s,d,430,y+7,744,79,16,C.slate,false,'Mục tiêu và thao tác',{verticalAlignment:'middle'});});
rect(s,72,585,1132,47,C.navy);txt(s,'Kết quả là bức tranh thị trường có ngữ cảnh để tiếp tục nghiên cứu, không phải khuyến nghị mua hoặc bán.',90,588,1090,41,15,C.white,true);
notes(s,['Đây là luồng nghiệp vụ tra cứu trên giao diện. Người dùng bắt đầu bằng mã và watchlist ở Tổng quan, có thể mở rộng sang thống kê hoặc so sánh ở Thị trường, rồi bật chỉ báo trong Phân tích.','Thị trường hỗ trợ so sánh tối đa năm mã, xem bảng dữ liệu theo phiên và tải dữ liệu CSV. Trang Phân tích tổ chức chỉ báo theo xu hướng, động lượng và biến động.'],['frontend/src/pages/Dashboard.tsx, MarketData.tsx và TechnicalAnalysis.tsx.','Báo cáo khóa luận, chương 3 và 4.']);

s=body(part(1),'Mỗi nghiệp vụ có đầu vào, quy tắc và đầu ra riêng','Các trang Dự báo, Chiến lược, AI Agent và Hệ thống hỗ trợ những mục tiêu sử dụng khác nhau.');
const operations=[
 ['Dự báo','Mã · mô hình · số phiên','Xem dự báo đã công bố hoặc tự thử mô hình; kết quả được chấm khi có giá đóng cửa thực tế.'],
 ['Chiến lược','Mã · quy tắc · vốn · chi phí','Mô phỏng tín hiệu ở phiên kế tiếp; xem lợi nhuận, rủi ro và đối chứng mua-và-giữ.'],
 ['AI Agent','Câu hỏi về dữ liệu hoặc phép đo','Hệ thống truy xuất số liệu bằng công cụ nghiệp vụ; câu trả lời có thể mở dấu vết xử lý.'],
 ['Hệ thống','Trạng thái dịch vụ · chất lượng dữ liệu','Theo dõi tình trạng vận hành, độ mới dữ liệu và nguyên nhân cảnh báo.'],
];
operations.forEach(([h,input,flow],i)=>{const y=210+i*98;rect(s,72,y,1132,84,i%2?C.light:'#EFF3EE');txt(s,h,88,y+5,185,72,16.5,C.navy,true);txt(s,input,284,y+5,309,72,14.5,C.teal,true,'Đầu vào nghiệp vụ',{verticalAlignment:'middle'});txt(s,flow,616,y+4,570,73,14.5,C.slate,false,'Quy tắc và đầu ra',{verticalAlignment:'middle'});});
notes(s,['Bảng này hoàn tất bức tranh chức năng ở góc nhìn người dùng. Dự báo hỗ trợ theo dõi kết quả đã công bố hoặc thử mô hình. Chiến lược giúp mô phỏng quy tắc và so với mua-và-giữ.','Agent dùng công cụ hệ thống để trả lời câu hỏi định lượng. Trang Hệ thống dành cho việc xem trạng thái dịch vụ và chất lượng dữ liệu. Các luồng này không gửi lệnh giao dịch.','Chi tiết cách các chức năng được cài đặt trong code có thể trình bày miệng nếu Hội đồng hỏi; trọng tâm trên slide là người dùng làm gì, hệ thống áp dụng quy tắc nào và nhận lại kết quả gì.'],['frontend/src/pages/Forecasting.tsx, Backtesting.tsx, AIAgent.tsx và SystemStatus.tsx.','Báo cáo khóa luận, chương 3–6.','docs/ai_agent.md và docs/data_verification.md.']);
s=body(part(2),'Ba cách dự báo giá đóng cửa phiên kế tiếp','Hệ thống dùng hai mô hình thống kê để đối chiếu với mô hình học sâu LSTM.');
[['Hồi quy tuyến tính','Học trọng số cho các đặc trưng ở tầng Gold. Bộ chuẩn hóa chỉ học từ tập huấn luyện.'],['ARIMA (5,1,0)','Lấy sai phân giá một lần và dùng năm độ trễ để ước lượng biến động kế tiếp.'],['LSTM','Đọc chuỗi 60 phiên bằng hai tầng LSTM. Trạng thái ở bước cuối được chuyển thành dự báo.']].forEach(([h,v],i)=>panel(s,72+387*i,245,352,h,v));
rect(s,72,531,1132,76,C.light);txt(s,'Với LSTM, hệ thống theo dõi sai số trên tập kiểm định để dừng huấn luyện khi mô hình ngừng cải thiện.',90,537,1092,64,16,C.ink);
notes(s,['Hồi quy tuyến tính là mốc so sánh đơn giản cho các đặc trưng đã tính. ARIMA tập trung vào quan hệ theo thời gian bên trong chuỗi giá.','Ở LSTM, một mẫu là một cửa sổ gồm nhiều phiên. Mạng cập nhật trạng thái qua từng bước rồi dùng trạng thái cuối để ước lượng đầu ra.'],[doc+', chương 4 và 5.','backend/app/forecasting/linear_regression.py, arima.py, lstm.py và lstm_network.py.']);

s=body(part(2),'Đặc trưng kết hợp giá, kỹ thuật và bối cảnh','Cột mục tiêu được dịch một phiên để mô hình không nhận dữ liệu ở thời điểm cần dự báo.');
const feat=[['Giá và lợi suất','close, return, log return, các độ trễ và độ biến động cuộn.'],['Chỉ báo kỹ thuật','SMA/EMA, RSI, MACD, Bollinger và nhóm chỉ báo nâng cao.'],['Bối cảnh thị trường','Chế độ bull/bear/neutral và các đặc trưng tương quan.'],['Nhãn mục tiêu','Giá đóng cửa phiên tiếp theo tạo từ shift(-1), tách khỏi đầu vào.']];
feat.forEach(([h,d],i)=>{const y=220+i*92;if(i)rect(s,72,y,1132,1,'#CFDADB');txt(s,h,74,y+6,269,70,18,C.navy,true);txt(s,d,365,y+7,822,68,16,C.slate);});
rect(s,72,602,1132,38,C.navy);txt(s,'Scaler chỉ được khớp trên tập huấn luyện; phép chia giữ thứ tự thời gian.',90,603,1092,36,15,C.white,true);
notes(s,['Các nhóm đặc trưng lấy từ pipeline Gold. Ngoài giá và lợi suất, Gold tính các chỉ báo kỹ thuật và một số biến bối cảnh.','Target dùng shift âm một phiên để lấy giá cần dự báo. Cột này không được đưa vào features. Bộ chuẩn hóa được fit trên train rồi áp dụng sang các đoạn sau để tránh rò rỉ.'],['backend/app/features/price_features.py, technical_features.py, advanced_features.py, macro_features.py và target_features.py.','backend/app/forecasting/preprocessing.py.']);
s=body(part(2),'Kiểm chứng dự báo theo thứ tự thời gian','Ba mô hình dự báo giá gồm hồi quy tuyến tính, ARIMA và mạng LSTM.');
marker(s,'CHIA CHUỖI THEO THỜI GIAN',72,233,780);
[[72,792,'Huấn luyện   70%',C.navy],[864,170,'Kiểm định 15%','#386975'],[1034,170,'Kiểm tra 15%',C.teal]].forEach(([x,w,v,c])=>{rect(s,x,281,w-3,74,c);txt(s,v,x+14,285,w-28,65,15,C.white,true);});
panel(s,72,408,535,'Đánh giá trên lịch sử','Mô hình học từ các phiên trước. Đoạn cuối chuỗi dùng để đo sai số giá và tỷ lệ dự báo đúng chiều tăng, giảm.');
panel(s,672,408,532,'Đối chiếu sau khi công bố','Hệ thống lưu dự báo cho phiên kế tiếp. Khi Gold có giá đóng cửa của phiên đó, hệ thống mới chấm kết quả.');
notes(s,['Các tỷ lệ trên là cấu hình chia tập mặc định. Em giữ trật tự thời gian để phép thử phản ánh đúng việc dự báo một phiên chưa diễn ra.','Cần phân biệt chỉ số trên tập kiểm tra lịch sử và chỉ số của các dự báo đã công bố. Sổ kiểm chứng chỉ chấm khi đã có giá thực tế của phiên đích.'],[doc+', chương 4, 5.','backend/app/forecasting/dataset.py và backend/app/services/forecast_scoring.py.']);

s=body(part(2),'Bốn chỉ số trả lời hai loại câu hỏi','Sai số giá đo khoảng cách dự báo; Directional Accuracy đo khả năng dự báo đúng chiều.');
const metricRows=[['MAE','Trung bình độ lệch tuyệt đối giữa giá dự báo và giá thật.'],['RMSE','Phạt mạnh hơn các sai số lớn do bình phương trước khi lấy căn.'],['MAPE','Sai số tuyệt đối tính theo tỷ lệ so với giá thực tế.'],['Directional Accuracy','Tỷ lệ phiên dự báo đúng chiều tăng hoặc giảm.']];
metricRows.forEach(([h,d],i)=>{const y=219+i*91;rect(s,72,y,1132,76,i%2?C.light:'#EFF3EE');txt(s,h,90,y+5,280,64,18,C.navy,true);txt(s,d,390,y+5,790,64,16,C.slate);});
notes(s,['MAE và RMSE dùng đơn vị USD trên AAPL. MAPE và Directional Accuracy được biểu diễn theo phần trăm. Không có một chỉ số duy nhất đại diện cho toàn bộ chất lượng dự báo.','So sánh phải xét số phiên được chấm và cùng tập kiểm tra. Bảng trong báo cáo có số điểm khác nhau giữa các mô hình, vì vậy các giá trị được trình bày như kết quả thực nghiệm riêng.'],[doc+', chương 5, phần tiêu chí đánh giá.','backend/app/forecasting/evaluator.py.']);
s=body(part(2),'Tín hiệu hôm nay được khớp ở phiên kế tiếp','Quy tắc này giữ đúng thứ tự giữa lúc chiến lược biết giá đóng cửa và lúc có thể đặt lệnh.');
panel(s,72,235,534,'Cuối phiên t','Từ giá đã ghi nhận, quy tắc giao cắt đường trung bình (MA) hoặc chỉ số sức mạnh tương đối (RSI) sinh tín hiệu.');
panel(s,670,235,534,'Mở cửa phiên t + 1','Bộ mô phỏng khớp lệnh theo giá mở cửa, tính phí giao dịch 0,10% và trượt giá 0,05% theo cấu hình thực nghiệm.');
rect(s,72,516,1132,84,C.navy);txt(s,'Đối chứng mua và giữ dùng cùng mã, cùng các phiên kiểm tra và cùng quy tắc tính chi phí.',92,522,1095,72,17.5,C.white,true);
notes(s,['Khi chỉ biết giá đóng cửa sau khi phiên đã kết thúc, việc cho phép khớp ngay tại mức giá đó sẽ tạo lợi thế cho mô phỏng. Em dịch tín hiệu sang phiên kế tiếp.','Quy tắc MA dùng giao cắt hai đường trung bình. RSI dùng ngưỡng của một chỉ báo động lượng. Hai quy tắc này tách biệt với ba mô hình dự báo giá ở phần trước.'],['backend/app/backtesting/simulator.py và benchmark.py.',wf]);
s=body(part(2),'Kiểm định trượt trên 102 mã cổ phiếu','Mẫu gồm 14 nhóm thị trường. Mỗi chiến lược có 3.722 cửa sổ đối chiếu với mua và giữ.');
marker(s,'CÁC CỬA SỔ LIÊN TIẾP',72,223,650);
for(let i=0;i<3;i++){const xx=236+130*i, yy=271+77*i;txt(s,'Lần '+(i+1),72,yy,150,59,17,C.ink,true);rect(s,xx,yy,500,57,'#CDE3DD');txt(s,'365 ngày tham chiếu',xx+15,yy+2,470,51,16,C.ink,true);rect(s,xx+500,yy,145,57,C.teal);txt(s,'90 ngày thử',xx+506,yy+2,134,51,14,C.white,true);}
txt(s,'Sau mỗi lượt, cửa sổ dịch 90 ngày. Đoạn tham chiếu cung cấp lịch sử để khởi tạo chỉ báo cho chiến lược có tham số cố định.',74,536,1110,82,18,C.slate);
source(s,'Nguồn số liệu: kết quả kiểm định đa mã ngày 20/11/2026. Độ dài cửa sổ tính theo ngày lịch.');notes(s,['Khởi tạo chỉ báo cần lịch sử trước ngày bắt đầu kiểm tra. Bộ kiểm định giữ phần lịch sử này để đường trung bình có giá trị ngay đầu cửa sổ.','Ở lần đo này tham số chiến lược đã cố định. Mỗi chênh lệch được tính từ lợi nhuận chiến lược trừ lợi nhuận mua và giữ trên đúng một cửa sổ.'],[wf,'backend/app/backtesting/walk_forward.py.']);

s=body(part(2),'Kiểm định trượt tách lịch sử khởi tạo và kỳ thử','Cấu hình cố định giúp so sánh các cửa sổ liên tiếp mà không chọn tham số dựa trên kỳ thử.');
panel(s,72,235,534,'Đoạn tham chiếu · 365 ngày','Cung cấp lịch sử để khởi tạo chỉ báo ở đầu cửa sổ. Các tham số chiến lược được giữ cố định trong lượt đánh giá.');
panel(s,671,235,533,'Đoạn kiểm tra · 90 ngày','Tính hiệu quả ngoài mẫu. Sau mỗi lượt, cửa sổ tiến thêm 90 ngày và phép đo được lặp lại.');
rect(s,72,516,1132,82,C.light);txt(s,'102 mã cổ phiếu  ·  14 nhóm thị trường  ·  3.722 cửa sổ cho mỗi bộ chiến lược',92,521,1090,70,18,C.ink,true);
notes(s,['Trong walk-forward, mỗi kỳ thử nằm sau đoạn lịch sử dùng để khởi tạo chỉ báo. Kỳ thử không được dùng để chọn tham số trong thực nghiệm được báo cáo.','Kết quả tổng hợp qua nhiều cửa sổ và nhiều mã. Cần phân biệt số cửa sổ với số mã, vì cùng một mã xuất hiện trong nhiều kỳ kiểm tra.'],[wf,'backend/app/backtesting/walk_forward.py.']);

s=body(part(2),'Kết quả mô phỏng cần được đọc cùng bối cảnh','Ba nguyên tắc giúp người dùng hiểu đúng phép so sánh giữa chiến lược và mua và giữ.');
panel(s,72,241,350,'Cùng phạm vi','So sánh trên cùng mã, cùng khoảng thời gian và cùng số vốn ban đầu.');
panel(s,465,241,350,'Cùng điều kiện','Tính phí giao dịch và trượt giá theo cấu hình của lần mô phỏng.');
panel(s,858,241,350,'Đọc nhiều chỉ số','Đặt lợi nhuận cạnh mức sụt giảm, đường vốn và lịch sử giao dịch.');
rect(s,72,519,1132,80,C.light);txt(s,'Mua và giữ là đối chứng để trả lời chiến lược có tạo khác biệt trong cùng giai đoạn hay không.',92,526,1090,65,17,C.ink,true);
notes(s,['Khi thuyết trình kết quả backtest, bắt đầu bằng phạm vi so sánh rồi giải thích cấu hình chi phí. Sau đó mới đọc lợi nhuận và drawdown cùng nhau.','Một kết quả tốt trong một giai đoạn không bảo đảm hiệu quả tương lai. Walk-forward mở rộng phép so sánh qua các cửa sổ thời gian để xem kết quả ổn định tới đâu.'],['frontend/src/pages/Backtesting.tsx.','docs/HE_THONG_TOAN_DIEN_VA_GIAI_TRINH_KHOA_LUAN.md, mục 11.5.']);
s=body(part(3),'AAPL: tỷ lệ đúng hướng từ 44,69% đến 52,53%','Kết quả trên tập kiểm tra theo thời gian của từng mô hình trong báo cáo khóa luận.');
table(s,[['Mô hình','MAE (USD)','Đúng hướng','Số điểm kiểm tra'],['Hồi quy tuyến tính','3,018','52,53%','375'],['ARIMA (5,1,0)','2,994','51,17%','383'],['LSTM','3,277','44,69%','320']],[353,220,246,313],72,235,64);
txt(s,'Số điểm kiểm tra khác nhau giữa ba mô hình. Để xếp hạng các mô hình, cần đánh giá trên đúng cùng tập phiên.',73,536,1110,80,19,C.ink,true);
source(s,'Nguồn số liệu: báo cáo khóa luận, Bảng 17. MAE là sai số tuyệt đối trung bình của giá dự báo.');notes(s,['MAE diễn tả độ lệch giá trung bình tính bằng USD. Đúng hướng trả lời một câu hỏi khác: mô hình dự báo đúng chiều biến động trong bao nhiêu phiên?','Trong bảng, ARIMA có MAE 2,994 USD và hồi quy tuyến tính có tỷ lệ đúng hướng 52,53%. Số phiên mỗi mô hình chấm được khác nhau, vì vậy em chỉ mô tả kết quả đã đo.'],[doc+', Bảng 17. Dùng kết quả lịch sử trong bảng.']);

s=body(part(3),'Sai số giá giữa các mô hình ở mức tương đương','Trên mẫu AAPL trong báo cáo, không có mô hình nào cho sai số phần trăm vượt trội rõ rệt.');
table(s,[['Mô hình','RMSE (USD)','MAPE','Số điểm'],['Hồi quy tuyến tính','4,282','1,088%','375'],['ARIMA (5,1,0)','4,265','1,091%','383'],['LSTM','4,607','1,139%','320']],[430,250,230,222],72,235,64);
rect(s,72,526,1132,79,C.light);txt(s,'Các mô hình được đánh giá trên số phiên khác nhau; kết quả không phải so sánh hoàn toàn cùng tập dữ liệu.',90,533,1090,65,16,C.ink,true);
notes(s,['RMSE của ARIMA thấp nhất trong ba hàng ở mức 4,265 USD, trong khi MAPE của hồi quy tuyến tính thấp nhất ở mức 1,088%. Thứ hạng phụ thuộc chỉ số.','Số điểm kiểm tra không bằng nhau. Vì vậy kết luận cần giữ đúng phạm vi của bảng và không gọi đây là phép so sánh đồng nhất trên từng phiên.'],[doc+', Bảng 17.']);
s=body(part(3),'Hai chiến lược ít sụt giảm hơn mua và giữ','Trên mẫu kiểm định, phần lớn mã có lợi nhuận chiến lược thấp hơn lợi nhuận mua và giữ.');
table(s,[['Kết quả ngoài mẫu','Giao cắt MA','RSI','Mua và giữ'],['Lợi nhuận¹','0,25%','0,38%','2,28%'],['Sụt giảm lớn nhất¹','−4,71%','−2,12%','−12,14%'],['Tỷ lệ mã vượt mua và giữ','9,8%','14,7%','—']],[449,235,183,265],72,238,66);
txt(s,'Chênh lệch lợi nhuận trung vị theo từng cửa sổ là −2,45 điểm phần trăm với MA và −0,56 điểm phần trăm với RSI.',73,523,1130,83,18.5,C.ink,true);
source(s,'¹ Tính trung bình các cửa sổ của từng mã rồi lấy trung vị trên 102 mã. Nguồn: kiểm định ngày 20/11/2026.');notes(s,['Con số âm ở dòng sụt giảm đo khoảng giảm từ đỉnh xuống đáy. Trị tuyệt đối nhỏ hơn cho thấy danh mục chịu mức giảm nhẹ hơn theo chỉ tiêu đang xét.','Chênh lệch theo cửa sổ được tính theo cặp rồi mới lấy trung vị. Vì vậy không lấy hiệu của hai số trung vị ở dòng lợi nhuận để suy ra chênh lệch này.'],[doc+', Bảng 21.',wf]);

s=body(part(3),'Kiểm thử bao phủ dữ liệu, mô hình và vận hành','Báo cáo đánh giá kết quả bằng số liệu, kiểm thử tự động và khả năng truy vết.');
const checks=[['Chất lượng dữ liệu','7 lớp kiểm tra','Theo dõi tính hợp lý, tính mới, toàn vẹn, nguồn và lỗi thang giá.'],['Kiểm thử tự động','1.782 kiểm thử, không thất bại','Báo cáo ghi nhận kết quả kiểm thử và các bất biến hạch toán trọng yếu.'],['Trợ lý AI','17 công cụ / 4 nhóm','Lưu tham số và kết quả gọi công cụ; có cơ chế dự phòng tất định.'],['Hiệu năng','Phần lớn thao tác dưới 1 giây khi cache có hiệu lực','Tác vụ nặng được tách khỏi yêu cầu tương tác.']];
checks.forEach(([head,value,detail],i)=>{const y=221+i*95;if(i>0)rect(s,72,y,1132,1,'#CFDADB');txt(s,head,72,y+9,260,68,17,C.navy,true);txt(s,value,342,y+9,390,68,17,C.teal,true);txt(s,detail,744,y+5,456,76,15.5,C.slate,false,'Kết quả kiểm chứng',{verticalAlignment:'middle'});});
txt(s,'Giới hạn vận hành được ghi nhận: kho đối tượng có thể chậm khi tác vụ nền đang ghi dữ liệu.',74,612,1120,34,14,C.rust,true);source(s,'Nguồn: báo cáo khóa luận, Chương 6, Bảng 24.');
notes(s,['Các con số kiểm thử và danh mục công cụ được chép theo báo cáo khóa luận, Bảng 24 và chương 6. Đây là kết quả của lần chạy được ghi trong báo cáo.','Hiệu năng phụ thuộc bộ nhớ đệm. Báo cáo cũng nêu tình huống kho đối tượng bận làm giảm tốc độ đọc. Em trình bày rõ giới hạn này thay vì khái quát mọi thao tác đều dưới một giây.','Nếu Hội đồng hỏi số lượng kiểm thử hiện tại, em cần phân biệt số liệu trong bản báo cáo với trạng thái chạy mới nhất của repository.'],[doc+', chương 6 mục 6.1, 6.5–6.8 và Bảng 24.']);

s=body(part(3),'Tối ưu giúp giảm đáng kể thời gian chạy','Đọc dữ liệu có cache nhanh hơn; walk-forward chuyển từ vòng lặp Python sang tính toán theo mảng.');
const perf=[['Walk-forward một mã','96 giây → khoảng 2 giây','Đo trên cùng cấu hình thực nghiệm.'],['Walk-forward đa mã','102 mã · 3.722 cửa sổ · khoảng 2 phút','Chạy tổng hợp nhiều cửa sổ liên tiếp.'],['Đọc dữ liệu đã cache','Dưới 0,1 giây','Thời gian phản hồi khi cache dữ liệu đã có hiệu lực.']];
perf.forEach(([h,v,d],i)=>{const y=224+i*112;rect(s,72,y,1132,94,i%2?C.light:'#EFF3EE');txt(s,h,91,y+6,310,80,16.5,C.navy,true);txt(s,v,414,y+6,388,80,18,C.teal,true);txt(s,d,822,y+7,355,78,14.5,C.slate);});
notes(s,['Các số thời gian được ghi trong báo cáo kỹ thuật. Mức giảm ở một mã là từ khoảng 96 giây xuống khoảng 2 giây sau khi tối ưu walk-forward.','Đọc dưới 0,1 giây chỉ áp dụng khi cache đã có dữ liệu. Thời gian thực tế còn phụ thuộc tình trạng MinIO và tác vụ nền.'],[doc+', chương 6, mục hiệu năng.','backend/app/backtesting/walk_forward.py và backend/app/lakehouse/silver.py.']);
s=body(part(4),'Giới hạn nghiên cứu được xác định rõ','Các kết quả thực nghiệm cho thấy phạm vi cần tiếp tục kiểm chứng trước khi mở rộng ứng dụng.');
const limits=[['Dự báo giá','Ba mô hình có số điểm kiểm tra khác nhau; cần đánh giá lại trên cùng tập phiên.'],['Chiến lược','Hai quy tắc mô phỏng chưa vượt mua-và-giữ trên phần lớn các mã.'],['Thực thi','Backtest là mô phỏng lịch sử, chưa tính đầy đủ thanh khoản và tác động thị trường.'],['Trợ lý AI','Prototype chưa có xác thực người dùng trên API, phù hợp trình diễn local.']];
limits.forEach(([h,d],i)=>{const y=220+i*92;rect(s,72,y,1132,77,i%2?C.light:'#EFF3EE');txt(s,h,90,y+5,245,65,17,C.navy,true);txt(s,d,352,y+5,825,65,15.5,C.slate);});
notes(s,['Giới hạn được rút ra từ kết quả và mô tả vận hành trong báo cáo. Đặc biệt, đa số mã có lợi nhuận mua-và-giữ cao hơn chiến lược, dù drawdown của chiến lược nhỏ hơn trong thống kê đang báo cáo.','Agent phục vụ truy vấn phân tích. Tài liệu dự án ghi nhận chưa có login trên API, vì vậy đây là prototype local chứ chưa phải hệ thống production.'],[doc+', chương 6 và phần Kết luận.','docs/ai_agent.md.']);

s=body(part(4),'Đóng góp và hướng phát triển','Nền tảng cho phép truy ngược từ một kết quả phân tích tới nguồn dữ liệu và cách đo.');
panel(s,72,246,535,'Đóng góp của khóa luận','Kết nối kho dữ liệu ba tầng với dự báo, mô phỏng chiến lược và trợ lý AI. Đối chiếu ngoài mẫu cho thấy mức đánh đổi giữa lợi nhuận và sụt giảm.');
panel(s,670,246,534,'Bước kiểm chứng tiếp theo','Chấm cả ba mô hình trên cùng tập phiên. Mở rộng kiểm định chiến lược ra danh mục lớn hơn và chọn tham số chỉ trong đoạn tham chiếu.');
rect(s,72,536,1132,71,C.light);txt(s,'Phạm vi hiện tại là nghiên cứu trên dữ liệu lịch sử với danh mục mô phỏng chỉ mua và nắm giữ vị thế.',89,541,1096,60,16,C.ink);
notes(s,['Kết quả quan trọng nhất đối với em là khả năng truy lại một con số. Em có thể lần từ giao diện về phép đo, cửa sổ thời gian và dữ liệu giá tương ứng.','Mẫu 102 mã và hai chiến lược còn giới hạn. Bước tiếp theo em ưu tiên là thống nhất tập phiên đánh giá mô hình, sau đó mở rộng mẫu kiểm định và lựa chọn tham số trong quá khứ.'],[doc+', phần Kết luận và hướng phát triển.']);
s=p.slides.add();s.background.fill=C.navy;rect(s,0,0,18,720,C.gold);txt(s,'PHẦN V. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN',76,93,1150,44,14,C.gold,true);txt(s,'Em xin trân trọng\ncảm ơn Hội đồng',71,210,1160,187,45,C.white,true,'Title');txt(s,'Em xin lắng nghe câu hỏi và ý kiến góp ý của quý thầy cô.',76,433,1100,70,23,C.mint);txt(s,'Phan Hoàng An   /   22110095',76,615,1100,46,17,C.white,true);
notes(s,['Em xin kết thúc phần trình bày tại đây. Em cảm ơn thầy Trần Quang Khải đã hướng dẫn em thực hiện khóa luận và cảm ơn Hội đồng đã lắng nghe.'],[]);
await fs.mkdir(tmp+'/validated',{recursive:true});
await (await PresentationFile.exportPptx(p)).save(tmp+'/draft.pptx');
for(const [i,slide] of p.slides.items.entries()){const png=await p.export({slide,format:'png',scale:1});await fs.writeFile(tmp+'/slide-'+String(i+1).padStart(2,'0')+'.png',new Uint8Array(await png.arrayBuffer()));}
const final=tmp+'/validated/Bao_ve_KLTN_Phan_Hoang_An_Bao_ve_day_du_luong_nghiep_vu.pptx';
await finalizePresentation({workspaceDir:tmp,candidatePath:tmp+'/draft.pptx',finalPath:final,pythonExecutable:rt+'/python/python.exe',integrityValidatorPath:base+'/container_tools/inspect_presentation_package_integrity.py',layoutValidatorPath:base+'/container_tools/inspect_presentation_layout_geometry.py',layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--require-native-table-slide','32','--require-native-table-slide','34'],fontPolicy,requiredNativeTableOwnerSlides:[32,34],verifyArtifactToolImport:true,receiptPath:tmp+'/receipt-business-flow-final.json'});
await fs.copyFile(final,root+'/powerpoint/Bao_ve_KLTN_Phan_Hoang_An_Bao_ve_day_du_luong_nghiep_vu.pptx');
console.log(final);








