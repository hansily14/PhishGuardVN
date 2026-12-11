"""Populate p_text_phishing from the independently trained XLM-R three-class model.
Input: a reviewed paired CSV with columns text and sample_id.
This script DOES NOT fabricate URL probabilities or human-reviewed labels.
"""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--csv',required=True)
    p.add_argument('--model-dir',default='research_completion/text_3class/model')
    p.add_argument('--out',required=True)
    p.add_argument('--batch',type=int,default=8)
    args=p.parse_args()
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    import torch
    df=pd.read_csv(args.csv,keep_default_na=False)
    needed={'sample_id','text'}
    if not needed.issubset(df):raise ValueError(f'Thiếu cột: {needed-set(df)}')
    if df.sample_id.duplicated().any():raise ValueError('sample_id trùng')
    if not len(df):raise ValueError('CSV rỗng')
    model_dir=Path(args.model_dir)
    if not model_dir.is_dir():raise FileNotFoundError(f'Checkpoint chưa tồn tại: {model_dir}')
    tokenizer=AutoTokenizer.from_pretrained(str(model_dir))
    model=AutoModelForSequenceClassification.from_pretrained(str(model_dir));model.eval()
    id2label={int(k):v for k,v in model.config.id2label.items()}
    target=[i for i,n in id2label.items() if n=='Phishing/Scam']
    if len(target)!=1 or len(id2label)!=3:
        raise ValueError(f'Checkpoint phải có đúng 3 nhãn với lớp Phishing/Scam: {id2label}')
    probs=[]
    with torch.inference_mode():
        for start in range(0,len(df),args.batch):
            tok=tokenizer(df.text.astype(str).iloc[start:start+args.batch].tolist(),
                          truncation=True,padding=True,max_length=128,return_tensors='pt')
            scores=model(**tok).logits.softmax(dim=-1).cpu().numpy()[:,target[0]]
            probs.extend(scores.tolist())
    df['p_text_phishing']=probs
    path=Path(args.out);path.parent.mkdir(parents=True,exist_ok=True)
    df.to_csv(path,index=False,encoding='utf-8-sig')
    print(f'Đã xuất xác suất văn bản 3 lớp: {path}. Cần bổ sung p_url_phishing từ nhánh URL đúng protocol.')

if __name__=='__main__':main()
