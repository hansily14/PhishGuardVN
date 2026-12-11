"""Chuyển nhãn đã có thành schema huấn luyện Tuần 11.
Không dùng review_status/reviewer; chỉ kiểm tra dữ liệu hiện hữu, nhãn và split.
Không biến nhãn nguồn nhị phân/nhãn yếu thành nhãn chuẩn.
"""
import argparse
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
Q = ROOT / 'data' / 'review_queue'
D = ROOT / 'data' / 'reviewed'
LABELS = {'Legitimate':'Legitimate','Spam/Advertisement':'Spam/Advertisement',
          'Phishing/Scam':'Phishing/Scam','Spam_Advertisement':'Spam/Advertisement',
          'Phishing_Scam':'Phishing/Scam'}
SE_IN = ['reviewed_impersonation','reviewed_urgency_fear','reviewed_reward_benefit',
         'reviewed_sensitive_info_request','reviewed_financial_transaction','reviewed_link_login_app_action']
SE_OUT = ['impersonation','urgency_fear','reward_benefit','sensitive_info','financial_request','link_login_install']

def load(filename, cols):
    p = Q / filename
    if not p.exists(): raise FileNotFoundError(f'Thiếu file: {p}')
    d = pd.read_csv(p, encoding='utf-8-sig', keep_default_na=False)
    missing = set(cols)-set(d.columns)
    if missing: raise ValueError(f'{filename} thiếu cột {sorted(missing)}')
    return d

def validate(d, need_three_classes=False):
    if d.empty: raise ValueError('Không có dòng với nhãn hợp lệ')
    if d.sample_id.astype(str).str.strip().eq('').any() or d.sample_id.duplicated().any():
        raise ValueError('message_id thiếu/trùng')
    if d.text.astype(str).str.strip().eq('').any():raise ValueError('Có SMS rỗng')
    if d.group_id.astype(str).str.strip().eq('').any():raise ValueError('Có group rỗng')
    if not d.split.isin(['train','validation','test']).all():raise ValueError('Split chỉ nhận train/validation/test')
    grp=d.groupby('group_id')['split'].nunique()
    if grp.gt(1).any():raise ValueError('Rò rỉ group qua split, ví dụ: '+str(grp[grp.gt(1)].index.tolist()[:5]))
    if need_three_classes:
        for split in ['train','validation','test']:
            classes=set(d.loc[d.split.eq(split),'label'])
            if classes!=set(LABELS.values()):
                raise ValueError(f'{split} thiếu lớp: {set(LABELS.values()) - classes}')

def convert_text():
    a=load('MAU_GAN_NHAN_SMS_3_LOP_CAN_RA_SOAT.csv',
        ['message_id','group','split','message','reviewed_3class_label'])
    a['label']=a.reviewed_3class_label.astype(str).str.strip().map(LABELS)
    n0=len(a); a=a.loc[a.label.notna()].copy()
    d=pd.DataFrame({'sample_id':a.message_id,'group_id':a.group.astype(str),
        'split':a.split,'label_status':'provided','text':a.message,'label':a.label})
    validate(d,True)
    D.mkdir(parents=True,exist_ok=True)
    dest=D/'text_3class_labeled.csv';d.to_csv(dest,index=False,encoding='utf-8-sig')
    print(f'Text: {len(d)}/{n0} dòng có nhãn hợp lệ, {n0-len(d)} dòng chưa đủ nhãn; xuất {dest}')
    print(pd.crosstab(d.split,d.label).to_string())

def convert_se():
    a=load('MAU_RA_SOAT_6_NHAN_SOCIAL_ENGINEERING.csv',
        ['message_id','group','split','message']+SE_IN)
    values=a[SE_IN].apply(lambda c:pd.to_numeric(c,errors='coerce'))
    ok=values.isin([0,1]).all(axis=1)
    n0=len(a); a=a.loc[ok].copy();values=values.loc[ok]
    d=pd.DataFrame({'sample_id':a.message_id,'group_id':a.group.astype(str),
        'split':a.split,'label_status':'provided','text':a.message})
    for src,dst in zip(SE_IN,SE_OUT):d[dst]=values[src].astype(int)
    validate(d)
    for target in SE_OUT:
        if d.loc[d.split.eq('train'),target].nunique()<2:
            raise ValueError(f'Train thiếu ví dụ 0/1 cho {target}')
    D.mkdir(parents=True,exist_ok=True)
    dest=D/'se_gold_labeled.csv';d.to_csv(dest,index=False,encoding='utf-8-sig')
    print(f'SE: {len(d)}/{n0} dòng có đủ sáu nhãn 0/1; xuất {dest}')
    print(d.groupby('split').size().to_string())

def fusion_candidates():
    a=load('MAU_RA_SOAT_CAP_SMS_URL_VALIDATION.csv',
           ['message_id','split','message','url_extracted_from_message','reviewed_phishing_label'])
    has=a.url_extracted_from_message.astype(str).str.strip().ne('')
    # Trích xuất để rà soát, chưa coi là bằng chứng nhãn phishing hoặc Test.
    a=a.loc[has].copy()
    a['url_present_in_message']=a.apply(lambda r:str(r.url_extracted_from_message).strip() in str(r.message),axis=1)
    D.mkdir(parents=True,exist_ok=True)
    dest=D/'fusion_validation_candidates_NOT_GOLD.csv'
    a.to_csv(dest,index=False,encoding='utf-8-sig')
    print(f'Fusion: {len(a)} ứng viên có URL; {int(a.url_present_in_message.sum())} URL tìm thấy nguyên văn trong tin nhắn.')
    print('Chỉ có Validation, chưa đủ cặp có nhãn/phishing probabilities/Test; không tạo sms_url_paired_gold.csv')
    print('Đã lưu:',dest)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for flag in ['all','text','se','fusion']:parser.add_argument('--'+flag,action='store_true')
    args=parser.parse_args()
    if not any(vars(args).values()):parser.error('Dùng --all hoặc --text/--se/--fusion')
    if args.all or args.text:convert_text()
    if args.all or args.se:convert_se()
    if args.all or args.fusion:fusion_candidates()
