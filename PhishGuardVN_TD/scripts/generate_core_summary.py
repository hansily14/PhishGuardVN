import json
from pathlib import Path
root=Path.cwd()
reports=[('Text 3 lớp',root/'research_completion_weighted/reports/text_3class_results.json'),('SE 6 nhãn',root/'research_completion_se/reports/se_multilabel_results.json')]
lines=['# KẾT QUẢ THỰC NGHIỆM CỐT LÕI', '', 'Chỉ ghi các kết quả đọc được từ JSON do chương trình xuất ra.']
for name,p in reports:
    lines+=['',f'## {name}']
    if not p.exists():
        lines+=['Chưa có JSON kết quả.'];continue
    r=json.loads(p.read_text(encoding='utf-8'))
    for stage in ['validation','test']:
        o=r.get(stage)
        if not o: lines += [f'- {stage}: chưa đánh giá.'];continue
        metric=o.get('macro_f1')
        micro=o.get('micro_f1')
        lines += [f'- {stage}: n={o.get("n")}; Macro-F1={metric if metric is not None else "chưa có"}; Micro-F1={micro if micro is not None else "không áp dụng"}.']
        if 'by_class' in o:
            for cl,vals in o['by_class'].items(): lines += [f'  - {cl}: F1={vals["f1"]:.4f}, Recall={vals["recall"]:.4f}, support={vals["support"]}']
        if 'by_label' in o:
            for cl,vals in o['by_label'].items(): lines += [f'  - {cl}: F1={vals["f1"]:.4f}, Recall={vals["recall"]:.4f}, support={vals["support"]}']
lines += ['', '## Risk Fusion', 'Kiểm thử tình huống SMS không URL / URL đơn / SMS có URL trong Web. Chưa có bộ Test cặp SMS–URL nhãn phishing độc lập; không kết luận cải thiện F1 từ Fusion.', '', '## Giới hạn', 'Nhánh SMS ba lớp có rất ít mẫu Phishing/Scam; đánh giá Test lớp này biến động mạnh. Nhãn SE cần được mô tả đúng cách hình thành và mức độ rà soát.']
p=root/'KET_QUA_COT_LOI_TU_JSON.md';p.write_text('\n'.join(lines)+'\n',encoding='utf-8');print('Đã tạo:',p)
