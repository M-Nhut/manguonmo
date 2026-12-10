import io
import json
import random
import re
import urllib.error
import urllib.parse
import urllib.request
from copy import deepcopy
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from app.utils import CURRICULUM_TIN11, SYSTEM_QUESTION_BANK

# ==============================================================================
# DIFFICULTY LEVELS & EXAM PRESETS (CHUẨN MA TRẬN BỘ GD&ĐT — GDPT 2018 / 2025)
# ==============================================================================
DIFFICULTY_LEVELS = [
    {'code': 'NB', 'label': 'Nhận biết', 'short': 'NB'},
    {'code': 'TH', 'label': 'Thông hiểu', 'short': 'TH'},
    {'code': 'VD', 'label': 'Vận dụng', 'short': 'VD'},
    {'code': 'VDC', 'label': 'Vận dụng cao', 'short': 'VDC'},
]

DIFFICULTY_PRESETS = [
    {'id': 'standard', 'label': 'Chuẩn BGD (40% NB • 30% TH • 20% VD • 10% VDC)', 'NB': 40, 'TH': 30, 'VD': 20, 'VDC': 10},
    {'id': 'basic', 'label': 'Cơ bản / Đại trà (50% NB • 30% TH • 15% VD • 5% VDC)', 'NB': 50, 'TH': 30, 'VD': 15, 'VDC': 5},
    {'id': 'advanced', 'label': 'Phân hóa / Nâng cao (20% NB • 30% TH • 30% VD • 20% VDC)', 'NB': 20, 'TH': 30, 'VD': 30, 'VDC': 20},
    {'id': 'easy_only', 'label': 'Ôn tập nền tảng (60% NB • 40% TH)', 'NB': 60, 'TH': 40, 'VD': 0, 'VDC': 0},
]

EXAM_TYPES = [
    {
        'id': 'tx_15p',
        'label': 'Kiểm tra thường xuyên (15 phút)',
        'header_title': 'ĐỀ KIỂM TRA THƯỜNG XUYÊN',
        'duration': 15,
        'part1_count': 10,
        'part1_pts': 0.5,
        'part2_count': 2,
        'part2_pts': 1.5,
        'part3_count': 1,
        'part3_pts': 2.0,
        'topics': [1, 2],
    },
    {
        'id': 'gk1',
        'label': 'Kiểm tra Giữa học kỳ I (45 phút)',
        'header_title': 'ĐỀ KIỂM TRA GIỮA HỌC KỲ I',
        'duration': 45,
        'part1_count': 12,
        'part1_pts': 0.25,
        'part2_count': 4,
        'part2_pts': 1.0,
        'part3_count': 2,
        'part3_pts': 1.5,
        'topics': [1, 2, 3],
    },
    {
        'id': 'ck1',
        'label': 'Kiểm tra Cuối học kỳ I (45 phút)',
        'header_title': 'ĐỀ KIỂM TRA CUỐI HỌC KỲ I',
        'duration': 45,
        'part1_count': 12,
        'part1_pts': 0.25,
        'part2_count': 4,
        'part2_pts': 1.0,
        'part3_count': 2,
        'part3_pts': 1.5,
        'topics': [1, 2, 3, 4],
    },
    {
        'id': 'gk2',
        'label': 'Kiểm tra Giữa học kỳ II (45 phút)',
        'header_title': 'ĐỀ KIỂM TRA GIỮA HỌC KỲ II',
        'duration': 45,
        'part1_count': 12,
        'part1_pts': 0.25,
        'part2_count': 4,
        'part2_pts': 1.0,
        'part3_count': 2,
        'part3_pts': 1.5,
        'topics': [4, 5, 6],
    },
    {
        'id': 'ck2',
        'label': 'Kiểm tra Cuối học kỳ II (45 phút)',
        'header_title': 'ĐỀ KIỂM TRA CUỐI HỌC KỲ II',
        'duration': 45,
        'part1_count': 16,
        'part1_pts': 0.25,
        'part2_count': 4,
        'part2_pts': 1.0,
        'part3_count': 1,
        'part3_pts': 2.0,
        'topics': [4, 5, 6, 7],
    },
    {
        'id': 'bgd_2025',
        'label': 'Đề chuẩn cấu trúc BGD 2025 (24 TN + 4 Đ/S, 50 phút)',
        'header_title': 'ĐỀ KIỂM TRA ĐỊNH KỲ (CHUẨN CẤU TRÚC 2025)',
        'duration': 50,
        'part1_count': 24,
        'part1_pts': 0.25,
        'part2_count': 4,
        'part2_pts': 1.0,
        'part3_count': 0,
        'part3_pts': 0.0,
        'topics': [1, 2, 3, 4, 5, 6, 7],
    },
]

# Mapping from legacy topic code ('A','C','F','E') to SGK (topic_num, lesson_num, level)
_LEGACY_MCQ_LESSON_MAP = {
    'a1': (1, 1, 'NB'), 'a2': (1, 3, 'NB'), 'a3': (1, 4, 'NB'), 'a4': (1, 4, 'NB'),
    'a5': (1, 4, 'TH'), 'a6': (1, 3, 'NB'), 'a7': (1, 5, 'TH'), 'a8': (1, 1, 'NB'),
    'c1': (2, 6, 'NB'), 'c2': (2, 7, 'TH'), 'c3': (2, 7, 'NB'), 'c4': (3, 9, 'TH'),
    'c5': (2, 6, 'TH'), 'c6': (3, 9, 'NB'), 'c7': (3, 9, 'NB'), 'c8': (2, 6, 'TH'),
    'f1': (4, 14, 'VD'), 'f2': (4, 13, 'NB'), 'f3': (4, 13, 'NB'), 'f4': (4, 13, 'TH'),
    'f5': (4, 14, 'TH'), 'f6': (4, 14, 'NB'), 'f7': (4, 14, 'VD'), 'f8': (4, 12, 'NB'),
    'e1': (7, 27, 'TH'), 'e2': (7, 25, 'NB'), 'e3': (7, 25, 'NB'), 'e4': (7, 25, 'NB'),
    'e5': (7, 27, 'TH'), 'e6': (7, 29, 'NB'), 'e7': (7, 30, 'NB'), 'e8': (7, 25, 'NB'),
}

# Enriched MCQ pool spanning ALL 7 Topics, 31 Lessons & ALL 4 Levels (NB, TH, VD, VDC)
_EXTRA_MCQ_RAW = [
    # Topic 1 (NB, TH, VD, VDC)
    ('x1_2a', 1, 2, 'TH', 'Trong hệ điều hành Windows, tiện ích nào giúp kiểm tra các tiến trình đang chạy và mức sử dụng CPU/RAM?',
     'Task Manager', 'Paint', 'Notepad', 'Calculator', 'A'),
    ('x1_2b', 1, 2, 'NB', 'Thao tác nào giúp quản lí tệp và thư mục khoa học trên máy tính cá nhân?',
     'Tổ chức thư mục theo cấu trúc cây phân cấp', 'Lưu toàn bộ tệp ngoài màn hình Desktop',
     'Đặt tên tệp bằng ký tự đặc biệt bất kỳ', 'Không bao giờ đặt tên thư mục', 'A'),
    ('x1_4a', 1, 4, 'TH', 'Cổng logic AND cho kết quả đầu ra bằng 1 khi nào?',
     'Khi tất cả các đầu vào đều bằng 1', 'Khi có ít nhất một đầu vào bằng 1',
     'Khi tất cả các đầu vào đều bằng 0', 'Khi hai đầu vào khác nhau', 'A'),
    ('x1_4b', 1, 4, 'TH', 'Cổng logic NOT thực hiện phép toán nào trên tín hiệu nhị phân đầu vào?',
     'Đảo giá trị (0 thành 1 và 1 thành 0)', 'Cộng hai bit nhị phân',
     'Nhân hai bit nhị phân', 'Giữ nguyên mọi tín hiệu', 'A'),
    ('x1_4c', 1, 4, 'VD', 'Cho mạch logic có hai đầu vào A = 1, B = 0 đi qua cổng OR rồi qua cổng NOT. Kết quả đầu ra cuối cùng là bao nhiêu?',
     '0', '1', '10', 'Không xác định', 'A'),
    ('x1_4d', 1, 4, 'VDC', 'Để thực hiện phép cộng nhị phân hai bit (Half-Adder) tạo ra bit Tổng (S) và bit Nhớ (C), mạch số sử dụng kết hợp cặp cổng logic nào?',
     'Cổng XOR cho bit Tổng (S) và cổng AND cho bit Nhớ (C)',
     'Cổng OR cho bit Tổng (S) và cổng NOT cho bit Nhớ (C)',
     'Hai cổng NOT mắc nối tiếp',
     'Chỉ dùng một cổng OR duy nhất', 'A'),
    ('x1_5a', 1, 5, 'NB', 'Kết nối không dây tầm ngắn thường dùng để ghép nối tai nghe, chuột với máy tính là gì?',
     'Bluetooth', 'Cổng VGA', 'Cổng PS/2', 'Cáp đồng trục', 'A'),
    ('x1_5b', 1, 5, 'VD', 'Một máy tính xách tay chỉ có cổng USB-C cần kết nối tới máy chiếu hội trường chỉ hỗ trợ cổng HDMI. Giải pháp kỹ thuật phù hợp nhất là gì?',
     'Sử dụng cáp hoặc bộ chuyển đổi (Adapter) USB-C sang HDMI',
     'Cắm trực tiếp cáp HDMI vào cổng tai nghe 3.5mm',
     'Cài lại hệ điều hành Linux',
     'Tăng độ sáng màn hình máy tính lên 100%', 'A'),

    # Topic 2 (NB, TH, VD, VDC)
    ('x2_8a', 2, 8, 'TH', 'Trong Gmail, tính năng nào cho phép tự động gắn nhãn hoặc chuyển thư đến đúng thư mục theo tiêu chí?',
     'Bộ lọc (Filter)', 'Chữ ký số', 'Thùng rác', 'Gửi ẩn danh', 'A'),
    ('x2_8b', 2, 8, 'NB', 'Khi gửi thư điện tử cho nhiều người nhưng muốn ẩn danh sách địa chỉ người nhận với nhau, ta dùng trường nào?',
     'Bcc', 'To', 'Cc', 'Subject', 'A'),
    ('x2_7a', 2, 7, 'TH', 'Toán tử nào trên máy tìm kiếm giúp loại trừ kết quả có chứa một từ không mong muốn?',
     'Dấu trừ (-) đặt sát trước từ khóa', 'Dấu cộng (+)', 'Dấu chấm hỏi (?)', 'Dấu phần trăm (%)', 'A'),
    ('x2_7b', 2, 7, 'VD', 'Để tìm đúng tài liệu định dạng PDF chứa nguyên văn cụm từ "cơ sở dữ liệu quan hệ" trên tên miền giáo dục .edu.vn, cú pháp nào đúng nhất?',
     '"cơ sở dữ liệu quan hệ" filetype:pdf site:edu.vn',
     'cơ sở dữ liệu quan hệ +pdf +edu',
     'search("cơ sở dữ liệu quan hệ", pdf)',
     'SELECT pdf FROM edu.vn', 'A'),
    ('x2_6a', 2, 6, 'VDC', 'Một trưởng nhóm muốn 4 bạn thành viên cùng chỉnh sửa tệp báo cáo trên Google Drive nhưng giáo viên phản biện chỉ được góp ý mà không làm thay đổi nội dung gốc. Cách phân quyền tối ưu là gì?',
     'Cấp quyền Người chỉnh sửa (Editor) cho 4 thành viên nhóm và quyền Người nhận xét (Commenter) cho giáo viên',
     'Bật công khai quyền Chỉnh sửa cho bất kỳ ai có đường liên kết',
     'Cấp quyền Người xem (Viewer) cho tất cả mọi người kể cả nhóm',
     'Gửi tệp qua nhiều email riêng lẻ không dùng đám mây', 'A'),

    # Topic 3 (NB, TH, VD, VDC)
    ('x3_9a', 3, 9, 'TH', 'Khi sử dụng mạng xã hội, hành vi nào sau đây thể hiện ứng xử văn minh và tuân thủ pháp luật?',
     'Kiểm chứng nguồn tin trước khi chia sẻ và tôn trọng bản quyền tác giả',
     'Đăng tải thông tin cá nhân của người khác khi chưa được đồng ý',
     'Bình luận công kích, xúc phạm danh dự người khác',
     'Chia sẻ đường link lạ chưa rõ nguồn gốc cho bạn bè', 'A'),
    ('x3_9b', 3, 9, 'NB', 'Mật khẩu mạnh giúp tăng cường bảo mật tài khoản cần có đặc điểm nào sau đây?',
     'Đủ dài, kết hợp chữ hoa, chữ thường, chữ số và ký tự đặc biệt',
     'Chỉ gồm 6 chữ số liên tiếp 123456',
     'Trùng khớp với tên đăng nhập',
     'Là ngày tháng năm sinh của chủ tài khoản', 'A'),
    ('x3_9c', 3, 9, 'VD', 'Khi nhận được cuộc gọi mạo danh cơ quan chức năng yêu cầu cài đặt ứng dụng từ file .apk ngoài kho chính thức để "xác minh định danh", em cần xử lý thế nào?',
     'Tuyệt đối không cài tệp .apk lạ, ngắt cuộc gọi và kiểm tra trực tiếp qua kênh chính thống',
     'Cài ngay ứng dụng và cấp toàn bộ quyền truy cập tin nhắn OTP',
     'Gửi ảnh căn cước công dân và mật khẩu ngân hàng để xác nhận',
     'Chuyển tiếp tệp .apk đó cho cả lớp cùng cài', 'A'),

    # Topic 4 (NB, TH, VD, VDC)
    ('x4_10a', 4, 10, 'NB', 'Hoạt động cập nhật dữ liệu trong bài toán quản lí bao gồm những thao tác cơ bản nào?',
     'Thêm mới, chỉnh sửa và xóa bản ghi', 'Chỉ đọc dữ liệu từ tệp văn bản',
     'Tắt nguồn máy chủ định kỳ', 'Thay đổi màu nền màn hình', 'A'),
    ('x4_11a', 4, 11, 'TH', 'Tính chất nào của Cơ sở dữ liệu đảm bảo mọi thay đổi dữ liệu đều nhất quán và hạn chế lặp lại thừa?',
     'Tính không dư thừa và tính toàn vẹn', 'Tính ngẫu nhiên', 'Tính khả biến tạm thời', 'Tính độc quyền phần cứng', 'A'),
    ('x4_12a', 4, 12, 'NB', 'Một Hệ cơ sở dữ liệu hoàn chỉnh gồm ba thành phần chính nào?',
     'CSDL, Hệ quản trị CSDL (DBMS) và Phần mềm ứng dụng CSDL',
     'Bàn phím, chuột và màn hình',
     'Trình duyệt web, mạng Wi-Fi và máy in',
     'Hệ điều hành, bộ gõ tiếng Việt và phần mềm diệt virus', 'A'),
    ('x4_14a', 4, 14, 'VDC', 'Cho bảng DIEM(ma_hs, ma_lop, diem_tin). Câu lệnh SQL nào liệt kê các lớp có điểm trung bình môn Tin từ 8.0 trở lên?',
     'SELECT ma_lop, AVG(diem_tin) FROM DIEM GROUP BY ma_lop HAVING AVG(diem_tin) >= 8.0;',
     'SELECT ma_lop FROM DIEM WHERE AVG(diem_tin) >= 8.0;',
     'UPDATE DIEM SET ma_lop >= 8.0;',
     'DELETE FROM DIEM HAVING diem_tin < 8.0;', 'A'),
    ('x4_15a', 4, 15, 'TH', 'Biện pháp nào giúp phục hồi dữ liệu nhanh chóng khi ổ cứng máy chủ CSDL gặp sự cố hỏng hóc?',
     'Sao lưu dự phòng (Backup) định kỳ sang thiết bị/đám mây khác',
     'Tắt tường lửa mạng',
     'Cấp quyền quản trị cho toàn bộ người dùng',
     'Xóa toàn bộ nhật ký hệ thống (Log)', 'A'),
    ('x4_15b', 4, 15, 'NB', 'Trong bảo mật hệ CSDL, việc quy định tài khoản nào được phép SELECT, INSERT hay DELETE gọi là gì?',
     'Phân quyền truy cập', 'Chống phân mảnh', 'Nén dữ liệu', 'Chuẩn hóa font chữ', 'A'),

    # Topic 5 (NB, TH, VD)
    ('x5_16a', 5, 16, 'NB', 'Nhiệm vụ trọng tâm của Nhà quản trị cơ sở dữ liệu (DBA) trong doanh nghiệp là gì?',
     'Cài đặt, giám sát hiệu năng, đảm bảo an toàn bảo mật và sao lưu phục hồi CSDL',
     'Thiết kế áp phích quảng cáo bằng GIMP',
     'Lắp ráp bàn ghế văn phòng',
     'Chụp ảnh sản phẩm thương mại', 'A'),
    ('x5_16b', 5, 16, 'TH', 'Kỹ năng chuyên môn cốt lõi nào không thể thiếu đối với nghề Quản trị cơ sở dữ liệu?',
     'Thành thạo ngôn ngữ SQL, mô hình dữ liệu quan hệ và an toàn thông tin',
     'Chỉ cần biết soạn thảo văn bản cơ bản',
     'Chỉ cần biết chỉnh sửa hiệu ứng video',
     'Không cần hiểu biết về cấu trúc bảng và khóa', 'A'),
    ('x5_16c', 5, 16, 'VD', 'Khi hệ thống CSDL trường học bị chậm nghiêm trọng vào giờ cao điểm tra cứu điểm thi, DBA nên ưu tiên giải pháp tối ưu nào?',
     'Phân tích câu truy vấn chậm và bổ sung chỉ mục (Index) hợp lý cho các cột lọc/kết nối',
     'Xóa toàn bộ dữ liệu điểm của các học kỳ trước',
     'Đổi màu nền giao diện trang web',
     'Tắt toàn bộ mật khẩu tài khoản để đăng nhập nhanh hơn', 'A'),

    # Topic 6 (NB, TH, VD, VDC)
    ('x6_17a', 6, 17, 'NB', 'HeidiSQL là công cụ phần mềm đóng vai trò gì trong thực hành Tin học 11?',
     'Phần mềm khách (Client) giao diện trực quan để kết nối và quản trị MySQL/MariaDB',
     'Phần mềm biên tập phim hoạt hình',
     'Hệ điều hành dành cho điện thoại',
     'Trình duyệt tìm kiếm hình ảnh', 'A'),
    ('x6_18a', 6, 18, 'TH', 'Trong CSDL Quản lí âm nhạc (mymusic), trường idCasi trong bảng ban_thu_am đóng vai trò là gì?',
     'Khóa ngoài (Foreign Key) tham chiếu tới khóa chính của bảng ca_si',
     'Tên cơ sở dữ liệu', 'Kiểu dữ liệu ngày tháng', 'Bản sao lưu .sql', 'A'),
    ('x6_19a', 6, 19, 'NB', 'Khi tạo bảng trong MySQL/MariaDB, thuộc tính AUTO_INCREMENT dùng cho mục đích nào?',
     'Tự động tăng giá trị số nguyên cho cột khóa chính khi thêm bản ghi mới',
     'Tự động xóa bảng sau 1 ngày',
     'Tự động đổi màu chữ bảng',
     'Cho phép khóa chính nhận giá trị NULL', 'A'),
    ('x6_20a', 6, 20, 'TH', 'Ràng buộc khóa ngoại (FOREIGN KEY) ngăn chặn thao tác sai nào sau đây?',
     'Nhập mã khóa ngoại không tồn tại trong bảng cha tham chiếu',
     'Sắp xếp bảng theo thứ tự bảng chữ cái',
     'Đếm số dòng dữ liệu trong bảng',
     'Xuất dữ liệu ra tệp văn bản', 'A'),
    ('x6_21a', 6, 21, 'NB', 'Câu lệnh SQL nào dùng để xóa các bản ghi thỏa mãn điều kiện trong bảng?',
     'DELETE FROM <tên_bảng> WHERE <điều_kiện>;',
     'DROP TABLE <tên_bảng>;',
     'SELECT * FROM <tên_bảng>;',
     'ALTER TABLE <tên_bảng>;', 'A'),
    ('x6_22a', 6, 22, 'TH', 'Khi nhập dữ liệu cho hai bảng có liên kết khóa ngoại (bảng Cha và bảng Con), ta phải thực hiện theo thứ tự nào?',
     'Nhập dữ liệu cho bảng Cha (chứa khóa chính) trước, rồi mới nhập bảng Con (chứa khóa ngoại)',
     'Nhập bảng Con trước, bảng Cha sau',
     'Xóa bảng Cha trước khi nhập bảng Con',
     'Thứ tự nào cũng được, không ảnh hưởng ràng buộc', 'A'),
    ('x6_23a', 6, 23, 'VD', 'Để truy xuất tên bản nhạc cùng tên nhạc sĩ sáng tác từ 2 bảng ban_nhac và nhac_si có chung idNhacsi, ta dùng mệnh đề nào?',
     'INNER JOIN nhac_si ON ban_nhac.idNhacsi = nhac_si.idNhacsi',
     'ORDER BY ban_nhac.idNhacsi',
     'DELETE nhac_si WHERE idNhacsi = 1',
     'CREATE INDEX ON ban_nhac', 'A'),
    ('x6_23b', 6, 23, 'VDC', 'Cho 3 bảng: nhac_si(idNhacsi, tenNhacsi), ban_nhac(idBannhac, tenBannhac, idNhacsi), ban_thu_am(idBanthuam, idBannhac, idCasi). Để lấy tên bản nhạc của nhạc sĩ "Văn Cao" đã có bản thu âm, ta cần nối tối thiểu mấy bảng?',
     '3 bảng (ban_thu_am INNER JOIN ban_nhac INNER JOIN nhac_si) kèm WHERE tenNhacsi = "Văn Cao"',
     'Chỉ cần truy vấn duy nhất bảng ban_thu_am',
     'Chỉ cần 1 bảng nhac_si không cần JOIN',
     'Không thể truy vấn bằng SQL chuẩn', 'A'),
    ('x6_24a', 6, 24, 'NB', 'Khi sao lưu CSDL bằng công cụ Export trong HeidiSQL, tệp kịch bản xuất ra thường có phần mở rộng là gì?',
     '.sql', '.mp4', '.xcf', '.pptx', 'A'),

    # Topic 7 (NB, TH, VD, VDC)
    ('x7_26a', 7, 26, 'NB', 'Trong GIMP, công cụ Fuzzy Select (Cây đũa thần) dùng để tạo vùng chọn theo tiêu chí nào?',
     'Các điểm ảnh liền kề có màu sắc tương đồng nhau',
     'Vẽ đường tròn hoàn hảo',
     'Cắt bỏ âm thanh trong video',
     'Tạo bảng cơ sở dữ liệu', 'A'),
    ('x7_26b', 7, 26, 'TH', 'Để tăng độ rực rỡ màu sắc cho bức ảnh trong GIMP, ta điều chỉnh thông số nào trong hộp thoại Hue-Saturation?',
     'Saturation (Độ bão hòa)', 'Opacity', 'Font Size', 'Frame Rate', 'A'),
    ('x7_27a', 7, 27, 'VD', 'Khi tách chủ thể khỏi nền trong GIMP để ghép lên phông nền lớp học mới, nếu nhấn Delete mà nền vẫn tô màu trắng thay vì trong suốt, nguyên nhân thường do đâu?',
     'Lớp ảnh chưa được thêm kênh Alpha (Add Alpha Channel)',
     'Chưa đổi tên tệp sang .mp4',
     'Độ phân giải màn hình quá thấp',
     'Chưa cài phần mềm quản trị CSDL', 'A'),
    ('x7_28a', 7, 28, 'TH', 'Trong GIMP, để tạo ảnh động dạng .gif, mỗi khung hình (frame) chuyển động được đặt ở đâu?',
     'Trên từng lớp ảnh (Layer) riêng biệt theo thứ tự từ dưới lên trên',
     'Trong tệp văn bản .docx',
     'Trên thanh địa chỉ trình duyệt',
     'Trong bảng khóa chính SQL', 'A'),
    ('x7_30a', 7, 30, 'VDC', 'Khi biên tập video giới thiệu trường học, nhạc nền quá to lấn át giọng thuyết minh ở đoạn 0:15–0:45. Cách xử lý chuyên nghiệp nhất trên thanh Timeline là gì?',
     'Tách đoạn âm thanh nhạc nền theo mốc 0:15–0:45 và giảm âm lượng (Audio Ducking) hoặc chèn Keyframe âm lượng riêng cho track nhạc nền',
     'Xóa hoàn toàn toàn bộ phần hình ảnh của đoạn 0:15–0:45',
     'Xuất video ở định dạng ảnh tĩnh .jpg',
     'Tăng tốc độ phát video lên 400%', 'A'),
    ('x7_31a', 7, 31, 'TH', 'Bước đầu tiên quan trọng khi thực hiện dự án làm phim hoạt hình ngắn là gì?',
     'Xây dựng ý tưởng, viết kịch bản phân cảnh và chuẩn bị tư liệu nhân vật – bối cảnh',
     'Xuất thẳng tệp .mp4 khi chưa có ảnh',
     'Xóa toàn bộ lớp âm thanh nền',
     'Tắt phần mềm biên tập video', 'A'),
]

# Part II True/False topic/lesson/level tags
_TF_LESSON_MAP = {
    'tf_common_1': (1, 3, 'TH'),
    'tf_common_2': (2, 6, 'TH'),
    'tf_common_3': (4, 11, 'NB'),
    'tf_common_4': (3, 9, 'TH'),
    'tf_cs_1': (1, 4, 'VD'),
    'tf_cs_2': (4, 14, 'VD'),
    'tf_cs_3': (6, 23, 'VDC'),
    'tf_ict_1': (6, 18, 'TH'),
    'tf_ict_2': (7, 27, 'VD'),
    'tf_ict_3': (7, 30, 'VDC'),
}

# Part III: Essay / Short-Answer Questions covering Topics 1..7 & NB/TH/VD/VDC
ESSAY_BANK = [
    {
        'id': 'es_1', 'topic_num': 1, 'lesson_num': 3, 'level': 'TH',
        'content': 'Phân biệt Phần mềm nguồn mở và Phần mềm thương mại. Nêu 02 ví dụ phần mềm nguồn mở thông dụng trong học tập và cho biết lợi ích khi nhà trường sử dụng phần mềm nguồn mở.',
        'answer_guide': 'Phần mềm nguồn mở công khai mã nguồn, cho phép xem/sửa/phân phối theo giấy phép (GPL, MIT); phần mềm thương mại đóng mã nguồn, thu phí bản quyền. Ví dụ: Ubuntu Linux, LibreOffice, GIMP. Lợi ích: tiết kiệm chi phí bản quyền, minh bạch, dễ tùy biến học tập.'
    },
    {
        'id': 'es_2', 'topic_num': 1, 'lesson_num': 4, 'level': 'VD',
        'content': 'Trình bày vai trò của CPU, RAM và ổ cứng SSD trong máy tính. Giải thích vì sao khi mất điện đột ngột, tài liệu đang soạn chưa lưu sẽ bị mất nhưng hệ điều hành vẫn còn nguyên khi khởi động lại.',
        'answer_guide': 'CPU xử lý lệnh và tính toán; RAM lưu dữ liệu/chương trình đang chạy (khả biến — mất dữ liệu khi tắt điện); SSD lưu trữ lâu dài (bất khả biến — giữ nguyên hệ điều hành và tệp đã lưu).'
    },
    {
        'id': 'es_3', 'topic_num': 2, 'lesson_num': 6, 'level': 'TH',
        'content': 'Nêu sự khác nhau giữa 3 mức phân quyền chia sẻ trên dịch vụ lưu trữ đám mây (Người xem, Người nhận xét, Người chỉnh sửa). Khi chia sẻ bài tập nhóm cần chỉnh sửa chung, em nên chọn quyền nào?',
        'answer_guide': 'Người xem (Viewer) chỉ đọc/tải; Người nhận xét (Commenter) được góp ý nhưng không sửa trực tiếp; Người chỉnh sửa (Editor) có toàn quyền sửa/thêm/xóa nội dung. Bài tập nhóm làm chung cần chọn quyền Người chỉnh sửa cho thành viên nhóm.'
    },
    {
        'id': 'es_4', 'topic_num': 3, 'lesson_num': 9, 'level': 'VD',
        'content': 'Một học sinh nhận được tin nhắn từ tài khoản lạ thông báo trúng học bổng và yêu cầu bấm vào liên kết để nhập mật khẩu email cùng mã OTP. Hãy nhận diện nguy cơ an toàn thông tin trên và nêu 03 biện pháp phòng tránh.',
        'answer_guide': 'Đây là tấn công giả mạo (Phishing). 3 biện pháp: (1) Tuyệt đối không bấm link lạ, không cung cấp mật khẩu/OTP; (2) Kiểm tra tên miền chính thức và xác minh qua nhà trường; (3) Đặt mật khẩu mạnh và bật xác thực hai yếu tố (2FA).'
    },
    {
        'id': 'es_5', 'topic_num': 4, 'lesson_num': 13, 'level': 'TH',
        'content': 'Cho lược đồ CSDL Quản lí học sinh gồm 2 bảng: LOP(ma_lop, ten_lop, gvcn) và HOC_SINH(ma_hs, ho_ten, ngay_sinh, ma_lop, diem_tb). Hãy xác định Khóa chính của từng bảng, Khóa ngoại và giải thích vai trò của liên kết giữa 2 bảng.',
        'answer_guide': 'Khóa chính bảng LOP: ma_lop; Khóa chính bảng HOC_SINH: ma_hs; Khóa ngoại bảng HOC_SINH: ma_lop tham chiếu tới LOP(ma_lop). Vai trò: đảm bảo toàn vẹn tham chiếu (mỗi học sinh thuộc một lớp hợp lệ) và tránh dư thừa dữ liệu.'
    },
    {
        'id': 'es_6', 'topic_num': 4, 'lesson_num': 14, 'level': 'VDC',
        'content': 'Cho bảng HOC_SINH(ma_hs, ho_ten, lop, diem_tin). Viết câu lệnh SQL thực hiện các yêu cầu sau:\n   a) Lấy danh sách ho_ten, diem_tin của các học sinh lớp "11A1" có diem_tin >= 8.0, sắp xếp theo diem_tin giảm dần.\n   b) Cập nhật diem_tin thành 9.0 cho học sinh có ma_hs = "HS05".',
        'answer_guide': 'a) SELECT ho_ten, diem_tin FROM HOC_SINH WHERE lop = \'11A1\' AND diem_tin >= 8.0 ORDER BY diem_tin DESC;\nb) UPDATE HOC_SINH SET diem_tin = 9.0 WHERE ma_hs = \'HS05\';'
    },
    {
        'id': 'es_7', 'topic_num': 5, 'lesson_num': 16, 'level': 'NB',
        'content': 'Trình bày 03 nhiệm vụ chính của Nhà quản trị cơ sở dữ liệu (DBA) và cho biết vì sao nghề này ngày càng có nhu cầu nhân lực cao trong chuyển đổi số.',
        'answer_guide': '3 nhiệm vụ chính: (1) Thiết kế, cài đặt và tối ưu hiệu năng CSDL; (2) Quản lí phân quyền, bảo mật dữ liệu; (3) Sao lưu dự phòng và phục hồi khi có sự cố. Nhu cầu cao do mọi doanh nghiệp/tổ chức đều vận hành dựa trên dữ liệu lớn.'
    },
    {
        'id': 'es_8', 'topic_num': 6, 'lesson_num': 23, 'level': 'VDC',
        'content': 'Cho 2 bảng trong CSDL Quản lí âm nhạc: ca_si(idCasi, tenCasi) và ban_thu_am(idBanthuam, tenBannhac, idCasi). Viết câu lệnh SQL dùng INNER JOIN để hiển thị tenBannhac và tenCasi tương ứng, đồng thời trình bày cách sao lưu CSDL này ra tệp .sql.',
        'answer_guide': 'SELECT b.tenBannhac, c.tenCasi FROM ban_thu_am b INNER JOIN ca_si c ON b.idCasi = c.idCasi;\nSao lưu: dùng công cụ Export Database as SQL trong HeidiSQL (hoặc mysqldump) chọn cấu trúc + dữ liệu và lưu thành tệp .sql.'
    },
    {
        'id': 'es_9', 'topic_num': 7, 'lesson_num': 27, 'level': 'VD',
        'content': 'Trong phần mềm chỉnh sửa ảnh GIMP, hãy giải thích khái niệm Lớp ảnh (Layer) và kênh Alpha. Trình bày quy trình cơ bản để xóa nền một bức ảnh và xuất ra tệp giữ được nền trong suốt.',
        'answer_guide': 'Layer là các lớp ảnh xếp chồng độc lập giúp chỉnh sửa không ảnh hưởng lớp khác; kênh Alpha quy định độ trong suốt. Quy trình: Thêm kênh Alpha (Add Alpha Channel) -> Chọn vùng nền (Fuzzy Select / Lasso) -> Nhấn Delete -> Export As sang định dạng .PNG.'
    },
    {
        'id': 'es_10', 'topic_num': 7, 'lesson_num': 30, 'level': 'VD',
        'content': 'Trình bày các bước cơ bản để biên tập một đoạn phim ngắn giới thiệu lớp học bằng phần mềm làm phim (nhập tư liệu, sắp xếp trên Timeline, chèn phụ đề/nhạc nền, hiệu ứng chuyển cảnh và xuất phim chuẩn .mp4).',
        'answer_guide': '(1) Tạo dự án và nhập tư liệu ảnh/video/âm thanh; (2) Kéo thả, cắt ghép phân cảnh theo trình tự trên thanh Timeline; (3) Thêm tiêu đề/phụ đề, nhạc nền và hiệu ứng chuyển cảnh (Transitions); (4) Xem trước và Export ra định dạng .mp4 (H.264/AAC).'
    },
]


def get_full_builder_banks():
    """Return enriched Part I (MCQ), Part II (True/False 4-stmt), and Part III (Essay) pools."""
    mcq_pool = []
    tf_pool = []

    for q in SYSTEM_QUESTION_BANK:
        if q.get('question_type') == 'mcq':
            t_num, l_num, lvl = _LEGACY_MCQ_LESSON_MAP.get(q['id'], (1, 1, 'NB'))
            item = dict(q)
            item['topic_num'] = t_num
            item['lesson_num'] = l_num
            item['level'] = lvl
            mcq_pool.append(item)
        elif q.get('question_type') == 'true_false':
            t_num, l_num, lvl = _TF_LESSON_MAP.get(q['id'], (1, 1, 'TH'))
            item = dict(q)
            item['topic_num'] = t_num
            item['lesson_num'] = l_num
            item['level'] = lvl
            tf_pool.append(item)

    for qid, t_num, l_num, lvl, content, a, b, c, d, corr in _EXTRA_MCQ_RAW:
        mcq_pool.append({
            'id': qid,
            'topic_num': t_num,
            'lesson_num': l_num,
            'level': lvl,
            'question_type': 'mcq',
            'content': content,
            'option_a': a,
            'option_b': b,
            'option_c': c,
            'option_d': d,
            'correct_option': corr,
        })

    return mcq_pool, tf_pool, deepcopy(ESSAY_BANK)


def _shuffle_mcq_options(q):
    """Shuffle options A-D and update correct_option accordingly."""
    item = deepcopy(q)
    orig_corr = (item.get('correct_option') or 'A').strip().upper()
    pairs = [
        ('A', item.get('option_a', '')),
        ('B', item.get('option_b', '')),
        ('C', item.get('option_c', '')),
        ('D', item.get('option_d', '')),
    ]
    random.shuffle(pairs)
    keys = ['A', 'B', 'C', 'D']
    for idx, (orig_k, text) in enumerate(pairs):
        new_k = keys[idx]
        item[f'option_{new_k.lower()}'] = text
        if orig_k == orig_corr:
            item['correct_option'] = new_k
    return item


def _normalize_difficulty_weights(raw_weights):
    """Normalize NB/TH/VD/VDC weights (percentages or ratios) so total > 0."""
    defaults = {'NB': 40, 'TH': 30, 'VD': 20, 'VDC': 10}
    if not isinstance(raw_weights, dict):
        return defaults
    cleaned = {}
    for code in ('NB', 'TH', 'VD', 'VDC'):
        try:
            val = max(0, int(float(raw_weights.get(code, 0) or 0)))
        except (TypeError, ValueError):
            val = 0
        cleaned[code] = val
    if sum(cleaned.values()) <= 0:
        return defaults
    return cleaned


def _compute_level_quotas(total_count, weights):
    """Distribute total_count across NB/TH/VD/VDC using largest-remainder apportionment."""
    if total_count <= 0:
        return {'NB': 0, 'TH': 0, 'VD': 0, 'VDC': 0}
    w_sum = sum(weights.values()) or 100
    exact = {k: (total_count * weights[k]) / w_sum for k in ('NB', 'TH', 'VD', 'VDC')}
    quotas = {k: int(exact[k]) for k in ('NB', 'TH', 'VD', 'VDC')}
    rem = total_count - sum(quotas.values())
    if rem > 0:
        ranked = sorted(('NB', 'TH', 'VD', 'VDC'), key=lambda k: (exact[k] - quotas[k], weights[k]), reverse=True)
        for k in ranked[:rem]:
            quotas[k] += 1
    return quotas


def _pick_by_difficulty(pool, count, selected_lessons, selected_topics, difficulty_weights, exclude_ids=None):
    """Pick questions matching selected lessons/topics while respecting NB/TH/VD/VDC difficulty quotas."""
    if count <= 0:
        return []

    excluded = set(exclude_ids or [])
    avail = [q for q in pool if q.get('id') not in excluded]
    if len(avail) < count:
        avail = list(pool)

    lesson_set = set(selected_lessons or [])
    topic_set = set(selected_topics or [])
    quotas = _compute_level_quotas(count, difficulty_weights)

    picked = []
    used_ids = set()

    def _take_from(candidates, need):
        if need <= 0:
            return 0
        fresh = [q for q in candidates if q.get('id') not in used_ids]
        random.shuffle(fresh)
        chosen = fresh[:need]
        for q in chosen:
            picked.append(deepcopy(q))
            used_ids.add(q.get('id'))
        return len(chosen)

    # First pass: satisfy each requested difficulty level (NB -> TH -> VD -> VDC)
    for lvl in ('NB', 'TH', 'VD', 'VDC'):
        need = quotas[lvl]
        if need <= 0:
            continue
        lvl_pool = [q for q in avail if (q.get('level') or 'NB') == lvl]
        if lesson_set:
            need -= _take_from([q for q in lvl_pool if q.get('lesson_num') in lesson_set], need)
        if need > 0 and topic_set:
            need -= _take_from([q for q in lvl_pool if q.get('topic_num') in topic_set], need)
        if need > 0:
            need -= _take_from(lvl_pool, need)

    # Second pass: if a narrow filter lacked a specific level, top up from selected lessons/topics/pool
    remaining = count - len(picked)
    if remaining > 0 and lesson_set:
        remaining -= _take_from([q for q in avail if q.get('lesson_num') in lesson_set], remaining)
    if remaining > 0 and topic_set:
        remaining -= _take_from([q for q in avail if q.get('topic_num') in topic_set], remaining)
    if remaining > 0:
        _take_from(avail, remaining)

    # Sort neatly from NB -> TH -> VD -> VDC (standard Vietnamese exam progression: easy to hard)
    lvl_order = {'NB': 0, 'TH': 1, 'VD': 2, 'VDC': 3}
    picked.sort(key=lambda q: lvl_order.get(q.get('level', 'NB'), 1))
    return picked[:count]


def _build_matrix_and_levels(part1, part2, part3):
    """Build 2D topic x difficulty specification matrix and overall level summary."""
    topic_titles = {t['topic_num']: t['title'] for t in CURRICULUM_TIN11}
    matrix = {}
    level_counts = {'NB': 0, 'TH': 0, 'VD': 0, 'VDC': 0}

    for part_key, items in (('p1', part1), ('p2', part2), ('p3', part3)):
        for q in items:
            tn = int(q.get('topic_num') or 0)
            lvl = str(q.get('level') or 'TH').upper()
            if lvl not in level_counts:
                lvl = 'TH'
                q['level'] = 'TH'
            level_counts[lvl] += 1
            row = matrix.setdefault(tn, {
                'topic_num': tn,
                'title': topic_titles.get(tn, 'Câu hỏi mở rộng / Ngân hàng GV'),
                'p1': 0, 'p2': 0, 'p3': 0,
                'NB': 0, 'TH': 0, 'VD': 0, 'VDC': 0,
            })
            row[part_key] += 1
            row[lvl] += 1

    total_q = sum(level_counts.values()) or 1
    level_summary = [
        {
            'code': code,
            'label': next(d['label'] for d in DIFFICULTY_LEVELS if d['code'] == code),
            'count': level_counts[code],
            'pct': round((level_counts[code] / total_q) * 100),
        }
        for code in ('NB', 'TH', 'VD', 'VDC')
    ]
    return sorted(matrix.values(), key=lambda x: x['topic_num']), level_summary


def _extract_json_block(raw_text):
    """Extract JSON object cleanly even if wrapped in markdown fences."""
    txt = (raw_text or '').strip()
    if txt.startswith('```'):
        txt = re.sub(r'^```(?:json)?\s*', '', txt)
        txt = re.sub(r'\s*```$', '', txt)
    start = txt.find('{')
    end = txt.rfind('}')
    if start != -1 and end != -1 and end > start:
        txt = txt[start:end + 1]
    return json.loads(txt)


def _call_gemini_exam_json(api_key, model_name, system_prompt, user_prompt):
    """Call Google Gemini REST generateContent with strict JSON responseMimeType."""
    endpoint = (
        f'https://generativelanguage.googleapis.com/v1beta/models/'
        f'{urllib.parse.quote(model_name, safe="")}:generateContent'
        f'?key={urllib.parse.quote(api_key, safe="")}'
    )
    payload = {
        'systemInstruction': {'parts': [{'text': system_prompt}]},
        'contents': [{'role': 'user', 'parts': [{'text': user_prompt}]}],
        'generationConfig': {
            'temperature': 0.65,
            'maxOutputTokens': 8192,
            'responseMimeType': 'application/json',
        },
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        raw = json.loads(resp.read().decode('utf-8'))

    candidates = raw.get('candidates') or []
    if not candidates:
        raise ValueError('Gemini không trả về nội dung đề thi.')
    parts = (candidates[0].get('content') or {}).get('parts') or []
    text_out = ''.join(p.get('text', '') for p in parts if isinstance(p, dict)).strip()
    if not text_out:
        raise ValueError('Gemini trả về phản hồi rỗng.')
    return _extract_json_block(text_out)


def _clean_lesson_text(raw_text):
    """Strip HTML tags and normalize whitespace while preserving headings, bullets, and SQL snippets."""
    txt = str(raw_text or '')
    if not txt.strip():
        return ''
    txt = re.sub(r'<br\s*/?>', '\n', txt, flags=re.IGNORECASE)
    txt = re.sub(r'</(p|div|li|h[1-6]|tr)>', '\n', txt, flags=re.IGNORECASE)
    txt = re.sub(r'<[^>]+>', ' ', txt)
    txt = re.sub(r'[ \t]+', ' ', txt)
    txt = re.sub(r'\n{3,}', '\n\n', txt)
    return txt.strip()


def _build_lesson_grounding_prompt(lesson_context_items, max_total_chars=18000):
    """Build a bounded RAG grounding block from real DB Lesson records + concise source metadata."""
    items = [item for item in (lesson_context_items or []) if isinstance(item, dict) and (item.get('title') or item.get('content'))]
    if not items:
        return '', []

    per_lesson_limit = max(450, min(2400, max_total_chars // max(1, len(items))))
    blocks = []
    sources_meta = []
    used_chars = 0

    for item in items:
        title = str(item.get('title') or '').strip()
        course_title = str(item.get('course_title') or '').strip()
        cleaned = _clean_lesson_text(item.get('content') or '')
        if not title and not cleaned:
            continue

        snippet = cleaned[:per_lesson_limit]
        if len(cleaned) > per_lesson_limit:
            snippet = snippet.rsplit(' ', 1)[0] + '...'

        header = f"### [Chủ đề {item.get('topic_num', 0)} | Bài {item.get('lesson_num', 0)}] {title}"
        if course_title:
            header += f" ({course_title})"
        block = f"{header}\n{snippet}" if snippet else header

        if used_chars + len(block) > max_total_chars and blocks:
            break
        blocks.append(block)
        used_chars += len(block)
        sources_meta.append({
            'id': item.get('id'),
            'topic_num': int(item.get('topic_num') or 0),
            'lesson_num': int(item.get('lesson_num') or 0),
            'title': title,
            'course_title': course_title,
        })

    return '\n\n'.join(blocks), sources_meta


def _generate_questions_with_ai(
    api_key, primary_model, fallback_model,
    selected_topics, selected_lessons,
    part1_count, part2_count, part3_count,
    difficulty_weights, exam_header_title, ai_prompt,
    lesson_context_items=None,
):
    """Generate fresh syllabus-grounded BGD questions via Gemini JSON API using real DB Lesson content."""
    # Build grounded curriculum context for selected topics/lessons
    lesson_set = set(selected_lessons or [])
    topic_set = set(selected_topics or [1, 2, 3, 4, 5, 6, 7])
    scope_lines = []
    for topic in CURRICULUM_TIN11:
        if topic['topic_num'] not in topic_set:
            continue
        t_lessons = [
            f"Bài {l_num}: {l_title}"
            for l_num, l_title, _pg, _c in topic['lessons']
            if not lesson_set or l_num in lesson_set
        ]
        if not t_lessons:
            t_lessons = [f"Bài {l_num}: {l_title}" for l_num, l_title, _pg, _c in topic['lessons']]
        scope_lines.append(f"- Chủ đề {topic['topic_num']} ({topic['title']}): " + '; '.join(t_lessons))

    lesson_grounding_text, _sources_meta = _build_lesson_grounding_prompt(lesson_context_items)

    p1_q = _compute_level_quotas(part1_count, difficulty_weights)
    p2_q = _compute_level_quotas(part2_count, difficulty_weights)
    p3_q = _compute_level_quotas(part3_count, difficulty_weights)

    system_prompt = (
        "Bạn là chuyên gia ra đề kiểm tra môn Tin học lớp 11 (SGK Kết nối tri thức, Chương trình GDPT 2018 - Định hướng Tin học ứng dụng) "
        "của Bộ Giáo dục và Đào tạo Việt Nam. "
        "Hãy soạn đề thi chính xác khoa học, ngôn ngữ tiếng Việt chuẩn mực, phân bổ đúng mức độ nhận thức NB/TH/VD/VDC. "
        "Khi được cung cấp TÀI LIỆU BÀI HỌC THỰC TẾ từ hệ thống, BẮT BUỘC ưu tiên khai thác trực tiếp kiến thức, khái niệm, ví dụ và câu lệnh từ chính tài liệu bài học đó. "
        "CHỈ trả về một đối tượng JSON hợp lệ theo đúng schema được yêu cầu."
    )

    grounding_section = ""
    if lesson_grounding_text:
        grounding_section = f"""

TÀI LIỆU BÀI HỌC THỰC TẾ TRÊN HỆ THỐNG (NGUỒN DỮ LIỆU CHÍNH ĐỂ RA ĐỀ):
{lesson_grounding_text}

QUY TẮC BẮT BUỘC KHI RA ĐỀ TỪ TÀI LIỆU BÀI HỌC:
- Mọi câu hỏi, phương án đúng, ngữ liệu Đúng/Sai và hướng dẫn chấm tự luận PHẢI bám sát nội dung trong phần TÀI LIỆU BÀI HỌC THỰC TẾ ở trên.
- Ưu tiên khai thác trực tiếp các khái niệm, ví dụ, bảng dữ liệu, câu lệnh SQL hoặc tình huống có trong bài học đã cung cấp.
- Ghi đúng `topic_num` và `lesson_num` tương ứng với bài học nguồn."""

    user_prompt = f"""Soạn bộ câu hỏi cho: {exam_header_title} — Môn Tin học 11.
Phạm vi kiến thức:
{chr(10).join(scope_lines)}{grounding_section}

Số lượng và phân bổ mức độ yêu cầu:
- part1 (Trắc nghiệm 4 phương án A/B/C/D): {part1_count} câu (NB: {p1_q['NB']}, TH: {p1_q['TH']}, VD: {p1_q['VD']}, VDC: {p1_q['VDC']}).
- part2 (Đúng/Sai 4 ý a,b,c,d có ngữ liệu tình huống thực tế chuẩn BGD 2025): {part2_count} câu (NB: {p2_q['NB']}, TH: {p2_q['TH']}, VD: {p2_q['VD']}, VDC: {p2_q['VDC']}).
- part3 (Tự luận kèm hướng dẫn chấm chi tiết): {part3_count} câu (NB: {p3_q['NB']}, TH: {p3_q['TH']}, VD: {p3_q['VD']}, VDC: {p3_q['VDC']}).

Yêu cầu bổ sung của giáo viên: {(ai_prompt or 'Bám sát thực tế học sinh THPT, câu hỏi rõ ràng không mơ hồ.').strip()}

Trả về JSON đúng cấu trúc sau:
{{
  "part1": [
    {{
      "topic_num": 1,
      "lesson_num": 1,
      "level": "NB",
      "content": "Nội dung câu hỏi...",
      "option_a": "Phương án A",
      "option_b": "Phương án B",
      "option_c": "Phương án C",
      "option_d": "Phương án D",
      "correct_option": "A"
    }}
  ],
  "part2": [
    {{
      "topic_num": 4,
      "lesson_num": 14,
      "level": "VD",
      "content": "Ngữ liệu tình huống dẫn nhập...",
      "option_a": "Phát biểu ý a",
      "option_b": "Phát biểu ý b",
      "option_c": "Phát biểu ý c",
      "option_d": "Phát biểu ý d",
      "correct_option": "D,S,D,S"
    }}
  ],
  "part3": [
    {{
      "topic_num": 4,
      "lesson_num": 14,
      "level": "VD",
      "content": "Đề bài tự luận...",
      "answer_guide": "Hướng dẫn chấm chi tiết..."
    }}
  ]
}}"""

    models_to_try = []
    for m in (primary_model, fallback_model, 'gemini-2.5-flash'):
        if m and m not in models_to_try:
            models_to_try.append(m)

    last_err = None
    parsed = None
    used_model = None
    for m in models_to_try:
        try:
            parsed = _call_gemini_exam_json(api_key, m, system_prompt, user_prompt)
            used_model = m
            break
        except Exception as exc:
            last_err = exc
            continue

    if parsed is None:
        raise RuntimeError(str(last_err or 'Không thể kết nối dịch vụ AI'))

    valid_levels = {'NB', 'TH', 'VD', 'VDC'}
    default_topic = selected_topics[0] if selected_topics else 1

    def _clean_lvl(v):
        s = str(v or 'TH').strip().upper()
        return s if s in valid_levels else 'TH'

    def _clean_topic(v):
        try:
            n = int(v)
            if 1 <= n <= 7:
                return n
        except (TypeError, ValueError):
            pass
        return default_topic

    p1_out = []
    for idx, raw_q in enumerate((parsed.get('part1') or [])[:part1_count], 1):
        if not isinstance(raw_q, dict) or not raw_q.get('content'):
            continue
        corr = str(raw_q.get('correct_option') or 'A').strip().upper()[:1]
        if corr not in ('A', 'B', 'C', 'D'):
            corr = 'A'
        p1_out.append({
            'id': f'ai_p1_{idx}_{random.randint(100, 999)}',
            'topic_num': _clean_topic(raw_q.get('topic_num')),
            'lesson_num': int(raw_q.get('lesson_num') or 0) if str(raw_q.get('lesson_num') or '').isdigit() else 0,
            'level': _clean_lvl(raw_q.get('level')),
            'question_type': 'mcq',
            'content': str(raw_q.get('content')).strip(),
            'option_a': str(raw_q.get('option_a') or '').strip(),
            'option_b': str(raw_q.get('option_b') or '').strip(),
            'option_c': str(raw_q.get('option_c') or '').strip(),
            'option_d': str(raw_q.get('option_d') or '').strip(),
            'correct_option': corr,
        })

    p2_out = []
    for idx, raw_q in enumerate((parsed.get('part2') or [])[:part2_count], 1):
        if not isinstance(raw_q, dict) or not raw_q.get('content'):
            continue
        raw_c = [x.strip().upper() for x in str(raw_q.get('correct_option') or 'D,S,D,S').split(',')]
        norm_c = [('D' if c in ('D', 'Đ', 'TRUE', 'T', '1') else 'S') for c in raw_c[:4]]
        while len(norm_c) < 4:
            norm_c.append('S')
        p2_out.append({
            'id': f'ai_p2_{idx}_{random.randint(100, 999)}',
            'topic_num': _clean_topic(raw_q.get('topic_num')),
            'lesson_num': int(raw_q.get('lesson_num') or 0) if str(raw_q.get('lesson_num') or '').isdigit() else 0,
            'level': _clean_lvl(raw_q.get('level')),
            'question_type': 'true_false',
            'content': str(raw_q.get('content')).strip(),
            'option_a': str(raw_q.get('option_a') or '').strip(),
            'option_b': str(raw_q.get('option_b') or '').strip(),
            'option_c': str(raw_q.get('option_c') or '').strip(),
            'option_d': str(raw_q.get('option_d') or '').strip(),
            'correct_option': ','.join(norm_c),
        })

    p3_out = []
    for idx, raw_q in enumerate((parsed.get('part3') or [])[:part3_count], 1):
        if not isinstance(raw_q, dict) or not raw_q.get('content'):
            continue
        p3_out.append({
            'id': f'ai_p3_{idx}_{random.randint(100, 999)}',
            'topic_num': _clean_topic(raw_q.get('topic_num')),
            'lesson_num': int(raw_q.get('lesson_num') or 0) if str(raw_q.get('lesson_num') or '').isdigit() else 0,
            'level': _clean_lvl(raw_q.get('level')),
            'content': str(raw_q.get('content')).strip(),
            'answer_guide': str(raw_q.get('answer_guide') or 'Học sinh trình bày đầy đủ kiến thức trọng tâm.').strip(),
        })

    return p1_out, p2_out, p3_out, used_model


def swap_single_question(part_name, selected_topics, selected_lessons, target_level, exclude_ids):
    """Pick 1 replacement question from the bank matching part, topic/lesson, and target level."""
    mcq_pool, tf_pool, essay_pool = get_full_builder_banks()
    pool = mcq_pool if part_name == 'part1' else (tf_pool if part_name == 'part2' else essay_pool)
    lvl = str(target_level or 'TH').upper()
    weights = {'NB': 0, 'TH': 0, 'VD': 0, 'VDC': 0}
    weights[lvl if lvl in weights else 'TH'] = 100
    picked = _pick_by_difficulty(pool, 1, selected_lessons, selected_topics, weights, exclude_ids=exclude_ids)
    if not picked:
        return None
    q = picked[0]
    if part_name == 'part1':
        q = _shuffle_mcq_options(q)
    return q


def generate_bgd_exam(
    payload,
    db_questions=None,
    gemini_api_key='',
    gemini_model='gemini-3.5-flash',
    gemini_fallback='gemini-2.5-flash',
    lesson_context_items=None,
):
    """
    Generate a structured BGD exam specification using either:
      - generation_mode == 'bank': random draw from Question Bank weighted by NB/TH/VD/VDC levels
      - generation_mode == 'ai': AI-authored questions via Google Gemini (with safe fallback to bank)
    """
    mcq_pool, tf_pool, essay_pool = get_full_builder_banks()

    if db_questions:
        for idx, dq in enumerate(db_questions):
            qtype = (dq.question_type or 'mcq')
            base = {
                'id': f'db_{dq.id}_{idx}',
                'topic_num': 0,
                'lesson_num': 0,
                'level': 'TH',
                'question_type': qtype,
                'content': dq.content,
                'option_a': dq.option_a,
                'option_b': dq.option_b,
                'option_c': dq.option_c,
                'option_d': dq.option_d,
                'correct_option': dq.correct_option,
            }
            if qtype == 'true_false':
                tf_pool.append(base)
            else:
                mcq_pool.append(base)

    selected_topics = [int(x) for x in (payload.get('selected_topics') or []) if str(x).isdigit()]
    selected_lessons = [int(x) for x in (payload.get('selected_lessons') or []) if str(x).isdigit()]
    if not selected_topics and selected_lessons:
        for topic in CURRICULUM_TIN11:
            if any(l[0] in selected_lessons for l in topic['lessons']):
                selected_topics.append(topic['topic_num'])
    if not selected_topics:
        selected_topics = [1, 2, 3, 4, 5, 6, 7]

    difficulty_weights = _normalize_difficulty_weights(payload.get('difficulty_weights'))

    part1_count = max(0, min(40, int(payload.get('part1_count', 12) or 0)))
    part2_count = max(0, min(10, int(payload.get('part2_count', 4) or 0)))
    part3_count = max(0, min(6, int(payload.get('part3_count', 2) or 0)))

    part1_pts = float(payload.get('part1_pts', 0.25) or 0.25)
    part2_pts = float(payload.get('part2_pts', 1.0) or 1.0)
    part3_pts = float(payload.get('part3_pts', 1.5) or 1.5)

    exam_type_id = str(payload.get('exam_type') or 'gk1')
    preset = next((e for e in EXAM_TYPES if e['id'] == exam_type_id), EXAM_TYPES[1])
    exam_header_title = (payload.get('exam_header_title') or preset['header_title']).strip().upper()

    generation_mode = str(payload.get('generation_mode') or 'bank').strip().lower()
    if generation_mode not in ('bank', 'ai'):
        generation_mode = 'bank'

    ai_source = 'bank'
    ai_notice = ''
    part1, part2, part3 = [], [], []
    _grounding_preview, lesson_sources = _build_lesson_grounding_prompt(lesson_context_items)

    if generation_mode == 'ai':
        if (gemini_api_key or '').strip():
            try:
                ai_p1, ai_p2, ai_p3, _used_model = _generate_questions_with_ai(
                    api_key=gemini_api_key.strip(),
                    primary_model=gemini_model,
                    fallback_model=gemini_fallback,
                    selected_topics=selected_topics,
                    selected_lessons=selected_lessons,
                    part1_count=part1_count,
                    part2_count=part2_count,
                    part3_count=part3_count,
                    difficulty_weights=difficulty_weights,
                    exam_header_title=exam_header_title,
                    ai_prompt=payload.get('ai_prompt') or '',
                    lesson_context_items=lesson_context_items,
                )
                part1, part2, part3 = ai_p1, ai_p2, ai_p3
                ai_source = 'ai'
                # Top up from bank if AI returned slightly fewer questions than requested
                if len(part1) < part1_count:
                    extra = _pick_by_difficulty(mcq_pool, part1_count - len(part1), selected_lessons, selected_topics, difficulty_weights)
                    part1.extend(_shuffle_mcq_options(q) for q in extra)
                if len(part2) < part2_count:
                    part2.extend(_pick_by_difficulty(tf_pool, part2_count - len(part2), selected_lessons, selected_topics, difficulty_weights))
                if len(part3) < part3_count:
                    part3.extend(_pick_by_difficulty(essay_pool, part3_count - len(part3), selected_lessons, selected_topics, difficulty_weights))
                if lesson_sources:
                    ai_notice = f'AI đã biên soạn đề trực tiếp từ nội dung của {len(lesson_sources)} bài học trong hệ thống theo đúng ma trận mức độ.'
                else:
                    ai_notice = 'Đề thi mới đã được AI biên soạn theo đúng ma trận Chủ đề & mức độ đã chọn.'
            except Exception as exc:
                ai_source = 'bank_fallback'
                ai_notice = f'Không thể gọi AI lúc này ({str(exc)[:90]}). Hệ thống đã tự động bốc đề từ Ngân hàng câu hỏi theo đúng mức độ.'
        else:
            ai_source = 'bank_fallback'
            ai_notice = 'Chưa cấu hình khóa GEMINI_API_KEY trên máy chủ. Hệ thống đã tự động bốc đề từ Ngân hàng câu hỏi theo đúng mức độ.'

    if ai_source != 'ai':
        part1 = [
            _shuffle_mcq_options(q)
            for q in _pick_by_difficulty(mcq_pool, part1_count, selected_lessons, selected_topics, difficulty_weights)
        ]
        part2 = _pick_by_difficulty(tf_pool, part2_count, selected_lessons, selected_topics, difficulty_weights)
        part3 = _pick_by_difficulty(essay_pool, part3_count, selected_lessons, selected_topics, difficulty_weights)

    for q in part1:
        q['points'] = part1_pts
    for q in part2:
        q['points'] = part2_pts
    for q in part3:
        q['points'] = part3_pts

    total_points = round(
        len(part1) * part1_pts + len(part2) * part2_pts + len(part3) * part3_pts, 2
    )
    matrix, level_summary = _build_matrix_and_levels(part1, part2, part3)

    return {
        'school_department': (payload.get('school_department') or 'SỞ GIÁO DỤC VÀ ĐÀO TẠO').strip(),
        'school_name': (payload.get('school_name') or 'TRƯỜNG THPT CHUYÊN TIN HỌC').strip(),
        'exam_type': exam_type_id,
        'exam_header_title': exam_header_title,
        'subject_name': (payload.get('subject_name') or 'TIN HỌC 11 (Định hướng Tin học ứng dụng)').strip(),
        'school_year': (payload.get('school_year') or '2025 - 2026').strip(),
        'duration_minutes': max(5, min(180, int(payload.get('duration_minutes', preset['duration']) or 45))),
        'exam_code': str(payload.get('exam_code') or '101').strip()[:10] or '101',
        'num_variants': max(1, min(4, int(payload.get('num_variants', 1) or 1))),
        'margin_cm': max(1.0, min(3.5, float(payload.get('margin_cm', 2.5) or 2.5))),
        'font_size': max(11, min(14, int(payload.get('font_size', 13) or 13))),
        'include_answer_key': bool(payload.get('include_answer_key', True)),
        'include_matrix_in_docx': bool(payload.get('include_matrix_in_docx', True)),
        'generation_mode': generation_mode,
        'source': ai_source,
        'notice': ai_notice,
        'lesson_sources': lesson_sources,
        'grounded_lessons_count': len(lesson_sources),
        'difficulty_weights': difficulty_weights,
        'part1_pts': part1_pts,
        'part2_pts': part2_pts,
        'part3_pts': part3_pts,
        'total_points': total_points,
        'part1': part1,
        'part2': part2,
        'part3': part3,
        'matrix': matrix,
        'level_summary': level_summary,
    }


# ==============================================================================
# WORD (.DOCX) RENDERER — CHUẨN A4, LỀ 2.5 CM, TIMES NEW ROMAN 13PT (BGD&ĐT)
# ==============================================================================

def _set_run_font(run, font_name='Times New Roman', size_pt=13, bold=False, italic=False):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.insert(0, rFonts)
    for attr in ('w:ascii', 'w:hAnsi', 'w:cs', 'w:eastAsia'):
        rFonts.set(qn(attr), font_name)


def _set_table_borders(table, style='none', size='4', color='000000'):
    tblPr = table._tbl.tblPr
    borders = tblPr.find(qn('w:tblBorders'))
    if borders is not None:
        tblPr.remove(borders)
    borders = OxmlElement('w:tblBorders')
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        el = OxmlElement(f'w:{edge}')
        el.set(qn('w:val'), style)
        if style != 'none':
            el.set(qn('w:sz'), size)
            el.set(qn('w:space'), '0')
            el.set(qn('w:color'), color)
        borders.append(el)
    tblPr.append(borders)


def _set_cell_margins(cell, top=30, bottom=30, left=60, right=60):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in (('top', top), ('bottom', bottom), ('left', left), ('right', right)):
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)


def _add_page_number_field(paragraph, font_size=11):
    """Insert dynamic OOXML 'Trang X/Y' page counter in footer."""
    r1 = paragraph.add_run('Trang ')
    _set_run_font(r1, size_pt=font_size, italic=True)

    for fld_name in ('PAGE', 'NUMPAGES'):
        if fld_name == 'NUMPAGES':
            sep = paragraph.add_run('/')
            _set_run_font(sep, size_pt=font_size, italic=True)
        run = paragraph.add_run()
        _set_run_font(run, size_pt=font_size, italic=True)
        fld_begin = OxmlElement('w:fldChar')
        fld_begin.set(qn('w:fldCharType'), 'begin')
        instr = OxmlElement('w:instrText')
        instr.set(qn('xml:space'), 'preserve')
        instr.text = f' {fld_name} '
        fld_sep = OxmlElement('w:fldChar')
        fld_sep.set(qn('w:fldCharType'), 'separate')
        fld_end = OxmlElement('w:fldChar')
        fld_end.set(qn('w:fldCharType'), 'end')
        run._r.append(fld_begin)
        run._r.append(instr)
        run._r.append(fld_sep)
        run._r.append(fld_end)


def _add_p(doc, text='', align=WD_ALIGN_PARAGRAPH.LEFT, bold=False, italic=False,
           size_pt=13, space_before=0, space_after=4, line_spacing=1.15, left_indent_cm=0):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line_spacing
    if left_indent_cm:
        pf.left_indent = Cm(left_indent_cm)
    if text:
        r = p.add_run(text)
        _set_run_font(r, size_pt=size_pt, bold=bold, italic=italic)
    return p


def _render_single_variant(doc, spec, variant_code, part1, part2, part3, is_first_variant=True):
    font_size = int(spec.get('font_size', 13))
    margin_cm = float(spec.get('margin_cm', 2.5))
    usable_width_cm = 21.0 - (2 * margin_cm)

    if not is_first_variant:
        doc.add_page_break()

    # 1. OFFICIAL BGD 2-COLUMN HEADER TABLE
    hdr_tbl = doc.add_table(rows=1, cols=2)
    hdr_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr_tbl.autofit = False
    _set_table_borders(hdr_tbl, style='none')

    left_w = round(usable_width_cm * 0.44, 2)
    right_w = round(usable_width_cm - left_w, 2)
    c_left, c_right = hdr_tbl.rows[0].cells[0], hdr_tbl.rows[0].cells[1]
    c_left.width = Cm(left_w)
    c_right.width = Cm(right_w)
    c_left.vertical_alignment = WD_ALIGN_VERTICAL.TOP
    c_right.vertical_alignment = WD_ALIGN_VERTICAL.TOP
    _set_cell_margins(c_left, top=0, bottom=20, left=0, right=60)
    _set_cell_margins(c_right, top=0, bottom=20, left=60, right=0)

    p = c_left.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    _set_run_font(p.add_run((spec.get('school_department') or 'SỞ GIÁO DỤC VÀ ĐÀO TẠO').upper()), size_pt=font_size - 1, bold=False)

    p2 = c_left.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.space_after = Pt(2)
    _set_run_font(p2.add_run((spec.get('school_name') or 'TRƯỜNG THPT').upper()), size_pt=font_size - 1, bold=True)

    p3 = c_left.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p3.paragraph_format.space_after = Pt(4)
    _set_run_font(p3.add_run('——————————'), size_pt=10, bold=False)

    p4 = c_left.add_paragraph()
    p4.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p4.paragraph_format.space_after = Pt(0)
    _set_run_font(p4.add_run('ĐỀ CHÍNH THỨC'), size_pt=font_size - 1, bold=True)

    rp = c_right.paragraphs[0]
    rp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rp.paragraph_format.space_after = Pt(2)
    _set_run_font(rp.add_run((spec.get('exam_header_title') or 'ĐỀ KIỂM TRA ĐỊNH KỲ').upper()), size_pt=font_size, bold=True)

    rp2 = c_right.add_paragraph()
    rp2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rp2.paragraph_format.space_after = Pt(2)
    _set_run_font(rp2.add_run(f"NĂM HỌC {spec.get('school_year', '2025 - 2026')}"), size_pt=font_size - 1, bold=True)

    rp3 = c_right.add_paragraph()
    rp3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rp3.paragraph_format.space_after = Pt(2)
    _set_run_font(rp3.add_run(f"Môn: {spec.get('subject_name', 'TIN HỌC 11')}"), size_pt=font_size - 1, bold=True)

    rp4 = c_right.add_paragraph()
    rp4.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rp4.paragraph_format.space_after = Pt(4)
    _set_run_font(rp4.add_run(f"Thời gian làm bài: {spec.get('duration_minutes', 45)} phút, không kể thời gian phát đề"), size_pt=font_size - 1, italic=True)

    code_tbl = c_right.add_table(rows=1, cols=1)
    code_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(code_tbl, style='single', size='6', color='000000')
    code_cell = code_tbl.rows[0].cells[0]
    code_cell.width = Cm(3.6)
    _set_cell_margins(code_cell, top=35, bottom=35, left=80, right=80)
    cp = code_cell.paragraphs[0]
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_after = Pt(0)
    _set_run_font(cp.add_run(f"Mã đề thi: {variant_code}"), size_pt=font_size - 1, bold=True)

    # 2. STUDENT INFO LINE
    p_stu = _add_p(doc, space_before=8, space_after=6, size_pt=font_size)
    _set_run_font(p_stu.add_run('Họ và tên thí sinh: '), size_pt=font_size, bold=True)
    _set_run_font(p_stu.add_run('.....................................................................  '), size_pt=font_size)
    _set_run_font(p_stu.add_run('Số báo danh: '), size_pt=font_size, bold=True)
    _set_run_font(p_stu.add_run('......................'), size_pt=font_size)

    # 3. PART I — MULTIPLE CHOICE
    if part1:
        p1_total = round(len(part1) * float(spec.get('part1_pts', 0.25)), 2)
        p_h1 = _add_p(doc, space_before=6, space_after=4, size_pt=font_size)
        _set_run_font(p_h1.add_run(f'PHẦN I. Câu trắc nghiệm nhiều phương án lựa chọn ({p1_total:g} điểm). '), size_pt=font_size, bold=True)
        _set_run_font(p_h1.add_run(f'Thí sinh trả lời từ câu 1 đến câu {len(part1)}. Mỗi câu hỏi thí sinh chỉ chọn một phương án.'), size_pt=font_size, italic=True)

        for idx, q in enumerate(part1, 1):
            pq = _add_p(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=4, space_after=2, size_pt=font_size)
            _set_run_font(pq.add_run(f'Câu {idx}: '), size_pt=font_size, bold=True)
            _set_run_font(pq.add_run(q.get('content', '').strip()), size_pt=font_size)

            opts = [
                ('A', (q.get('option_a') or '').strip()),
                ('B', (q.get('option_b') or '').strip()),
                ('C', (q.get('option_c') or '').strip()),
                ('D', (q.get('option_d') or '').strip()),
            ]
            max_len = max(len(t) for _, t in opts)

            if max_len <= 18:
                t_opt = doc.add_table(rows=1, cols=4)
                _set_table_borders(t_opt, style='none')
                col_w = round(usable_width_cm / 4, 2)
                for ci, (k, txt) in enumerate(opts):
                    cell = t_opt.rows[0].cells[ci]
                    cell.width = Cm(col_w)
                    _set_cell_margins(cell, top=15, bottom=15, left=40, right=40)
                    op = cell.paragraphs[0]
                    op.paragraph_format.space_after = Pt(1)
                    _set_run_font(op.add_run(f'{k}. '), size_pt=font_size, bold=True)
                    _set_run_font(op.add_run(txt), size_pt=font_size)
            elif max_len <= 44:
                t_opt = doc.add_table(rows=2, cols=2)
                _set_table_borders(t_opt, style='none')
                col_w = round(usable_width_cm / 2, 2)
                for idx_o, (k, txt) in enumerate(opts):
                    cell = t_opt.rows[idx_o // 2].cells[idx_o % 2]
                    cell.width = Cm(col_w)
                    _set_cell_margins(cell, top=15, bottom=15, left=40, right=40)
                    op = cell.paragraphs[0]
                    op.paragraph_format.space_after = Pt(1)
                    _set_run_font(op.add_run(f'{k}. '), size_pt=font_size, bold=True)
                    _set_run_font(op.add_run(txt), size_pt=font_size)
            else:
                for k, txt in opts:
                    op = _add_p(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=0, space_after=1.5,
                                size_pt=font_size, left_indent_cm=0.5)
                    _set_run_font(op.add_run(f'{k}. '), size_pt=font_size, bold=True)
                    _set_run_font(op.add_run(txt), size_pt=font_size)

    # 4. PART II — TRUE / FALSE 4-STATEMENT
    if part2:
        p2_total = round(len(part2) * float(spec.get('part2_pts', 1.0)), 2)
        p_h2 = _add_p(doc, space_before=8, space_after=4, size_pt=font_size)
        _set_run_font(p_h2.add_run(f'PHẦN II. Câu trắc nghiệm đúng sai ({p2_total:g} điểm). '), size_pt=font_size, bold=True)
        _set_run_font(p_h2.add_run(f'Thí sinh trả lời từ câu 1 đến câu {len(part2)}. Trong mỗi ý a), b), c), d) ở mỗi câu, thí sinh chọn đúng hoặc sai.'), size_pt=font_size, italic=True)

        for idx, q in enumerate(part2, 1):
            pq = _add_p(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=4, space_after=2, size_pt=font_size)
            _set_run_font(pq.add_run(f'Câu {idx}: '), size_pt=font_size, bold=True)
            _set_run_font(pq.add_run(q.get('content', '').strip()), size_pt=font_size)

            for code, field in (('a', 'option_a'), ('b', 'option_b'), ('c', 'option_c'), ('d', 'option_d')):
                op = _add_p(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=0, space_after=1.5,
                            size_pt=font_size, left_indent_cm=0.5)
                _set_run_font(op.add_run(f'{code}) '), size_pt=font_size, bold=True)
                _set_run_font(op.add_run((q.get(field) or '').strip()), size_pt=font_size)

    # 5. PART III — ESSAY
    if part3:
        p3_total = round(len(part3) * float(spec.get('part3_pts', 1.5)), 2)
        p_h3 = _add_p(doc, space_before=8, space_after=4, size_pt=font_size)
        _set_run_font(p_h3.add_run(f'PHẦN III. Tự luận ({p3_total:g} điểm). '), size_pt=font_size, bold=True)
        _set_run_font(p_h3.add_run('Thí sinh trình bày lời giải chi tiết vào giấy làm bài.'), size_pt=font_size, italic=True)

        for idx, q in enumerate(part3, 1):
            pts = float(q.get('points') or spec.get('part3_pts', 1.5))
            pq = _add_p(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=4, space_after=3, size_pt=font_size)
            _set_run_font(pq.add_run(f'Câu {idx} ({pts:g} điểm): '), size_pt=font_size, bold=True)
            _set_run_font(pq.add_run(q.get('content', '').strip()), size_pt=font_size)

    # 6. EXAM END FOOTER
    _add_p(doc, '------------------ HẾT ------------------', align=WD_ALIGN_PARAGRAPH.CENTER,
           bold=True, size_pt=font_size, space_before=10, space_after=4)
    _add_p(doc, 'Thí sinh không được sử dụng tài liệu. Cán bộ coi thi không giải thích gì thêm.',
           align=WD_ALIGN_PARAGRAPH.CENTER, italic=True, size_pt=font_size - 1, space_after=4)

    # 7. ANSWER KEY, GRADING RUBRIC & SPECIFICATION MATRIX (NEW PAGE)
    if spec.get('include_answer_key', True):
        doc.add_page_break()
        _add_p(doc, f"ĐÁP ÁN VÀ HƯỚNG DẪN CHẤM — MÃ ĐỀ {variant_code}",
               align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size_pt=font_size + 1, space_after=2)
        _add_p(doc, f"{spec.get('exam_header_title', '')} • Môn: {spec.get('subject_name', 'TIN HỌC 11')}",
               align=WD_ALIGN_PARAGRAPH.CENTER, italic=True, size_pt=font_size - 1, space_after=8)

        if part1:
            _add_p(doc, f"I. Đáp án Phần I (Mỗi câu đúng được {float(spec.get('part1_pts', 0.25)):g} điểm):",
                   bold=True, size_pt=font_size, space_after=4)
            cols = min(10, len(part1))
            chunks = [part1[i:i + cols] for i in range(0, len(part1), cols)]
            for chunk_idx, chunk in enumerate(chunks):
                ans_tbl = doc.add_table(rows=2, cols=len(chunk) + 1)
                ans_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                _set_table_borders(ans_tbl, style='single', size='4', color='000000')
                for r_i, lbl in ((0, 'Câu'), (1, 'Đáp án')):
                    c0 = ans_tbl.rows[r_i].cells[0]
                    _set_cell_margins(c0, top=25, bottom=25, left=40, right=40)
                    p0 = c0.paragraphs[0]
                    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    _set_run_font(p0.add_run(lbl), size_pt=font_size - 1, bold=True)
                for j, q in enumerate(chunk):
                    q_no = chunk_idx * cols + j + 1
                    c_top = ans_tbl.rows[0].cells[j + 1]
                    c_bot = ans_tbl.rows[1].cells[j + 1]
                    _set_cell_margins(c_top, top=25, bottom=25, left=30, right=30)
                    _set_cell_margins(c_bot, top=25, bottom=25, left=30, right=30)
                    pt_top = c_top.paragraphs[0]
                    pt_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    _set_run_font(pt_top.add_run(str(q_no)), size_pt=font_size - 1, bold=True)
                    pt_bot = c_bot.paragraphs[0]
                    pt_bot.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    _set_run_font(pt_bot.add_run(str(q.get('correct_option', 'A')).upper()), size_pt=font_size - 1, bold=True)
                _add_p(doc, '', space_after=3)

        if part2:
            _add_p(doc, 'II. Đáp án Phần II (Thang điểm chuẩn BGD: đúng 1 ý = 0,1đ; 2 ý = 0,25đ; 3 ý = 0,5đ; 4 ý = 1,0đ):',
                   bold=True, size_pt=font_size, space_before=4, space_after=4)
            tf_tbl = doc.add_table(rows=len(part2) + 1, cols=5)
            tf_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            _set_table_borders(tf_tbl, style='single', size='4', color='000000')
            headers = ['Câu', 'Ý a)', 'Ý b)', 'Ý c)', 'Ý d)']
            for ci, h in enumerate(headers):
                cell = tf_tbl.rows[0].cells[ci]
                _set_cell_margins(cell, top=30, bottom=30, left=40, right=40)
                ph = cell.paragraphs[0]
                ph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                _set_run_font(ph.add_run(h), size_pt=font_size - 1, bold=True)
            for idx, q in enumerate(part2, 1):
                vals = [x.strip().upper() for x in str(q.get('correct_option', 'D,S,D,S')).split(',')]
                while len(vals) < 4:
                    vals.append('S')
                row_cells = tf_tbl.rows[idx].cells
                p_no = row_cells[0].paragraphs[0]
                p_no.alignment = WD_ALIGN_PARAGRAPH.CENTER
                _set_run_font(p_no.add_run(f'Câu {idx}'), size_pt=font_size - 1, bold=True)
                for j in range(4):
                    _set_cell_margins(row_cells[j + 1], top=25, bottom=25, left=30, right=30)
                    pj = row_cells[j + 1].paragraphs[0]
                    pj.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    txt_ds = 'Đúng' if vals[j] in ('D', 'Đ', 'TRUE', 'T') else 'Sai'
                    _set_run_font(pj.add_run(txt_ds), size_pt=font_size - 1, bold=(txt_ds == 'Đúng'))

        if part3:
            _add_p(doc, 'III. Hướng dẫn chấm Phần III (Tự luận):',
                   bold=True, size_pt=font_size, space_before=8, space_after=4)
            for idx, q in enumerate(part3, 1):
                pts = float(q.get('points') or spec.get('part3_pts', 1.5))
                p_ans = _add_p(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=2, space_after=4, size_pt=font_size)
                _set_run_font(p_ans.add_run(f'Câu {idx} ({pts:g} điểm): '), size_pt=font_size, bold=True)
                _set_run_font(p_ans.add_run(q.get('answer_guide') or 'Học sinh trình bày đúng kiến thức trọng tâm.'), size_pt=font_size)

        # Specification Matrix Table (Chủ đề x Mức độ NB/TH/VD/VDC)
        if spec.get('include_matrix_in_docx', True) and is_first_variant:
            matrix_rows, _ = _build_matrix_and_levels(part1, part2, part3)
            if matrix_rows:
                _add_p(doc, 'IV. Bảng Ma Trận Phân Bố Câu Hỏi Theo Chủ Đề & Mức Độ Nhận Thức:',
                       bold=True, size_pt=font_size, space_before=8, space_after=4)
                m_tbl = doc.add_table(rows=len(matrix_rows) + 2, cols=8)
                m_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
                _set_table_borders(m_tbl, style='single', size='4', color='000000')
                m_headers = ['Chủ đề SGK', 'NB', 'TH', 'VD', 'VDC', 'P.I', 'P.II', 'P.III']
                for ci, h in enumerate(m_headers):
                    cell = m_tbl.rows[0].cells[ci]
                    _set_cell_margins(cell, top=25, bottom=25, left=30, right=30)
                    ph = cell.paragraphs[0]
                    ph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    _set_run_font(ph.add_run(h), size_pt=font_size - 2, bold=True)
                totals = {'NB': 0, 'TH': 0, 'VD': 0, 'VDC': 0, 'p1': 0, 'p2': 0, 'p3': 0}
                for r_idx, mr in enumerate(matrix_rows, 1):
                    rc = m_tbl.rows[r_idx].cells
                    vals = [mr['title'], mr['NB'], mr['TH'], mr['VD'], mr['VDC'], mr['p1'], mr['p2'], mr['p3']]
                    for k in totals:
                        totals[k] += mr[k]
                    for ci, v in enumerate(vals):
                        _set_cell_margins(rc[ci], top=20, bottom=20, left=30, right=30)
                        pr = rc[ci].paragraphs[0]
                        pr.alignment = WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else WD_ALIGN_PARAGRAPH.CENTER
                        _set_run_font(pr.add_run(str(v)), size_pt=font_size - 2)
                # Total row
                tr = m_tbl.rows[-1].cells
                t_vals = ['Tổng cộng', totals['NB'], totals['TH'], totals['VD'], totals['VDC'], totals['p1'], totals['p2'], totals['p3']]
                for ci, v in enumerate(t_vals):
                    _set_cell_margins(tr[ci], top=25, bottom=25, left=30, right=30)
                    pr = tr[ci].paragraphs[0]
                    pr.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    _set_run_font(pr.add_run(str(v)), size_pt=font_size - 2, bold=True)


def build_bgd_docx(spec):
    """Build an A4 Microsoft Word (.docx) document strictly formatted to BGD standards."""
    doc = Document()

    font_size = int(spec.get('font_size', 13))
    margin_cm = float(spec.get('margin_cm', 2.5))
    normal = doc.styles['Normal']
    normal.font.name = 'Times New Roman'
    normal.font.size = Pt(font_size)
    rPr = normal.element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.insert(0, rFonts)
    for attr in ('w:ascii', 'w:hAnsi', 'w:cs', 'w:eastAsia'):
        rFonts.set(qn(attr), 'Times New Roman')

    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(margin_cm)
    section.bottom_margin = Cm(margin_cm)
    section.left_margin = Cm(margin_cm)
    section.right_margin = Cm(margin_cm)
    section.footer_distance = Cm(1.2)

    footer_p = section.footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _add_page_number_field(footer_p, font_size=11)

    base_code_str = str(spec.get('exam_code') or '101').strip()
    num_variants = max(1, min(4, int(spec.get('num_variants', 1) or 1)))
    part1_base = deepcopy(spec.get('part1') or [])
    part2_base = deepcopy(spec.get('part2') or [])
    part3_base = deepcopy(spec.get('part3') or [])

    for v_idx in range(num_variants):
        if base_code_str.isdigit():
            v_code = str(int(base_code_str) + v_idx)
        else:
            v_code = base_code_str if v_idx == 0 else f'{base_code_str}-{v_idx + 1}'

        if v_idx == 0:
            p1, p2, p3 = part1_base, part2_base, part3_base
        else:
            p1 = [_shuffle_mcq_options(q) for q in deepcopy(part1_base)]
            random.shuffle(p1)
            p2 = deepcopy(part2_base)
            random.shuffle(p2)
            p3 = deepcopy(part3_base)

        _render_single_variant(doc, spec, v_code, p1, p2, p3, is_first_variant=(v_idx == 0))

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf
