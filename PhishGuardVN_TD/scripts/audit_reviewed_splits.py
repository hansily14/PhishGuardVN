"""Đối chiếu phân bố nhãn, nhóm và near-duplicate giữa Train/Validation/Test.

Không sửa dữ liệu, không dùng Test để điều chỉnh mô hình/ngưỡng.
Chạy từ gốc dự án: python scripts/audit_reviewed_splits.py
"""
from __future__ import annotations
from pathlib import Path
from collections import Counter
import hashlib, json, re, unicodedata
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'/'reviewed'
OUT=ROOT/'reports'/'audit_reviewed_splits.json'
SPLITS=('train','validation','test')


def normalized(s):
    return re.sub(r'\s+',' ',unicodedata.normalize('NFC',str(s)).strip().casefold())


def near_duplicates(d,cutoff=.88):
    """Cặp gần trùng giữa tập (cosine TF-IDF char 3-5), chỉ dùng để kiểm toán.

    Bản chạy này không tự thay đổi split hoặc gán nhãn; kiểm tra thủ công mọi
    cảnh báo. Ngưỡng 0.88 là giá trị tham khảo theo chuẩn của baseline SMS.
    """
    from sklearn.feature_extraction.text import TfidfVectorizer
    import numpy as np
    text=d['text'].map(normalized)
    if len(text)<2 or not text.str.len().gt(0).any():return {'pairs':{},'examples':{},'threshold':cutoff}
    v=TfidfVectorizer(analyzer='char',ngram_range=(3,5),binary=True,dtype=np.float32)
    x=v.fit_transform(text)
    result={};examples={}
    for i,a in enumerate(SPLITS):
        ia=np.flatnonzero(d['split'].values==a)
        for b in SPLITS[i+1:]:
            ib=np.flatnonzero(d['split'].values==b)
            key=f'{a}__{b}'
            if len(ia)==0 or len(ib)==0:result[key]=0; examples[key]=[];continue
            sim=(x[ia]@x[ib].T).tocoo()
            select=np.where(sim.data>=cutoff)[0]
            result[key]=len(select)
            # Only report sample IDs, never duplicate sensitive message content.
            top=sorted(select,key=lambda j:float(sim.data[j]),reverse=True)[:5]
            examples[key]=[{'sample_a':str(d.iloc[ia[sim.row[j]]]['sample_id']),
                           'sample_b':str(d.iloc[ib[sim.col[j]]]['sample_id']),
                           'cosine_similarity':round(float(sim.data[j]),5)} for j in top]
    return {'threshold':cutoff,'pairs':result,'examples_by_id_only':examples,
            'interpretation':'Các cặp cần rà soát, không khẳng định rò rỉ khi chưa kiểm tra nguồn/nhãn.'}


def audit(filename):
    path=DATA/filename
    d=pd.read_csv(path,keep_default_na=False)
    required={'sample_id','group_id','split','label_status','text'}
    missing=required-set(d.columns)
    if missing:raise ValueError(f'{filename}: thiếu {sorted(missing)}')
    bad_splits=set(d['split'])-set(SPLITS)
    if bad_splits:raise ValueError(f'{filename}: giá trị split không hợp lệ: {bad_splits}')
    tx=d['text'].map(normalized)
    result={'file':filename,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'rows':len(d),'splits':{str(k):int(v) for k,v in d['split'].value_counts().items()},
            'label_status':{str(k):int(v) for k,v in d['label_status'].value_counts().items()},
            'duplicate_sample_ids':int(d['sample_id'].duplicated().sum()),
            'duplicate_normalized_text_total':int(tx.duplicated().sum()),
            'cross_split_group_ids':int((d.groupby('group_id')['split'].nunique()>1).sum()),
            'cross_split_exact_normalized_text':int((d.assign(norm=tx).groupby('norm')['split'].nunique()>1).sum()),
            'near_duplicate_review':near_duplicates(d),
            'limitations':['Không chứng minh nhãn gold hoặc Cohen Kappa','Không xác minh quan hệ 2.991/5.982 chỉ từ CSV đã xử lý']}
    if 'label' in d:
        result['class_counts_by_split']={f'{s} | {label}':int(n) for (s,label),n in d.groupby(['split','label']).size().items()}
    else:
        cols=['impersonation','urgency_fear','reward_benefit','sensitive_info','financial_request','link_login_install']
        result['positive_by_label_and_split']={f'{s} | {c}':int(pd.to_numeric(d.loc[d.split.eq(s),c],errors='coerce').fillna(0).sum()) for s in SPLITS for c in cols if c in d}
    return result


def main():
    result={'audit':'reviewed_dataset_split_consistency','files':[audit('text_3class_labeled.csv'),audit('se_gold_labeled.csv')],
            'source_notes':{'full_dataset.csv':'2.991 mẫu theo tài liệu của chính bộ dữ liệu nguồn (docs/SMS_SOURCE_README.md)',
                            '5982':'Chưa có bản ghi nguồn độc lập trong bộ hồ sơ này; không diễn giải thành số mẫu duy nhất.',
                            'binary_after_cleanup':2436,'three_class_experiment':1736,'se_experiment':700}}
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Audit saved:',OUT)
    for item in result['files']:
        print(item['file'],'rows=',item['rows'],'group overlap=',item['cross_split_group_ids'],
              'near duplicate pairs=',item['near_duplicate_review']['pairs'])

if __name__=='__main__':main()
