import io
import random
from copy import deepcopy
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from app.utils import CURRICULUM_TIN11, SYSTEM_QUESTION_BANK

# ==============================================================================
# EXAM PRESETS (CHUẨN CẤU TRÚC BỘ GIÁO DỤC & ĐÀO TẠO — GDPT 2018 / 2025)
# ==============================================================================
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

# Mapping from legacy topic code ('A','C','F','E') to SGK topic_num + lesson_num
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

# Additional MCQ questions to guarantee rich coverage of ALL 7 Topics & 31 Lessons
_EXTRA_MCQ_RAW = [
    # Topic 1 (Lessons 2, 4, 5)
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
    ('x1_5a', 1, 5, 'NB', 'Kết nối không dây tầm ngắn thường dùng để ghép nối tai nghe, chuột với máy tính là gì?',
     'Bluetooth', 'Cổng VGA', 'Cổng PS/2', 'Cáp đồng trục', 'A'),

    # Topic 2 (Lessons 6, 7, 8)
    ('x2_8a', 2, 8, 'TH', 'Trong Gmail, tính năng nào cho phép tự động gắn nhãn hoặc chuyển thư đến đúng thư mục theo tiêu chí?',
     'Bộ lọc (Filter)', 'Chữ ký số', 'Thùng rác', 'Gửi ẩn danh', 'A'),
    ('x2_8b', 2, 8, 'NB', 'Khi gửi thư điện tử cho nhiều người nhưng muốn ẩn danh sách địa chỉ người nhận với nhau, ta dùng trường nào?',
     'Bcc', 'To', 'Cc', 'Subject', 'A'),
    ('x2_7a', 2, 7, 'TH', 'Toán tử nào trên máy tìm kiếm giúp loại trừ kết quả có chứa một từ không mong muốn?',
     'Dấu trừ (-) đặt sát trước từ khóa', 'Dấu cộng (+)', 'Dấu chấm hỏi (?)', 'Dấu phần trăm (%)', 'A'),

    # Topic 3 (Lesson 9)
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

    # Topic 4 (Lessons 10, 11, 12, 13, 15)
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
    ('x4_15a', 4, 15, 'TH', 'Biện pháp nào giúp phục hồi dữ liệu nhanh chóng khi ổ cứng máy chủ CSDL gặp sự cố hỏng hóc?',
     'Sao lưu dự phòng (Backup) định kỳ sang thiết bị/đám mây khác',
     'Tắt tường lửa mạng',
     'Cấp quyền quản trị cho toàn bộ người dùng',
     'Xóa toàn bộ nhật ký hệ thống (Log)', 'A'),
    ('x4_15b', 4, 15, 'NB', 'Trong bảo mật hệ CSDL, việc quy định tài khoản nào được phép SELECT, INSERT hay DELETE gọi là gì?',
     'Phân quyền truy cập', 'Chống phân mảnh', 'Nén dữ liệu', 'Chuẩn hóa font chữ', 'A'),

    # Topic 5 (Lesson 16)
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

    # Topic 6 (Lessons 17..24)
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
    ('x6_24a', 6, 24, 'NB', 'Khi sao lưu CSDL bằng công cụ Export trong HeidiSQL, tệp kịch bản xuất ra thường có phần mở rộng là gì?',
     '.sql', '.mp4', '.xcf', '.pptx', 'A'),

    # Topic 7 (Lessons 26, 28, 31)
    ('x7_26a', 7, 26, 'NB', 'Trong GIMP, công cụ Fuzzy Select (Cây đũa thần) dùng để tạo vùng chọn theo tiêu chí nào?',
     'Các điểm ảnh liền kề có màu sắc tương đồng nhau',
     'Vẽ đường tròn hoàn hảo',
     'Cắt bỏ âm thanh trong video',
     'Tạo bảng cơ sở dữ liệu', 'A'),
    ('x7_26b', 7, 26, 'TH', 'Để tăng độ rực rỡ màu sắc cho bức ảnh trong GIMP, ta điều chỉnh thông số nào trong hộp thoại Hue-Saturation?',
     'Saturation (Độ bão hòa)', 'Opacity', 'Font Size', 'Frame Rate', 'A'),
    ('x7_28a', 7, 28, 'TH', 'Trong GIMP, để tạo ảnh động dạng .gif, mỗi khung hình (frame) chuyển động được đặt ở đâu?',
     'Trên từng lớp ảnh (Layer) riêng biệt theo thứ tự từ dưới lên trên',
     'Trong tệp văn bản .docx',
     'Trên thanh địa chỉ trình duyệt',
     'Trong bảng khóa chính SQL', 'A'),
    ('x7_31a', 7, 31, 'TH', 'Bước đầu tiên quan trọng khi thực hiện dự án làm phim hoạt hình ngắn là gì?',
     'Xây dựng ý tưởng, viết kịch bản phân cảnh và chuẩn bị tư liệu nhân vật – bối cảnh',
     'Xuất thẳng tệp .mp4 khi chưa có ảnh',
     'Xóa toàn bộ lớp âm thanh nền',
     'Tắt phần mềm biên tập video', 'A'),
]

# Part II True/False topic/lesson tags for existing SYSTEM_QUESTION_BANK TF items
_TF_LESSON_MAP = {
    'tf_common_1': (1, 3, 'TH'),
    'tf_common_2': (2, 6, 'TH'),
    'tf_common_3': (4, 11, 'TH'),
    'tf_common_4': (3, 9, 'TH'),
    'tf_cs_1': (1, 4, 'VD'),
    'tf_cs_2': (4, 14, 'VD'),
    'tf_cs_3': (6, 23, 'VD'),
    'tf_ict_1': (6, 18, 'TH'),
    'tf_ict_2': (7, 27, 'TH'),
    'tf_ict_3': (7, 30, 'VD'),
}

# Part III: Essay / Short-Answer Questions (Tự luận / Trả lời ngắn) covering Topics 1..7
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
        'id': 'es_6', 'topic_num': 4, 'lesson_num': 14, 'level': 'VD',
        'content': 'Cho bảng HOC_SINH(ma_hs, ho_ten, lop, diem_tin). Viết câu lệnh SQL thực hiện các yêu cầu sau:\n   a) Lấy danh sách ho_ten, diem_tin của các học sinh lớp "11A1" có diem_tin >= 8.0, sắp xếp theo diem_tin giảm dần.\n   b) Cập nhật diem_tin thành 9.0 cho học sinh có ma_hs = "HS05".',
        'answer_guide': 'a) SELECT ho_ten, diem_tin FROM HOC_SINH WHERE lop = \'11A1\' AND diem_tin >= 8.0 ORDER BY diem_tin DESC;\nb) UPDATE HOC_SINH SET diem_tin = 9.0 WHERE ma_hs = \'HS05\';'
    },
    {
        'id': 'es_7', 'topic_num': 5, 'lesson_num': 16, 'level': 'NB',
        'content': 'Trình bày 03 nhiệm vụ chính của Nhà quản trị cơ sở dữ liệu (DBA) và cho biết vì sao nghề này ngày càng có nhu cầu nhân lực cao trong chuyển đổi số.',
        'answer_guide': '3 nhiệm vụ chính: (1) Thiết kế, cài đặt và tối ưu hiệu năng CSDL; (2) Quản lí phân quyền, bảo mật dữ liệu; (3) Sao lưu dự phòng và phục hồi khi có sự cố. Nhu cầu cao do mọi doanh nghiệp/tổ chức đều vận hành dựa trên dữ liệu lớn.'
    },
    {
        'id': 'es_8', 'topic_num': 6, 'lesson_num': 23, 'level': 'VD',
        'content': 'Cho 2 bảng trong CSDL Quản lí âm nhạc: ca_si(idCasi, tenCasi) và ban_thu_am(idBanthuam, tenBannhac, idCasi). Viết câu lệnh SQL dùng INNER JOIN để hiển thị tenBannhac và tenCasi tương ứng, đồng thời trình bày cách sao lưu CSDL này ra tệp .sql.',
        'answer_guide': 'SELECT b.tenBannhac, c.tenCasi FROM ban_thu_am b INNER JOIN ca_si c ON b.idCasi = c.idCasi;\nSao lưu: dùng công cụ Export Database as SQL trong HeidiSQL (hoặc mysqldump) chọn cấu trúc + dữ liệu và lưu thành tệp .sql.'
    },
    {
        'id': 'es_9', 'topic_num': 7, 'lesson_num': 27, 'level': 'TH',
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


def _pick_balanced(pool, count, selected_lessons, selected_topics):
    """Prioritize exact selected_lessons, then selected_topics, then fallback to fill count cleanly."""
    if count <= 0:
        return []

    lesson_set = set(selected_lessons or [])
    topic_set = set(selected_topics or [])

    tier1 = [q for q in pool if q.get('lesson_num') in lesson_set] if lesson_set else []
    tier2 = [
        q for q in pool
        if q not in tier1 and (not topic_set or q.get('topic_num') in topic_set)
    ]
    tier3 = [q for q in pool if q not in tier1 and q not in tier2]

    random.shuffle(tier1)
    random.shuffle(tier2)
    random.shuffle(tier3)

    ordered = tier1 + tier2 + tier3
    picked = ordered[:count]
    return deepcopy(picked)


def generate_bgd_exam(payload, db_questions=None):
    """Generate a structured BGD exam specification (Part I, Part II, Part III) + matrix stats."""
    mcq_pool, tf_pool, essay_pool = get_full_builder_banks()

    # Optional: include teacher's own DB questions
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
        # Derive topics from selected lessons
        for topic in CURRICULUM_TIN11:
            if any(l[0] in selected_lessons for l in topic['lessons']):
                selected_topics.append(topic['topic_num'])
    if not selected_topics:
        selected_topics = [1, 2, 3, 4, 5, 6, 7]

    part1_count = max(0, min(40, int(payload.get('part1_count', 12) or 0)))
    part2_count = max(0, min(10, int(payload.get('part2_count', 4) or 0)))
    part3_count = max(0, min(6, int(payload.get('part3_count', 2) or 0)))

    part1_pts = float(payload.get('part1_pts', 0.25) or 0.25)
    part2_pts = float(payload.get('part2_pts', 1.0) or 1.0)
    part3_pts = float(payload.get('part3_pts', 1.5) or 1.5)

    part1 = [_shuffle_mcq_options(q) for q in _pick_balanced(mcq_pool, part1_count, selected_lessons, selected_topics)]
    for q in part1:
        q['points'] = part1_pts

    part2 = _pick_balanced(tf_pool, part2_count, selected_lessons, selected_topics)
    for q in part2:
        q['points'] = part2_pts

    part3 = _pick_balanced(essay_pool, part3_count, selected_lessons, selected_topics)
    for q in part3:
        q['points'] = part3_pts

    total_points = round(
        len(part1) * part1_pts + len(part2) * part2_pts + len(part3) * part3_pts, 2
    )

    # Topic breakdown matrix
    topic_titles = {t['topic_num']: t['title'] for t in CURRICULUM_TIN11}
    matrix = {}
    for q in part1:
        tn = q.get('topic_num', 0)
        row = matrix.setdefault(tn, {'topic_num': tn, 'title': topic_titles.get(tn, 'Câu hỏi ngân hàng GV'), 'p1': 0, 'p2': 0, 'p3': 0})
        row['p1'] += 1
    for q in part2:
        tn = q.get('topic_num', 0)
        row = matrix.setdefault(tn, {'topic_num': tn, 'title': topic_titles.get(tn, 'Câu hỏi ngân hàng GV'), 'p1': 0, 'p2': 0, 'p3': 0})
        row['p2'] += 1
    for q in part3:
        tn = q.get('topic_num', 0)
        row = matrix.setdefault(tn, {'topic_num': tn, 'title': topic_titles.get(tn, 'Câu hỏi ngân hàng GV'), 'p1': 0, 'p2': 0, 'p3': 0})
        row['p3'] += 1

    exam_type_id = str(payload.get('exam_type') or 'gk1')
    preset = next((e for e in EXAM_TYPES if e['id'] == exam_type_id), EXAM_TYPES[1])

    return {
        'school_department': (payload.get('school_department') or 'SỞ GIÁO DỤC VÀ ĐÀO TẠO').strip(),
        'school_name': (payload.get('school_name') or 'TRƯỜNG THPT CHUYÊN TIN HỌC').strip(),
        'exam_type': exam_type_id,
        'exam_header_title': (payload.get('exam_header_title') or preset['header_title']).strip().upper(),
        'subject_name': (payload.get('subject_name') or 'TIN HỌC 11 (Định hướng Tin học ứng dụng)').strip(),
        'school_year': (payload.get('school_year') or '2025 - 2026').strip(),
        'duration_minutes': max(5, min(180, int(payload.get('duration_minutes', preset['duration']) or 45))),
        'exam_code': str(payload.get('exam_code') or '101').strip()[:10] or '101',
        'num_variants': max(1, min(4, int(payload.get('num_variants', 1) or 1))),
        'margin_cm': max(1.0, min(3.5, float(payload.get('margin_cm', 2.5) or 2.5))),
        'font_size': max(11, min(14, int(payload.get('font_size', 13) or 13))),
        'include_answer_key': bool(payload.get('include_answer_key', True)),
        'part1_pts': part1_pts,
        'part2_pts': part2_pts,
        'part3_pts': part3_pts,
        'total_points': total_points,
        'part1': part1,
        'part2': part2,
        'part3': part3,
        'matrix': sorted(matrix.values(), key=lambda x: x['topic_num']),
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
    """Insert dynamic OOXML 'Trang X / Y' page counter in footer."""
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

    # Left column: Department + School + underline + Official Stamp note
    p = c_left.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run((spec.get('school_department') or 'SỞ GIÁO DỤC VÀ ĐÀO TẠO').upper())
    _set_run_font(r, size_pt=font_size - 1, bold=False)

    p2 = c_left.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.space_after = Pt(2)
    r2 = p2.add_run((spec.get('school_name') or 'TRƯỜNG THPT').upper())
    _set_run_font(r2, size_pt=font_size - 1, bold=True)

    p3 = c_left.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p3.paragraph_format.space_after = Pt(4)
    r3 = p3.add_run('——————————')
    _set_run_font(r3, size_pt=10, bold=False)

    p4 = c_left.add_paragraph()
    p4.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p4.paragraph_format.space_after = Pt(0)
    r4 = p4.add_run('ĐỀ CHÍNH THỨC')
    _set_run_font(r4, size_pt=font_size - 1, bold=True)

    # Right column: Exam Title + School Year + Subject + Duration + Code Box
    rp = c_right.paragraphs[0]
    rp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rp.paragraph_format.space_after = Pt(2)
    rr = rp.add_run((spec.get('exam_header_title') or 'ĐỀ KIỂM TRA ĐỊNH KỲ').upper())
    _set_run_font(rr, size_pt=font_size, bold=True)

    rp2 = c_right.add_paragraph()
    rp2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rp2.paragraph_format.space_after = Pt(2)
    rr2 = rp2.add_run(f"NĂM HỌC {spec.get('school_year', '2025 - 2026')}")
    _set_run_font(rr2, size_pt=font_size - 1, bold=True)

    rp3 = c_right.add_paragraph()
    rp3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rp3.paragraph_format.space_after = Pt(2)
    rr3 = rp3.add_run(f"Môn: {spec.get('subject_name', 'TIN HỌC 11')}")
    _set_run_font(rr3, size_pt=font_size - 1, bold=True)

    rp4 = c_right.add_paragraph()
    rp4.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rp4.paragraph_format.space_after = Pt(4)
    rr4 = rp4.add_run(f"Thời gian làm bài: {spec.get('duration_minutes', 45)} phút, không kể thời gian phát đề")
    _set_run_font(rr4, size_pt=font_size - 1, italic=True)

    # Framed Exam Code Box inside right cell
    code_tbl = c_right.add_table(rows=1, cols=1)
    code_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(code_tbl, style='single', size='6', color='000000')
    code_cell = code_tbl.rows[0].cells[0]
    code_cell.width = Cm(3.6)
    _set_cell_margins(code_cell, top=35, bottom=35, left=80, right=80)
    cp = code_cell.paragraphs[0]
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_after = Pt(0)
    cr = cp.add_run(f"Mã đề thi: {variant_code}")
    _set_run_font(cr, size_pt=font_size - 1, bold=True)

    # 2. STUDENT INFO LINE
    p_stu = _add_p(doc, space_before=8, space_after=6, size_pt=font_size)
    r_s1 = p_stu.add_run('Họ và tên thí sinh: ')
    _set_run_font(r_s1, size_pt=font_size, bold=True)
    r_s2 = p_stu.add_run('.....................................................................  ')
    _set_run_font(r_s2, size_pt=font_size)
    r_s3 = p_stu.add_run('Số báo danh: ')
    _set_run_font(r_s3, size_pt=font_size, bold=True)
    r_s4 = p_stu.add_run('......................')
    _set_run_font(r_s4, size_pt=font_size)

    # 3. PART I — MULTIPLE CHOICE
    if part1:
        p1_total = round(len(part1) * float(spec.get('part1_pts', 0.25)), 2)
        p_h1 = _add_p(doc, space_before=6, space_after=4, size_pt=font_size)
        r_h1 = p_h1.add_run(f'PHẦN I. Câu trắc nghiệm nhiều phương án lựa chọn ({p1_total:g} điểm). ')
        _set_run_font(r_h1, size_pt=font_size, bold=True)
        r_h1b = p_h1.add_run(
            f'Thí sinh trả lời từ câu 1 đến câu {len(part1)}. Mỗi câu hỏi thí sinh chỉ chọn một phương án.'
        )
        _set_run_font(r_h1b, size_pt=font_size, italic=True)

        for idx, q in enumerate(part1, 1):
            pq = _add_p(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=4, space_after=2, size_pt=font_size)
            rq_num = pq.add_run(f'Câu {idx}: ')
            _set_run_font(rq_num, size_pt=font_size, bold=True)
            rq_txt = pq.add_run(q.get('content', '').strip())
            _set_run_font(rq_txt, size_pt=font_size)

            opts = [
                ('A', (q.get('option_a') or '').strip()),
                ('B', (q.get('option_b') or '').strip()),
                ('C', (q.get('option_c') or '').strip()),
                ('D', (q.get('option_d') or '').strip()),
            ]
            max_len = max(len(t) for _, t in opts)

            # Smart BGD option alignment: 4-col if short, 2x2 if medium, 1-col if long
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
                    rk = op.add_run(f'{k}. ')
                    _set_run_font(rk, size_pt=font_size, bold=True)
                    rt = op.add_run(txt)
                    _set_run_font(rt, size_pt=font_size)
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
                    rk = op.add_run(f'{k}. ')
                    _set_run_font(rk, size_pt=font_size, bold=True)
                    rt = op.add_run(txt)
                    _set_run_font(rt, size_pt=font_size)
            else:
                for k, txt in opts:
                    op = _add_p(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=0, space_after=1.5,
                                size_pt=font_size, left_indent_cm=0.5)
                    rk = op.add_run(f'{k}. ')
                    _set_run_font(rk, size_pt=font_size, bold=True)
                    rt = op.add_run(txt)
                    _set_run_font(rt, size_pt=font_size)

    # 4. PART II — TRUE / FALSE 4-STATEMENT (CHUẨN BGD 2025)
    if part2:
        p2_total = round(len(part2) * float(spec.get('part2_pts', 1.0)), 2)
        p_h2 = _add_p(doc, space_before=8, space_after=4, size_pt=font_size)
        r_h2 = p_h2.add_run(f'PHẦN II. Câu trắc nghiệm đúng sai ({p2_total:g} điểm). ')
        _set_run_font(r_h2, size_pt=font_size, bold=True)
        r_h2b = p_h2.add_run(
            f'Thí sinh trả lời từ câu 1 đến câu {len(part2)}. Trong mỗi ý a), b), c), d) ở mỗi câu, thí sinh chọn đúng hoặc sai.'
        )
        _set_run_font(r_h2b, size_pt=font_size, italic=True)

        for idx, q in enumerate(part2, 1):
            pq = _add_p(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=4, space_after=2, size_pt=font_size)
            rq_num = pq.add_run(f'Câu {idx}: ')
            _set_run_font(rq_num, size_pt=font_size, bold=True)
            rq_txt = pq.add_run(q.get('content', '').strip())
            _set_run_font(rq_txt, size_pt=font_size)

            for code, field in (('a', 'option_a'), ('b', 'option_b'), ('c', 'option_c'), ('d', 'option_d')):
                op = _add_p(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=0, space_after=1.5,
                            size_pt=font_size, left_indent_cm=0.5)
                rk = op.add_run(f'{code}) ')
                _set_run_font(rk, size_pt=font_size, bold=True)
                rt = op.add_run((q.get(field) or '').strip())
                _set_run_font(rt, size_pt=font_size)

    # 5. PART III — ESSAY / SHORT ANSWER (OPTIONAL)
    if part3:
        p3_total = round(len(part3) * float(spec.get('part3_pts', 1.5)), 2)
        p_h3 = _add_p(doc, space_before=8, space_after=4, size_pt=font_size)
        r_h3 = p_h3.add_run(f'PHẦN III. Tự luận ({p3_total:g} điểm). ')
        _set_run_font(r_h3, size_pt=font_size, bold=True)
        r_h3b = p_h3.add_run('Thí sinh trình bày lời giải chi tiết vào giấy làm bài.')
        _set_run_font(r_h3b, size_pt=font_size, italic=True)

        for idx, q in enumerate(part3, 1):
            pts = float(q.get('points') or spec.get('part3_pts', 1.5))
            pq = _add_p(doc, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=4, space_after=3, size_pt=font_size)
            rq_num = pq.add_run(f'Câu {idx} ({pts:g} điểm): ')
            _set_run_font(rq_num, size_pt=font_size, bold=True)
            rq_txt = pq.add_run(q.get('content', '').strip())
            _set_run_font(rq_txt, size_pt=font_size)

    # 6. EXAM END FOOTER
    _add_p(doc, '------------------ HẾT ------------------', align=WD_ALIGN_PARAGRAPH.CENTER,
           bold=True, size_pt=font_size, space_before=10, space_after=4)
    _add_p(doc, 'Thí sinh không được sử dụng tài liệu. Cán bộ coi thi không giải thích gì thêm.',
           align=WD_ALIGN_PARAGRAPH.CENTER, italic=True, size_pt=font_size - 1, space_after=4)

    # 7. ANSWER KEY & GRADING RUBRIC (NEW PAGE)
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


def build_bgd_docx(spec):
    """Build an A4 Microsoft Word (.docx) document strictly formatted to BGD standards."""
    doc = Document()

    # Configure default Normal style to Times New Roman, 13pt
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

    # Configure A4 page size (21.0 x 29.7 cm) & 2.5 cm margins
    section = doc.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(margin_cm)
    section.bottom_margin = Cm(margin_cm)
    section.left_margin = Cm(margin_cm)
    section.right_margin = Cm(margin_cm)
    section.footer_distance = Cm(1.2)

    # Automatic page numbers in footer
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
