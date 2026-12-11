"""Xuất minh chứng nộp dựa trên file kết quả có sẵn, không tạo số liệu giả.
Chạy tại gốc dự án: python scripts/export_submission_evidence.py
"""
from pathlib import Path
import csv, json
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports'/'submission_evidence'
OUT.mkdir(parents=True,exist_ok=True)
rows=[]
inputs=[
 ('SMS binary Test','reports/text_comparison/text_test_comparison.csv'),
 ('SMS binary Validation','reports/text_comparison/text_validation_comparison.csv'),
 ('URL Test','reports/week9_url_test_comparison.csv'),
 ('URL Validation','reports/url_validation_comparison.csv'),
 ('Robustness SMS','reports/week9_text_robustness_sensitivity.csv'),
 ('Robustness URL','reports/week9_url_robustness_sensitivity.csv'),
 ('SMS 3 lớp','reports/research_snapshot/text_3class_results.json'),
 ('SE đa nhãn','reports/research_snapshot/se_multilabel_results.json')]
for name,relative in inputs:
 f=ROOT/relative
 rows.append({'nhom':name,'tep_nguon':relative,'ton_tai':f.exists(),
              'so_dong_csv':sum(1 for _ in open(f,encoding='utf-8-sig'))-1 if f.exists() and f.suffix=='.csv' else '',
              'ghi_chu':'Không dùng Test để điều chỉnh ngưỡng, alpha hoặc chọn mô hình.'})
with (OUT/'bang_nguon_minh_chung.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
(OUT/'bang_nguon_minh_chung.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
print('Đã xuất:',OUT/'bang_nguon_minh_chung.csv')
for r in rows:print('OK' if r['ton_tai'] else 'MISSING',r['tep_nguon'])
