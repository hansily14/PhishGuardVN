from pathlib import Path
import pandas as pd
from collections import Counter
root=Path(__file__).resolve().parents[1]
for target in ['text_3class_labeled.csv','se_gold_labeled.csv']:
    p=root/'data'/'reviewed'/target
    d=pd.read_csv(p,keep_default_na=False)
    print('\n===',target,'===')
    print('Số mẫu:',len(d))
    print('Theo split:',d['split'].value_counts().to_dict())
    print('sample_id trùng:',int(d['sample_id'].duplicated().sum()))
    print('group overlap:',int((d.groupby('group_id')['split'].nunique()>1).sum()))
    if 'label' in d:
        print(pd.crosstab(d['split'],d['label']).to_string())
    else:
        cols=['impersonation','urgency_fear','reward_benefit','sensitive_info','financial_request','link_login_install']
        print('Số mẫu nhãn dương mỗi nhóm:')
        for col in cols:
            print(col, pd.to_numeric(d[col],errors='coerce').sum())
print('\nLưu ý: kiểm tra cấu trúc không chứng minh độ chính xác nhãn.')
