# KẾT QUẢ THỰC NGHIỆM CỐT LÕI

Chỉ ghi các kết quả đọc được từ JSON do chương trình xuất ra.

## Text 3 lớp
- validation: n=248; Macro-F1=0.6152882205513784; Micro-F1=không áp dụng.
  - Legitimate: F1=0.9173, Recall=0.9313, support=131
  - Spam/Advertisement: F1=0.9286, Recall=0.9369, support=111
  - Phishing/Scam: F1=0.0000, Recall=0.0000, support=6
- test: n=241; Macro-F1=0.5862866584056176; Micro-F1=không áp dụng.
  - Legitimate: F1=0.8922, Recall=0.8824, support=136
  - Spam/Advertisement: F1=0.8667, Recall=0.8922, support=102
  - Phishing/Scam: F1=0.0000, Recall=0.0000, support=3

## SE 6 nhãn
- validation: n=103; Macro-F1=0.23016214664944756; Micro-F1=0.6411483253588517.
  - impersonation: F1=0.0000, Recall=0.0000, support=3
  - urgency_fear: F1=0.0000, Recall=0.0000, support=4
  - reward_benefit: F1=0.7723, Recall=0.9070, support=43
  - sensitive_info: F1=0.0000, Recall=0.0000, support=4
  - financial_request: F1=0.0000, Recall=0.0000, support=5
  - link_login_install: F1=0.6087, Recall=0.8750, support=32
- test: n=110; Macro-F1=0.17992009727288516; Micro-F1=0.4818181818181818.
  - impersonation: F1=0.0000, Recall=0.0000, support=1
  - urgency_fear: F1=0.0000, Recall=0.0000, support=10
  - reward_benefit: F1=0.5743, Recall=0.8056, support=36
  - sensitive_info: F1=0.0000, Recall=0.0000, support=4
  - financial_request: F1=0.0000, Recall=0.0000, support=9
  - link_login_install: F1=0.5053, Recall=0.7742, support=31

## Risk Fusion
Kiểm thử tình huống SMS không URL / URL đơn / SMS có URL trong Web. Chưa có bộ Test cặp SMS–URL nhãn phishing độc lập; không kết luận cải thiện F1 từ Fusion.

## Giới hạn
Nhánh SMS ba lớp có rất ít mẫu Phishing/Scam; đánh giá Test lớp này biến động mạnh. Nhãn SE cần được mô tả đúng cách hình thành và mức độ rà soát.
