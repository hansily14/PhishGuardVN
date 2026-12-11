"""PhishGuardVN — controlled research completion for tri-class, six-label SE and paired Fusion.
Inputs must have valid class labels, split and group separation. Nothing edits the existing web models.
Examples: python scripts/complete_research.py text --csv data/reviewed/text_3class_labeled.csv --train
          python scripts/complete_research.py se --csv data/reviewed/se_gold_labeled.csv --train
          python scripts/complete_research.py fusion --csv data/reviewed/sms_url_paired_gold.csv
"""
from __future__ import annotations
import argparse, json, platform, random, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import (accuracy_score, precision_recall_fscore_support,
                             f1_score, confusion_matrix, average_precision_score,
                             roc_auc_score, brier_score_loss)

SE_COLS = ['impersonation','urgency_fear','reward_benefit','sensitive_info','financial_request','link_login_install']
TEXT_LABELS = ['Legitimate','Spam/Advertisement','Phishing/Scam']
SEED = 42


def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding='utf-8')


def validate_table(csv: str, required: list[str], classes: list[str]|None=None):
    path=Path(csv)
    if not path.is_file():
        raise FileNotFoundError(f'Thiếu dữ liệu đã gán nhãn: {path}. Không tự tạo nhãn giả. Xem templates/.')
    data=pd.read_csv(path, keep_default_na=False)
    absent=set(required)-set(data.columns)
    if absent: raise ValueError(f'Thiếu các cột: {sorted(absent)}')
    if not len(data): raise ValueError('CSV rỗng. Cần gán nhãn và rà soát thủ công trước.')
    if data.sample_id.astype(str).str.strip().eq('').any() or data.sample_id.duplicated().any():
        raise ValueError('sample_id phải duy nhất, không rỗng')
    if not data.split.isin(['train','validation','test']).all():
        raise ValueError('split chỉ gồm train, validation, test')
    if not set(['train','validation','test']).issubset(set(data.split)):
        raise ValueError('Cần cả train/validation/test trước khi báo cáo kết quả cuối')
    group_splits=data.groupby('group_id')['split'].nunique()
    if (group_splits>1).any():
        raise ValueError(f'Rò rỉ group_id qua nhiều split: {group_splits[group_splits>1].index.tolist()[:5]}')
    if classes:
        if not data.label.isin(classes).all():
            raise ValueError(f'label phải thuộc {classes}')
        for s in ['train','validation','test']:
            if set(data.loc[data.split==s,'label']) != set(classes):
                raise ValueError(f'{s} phải có đủ {classes} để báo cáo chỉ số theo lớp')
    return data


def txt_metrics(y,pred,labels=TEXT_LABELS):
    pr,re,f1,s=precision_recall_fscore_support(y,pred,labels=labels,zero_division=0)
    return {'n':len(y),'accuracy':float(accuracy_score(y,pred)),
            'macro_f1':float(f1_score(y,pred,labels=labels,average='macro',zero_division=0)),
            'weighted_f1':float(f1_score(y,pred,labels=labels,average='weighted',zero_division=0)),
            'confusion_matrix':confusion_matrix(y,pred,labels=labels).tolist(),
            'by_class':{name:{'precision':float(pr[i]),'recall':float(re[i]),
                'f1':float(f1[i]),'support':int(s[i])} for i,name in enumerate(labels)}}


def multi_metrics(y_true, prob, th):
    pred=(prob>=th[None,:]).astype(int)
    pr,re,f1,s=precision_recall_fscore_support(y_true,pred,average=None,zero_division=0)
    return {'n':len(y_true),'micro_f1':float(f1_score(y_true,pred,average='micro',zero_division=0)),
        'macro_f1':float(f1_score(y_true,pred,average='macro',zero_division=0)),
        'exact_match_accuracy':float(np.all(pred==y_true,axis=1).mean()),
        'by_label':{name:{'precision':float(pr[i]),'recall':float(re[i]),'f1':float(f1[i]),
                 'support':int(s[i]),'threshold':float(th[i])} for i,name in enumerate(SE_COLS)}}



def frozen_test_text(args, data):
    """Evaluate on Test once using an already saved checkpoint and locked Validation selection."""
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    import torch
    out=Path(args.out); folder=out/'text_3class'/'model'
    rp=out/'reports'/'text_3class_results.json'
    if not folder.is_dir() or not rp.exists():
        raise FileNotFoundError('Chưa có model + Validation JSON được lưu; chạy --train trước')
    result=json.loads(rp.read_text(encoding='utf-8'))
    if result.get('test_evaluated'):
        raise RuntimeError('Test đã được đánh giá trong JSON. Không chạy lại để tinh chỉnh theo Test.')
    tok=AutoTokenizer.from_pretrained(str(folder))
    model=AutoModelForSequenceClassification.from_pretrained(str(folder)); model.eval()
    if len(model.config.id2label)!=3:
        raise ValueError('Checkpoint không phải bộ phân loại ba lớp')
    pred=[]
    test=data[data.split.eq('test')]
    with torch.inference_mode():
        for start in range(0,len(test),args.batch):
            batch=test.text.astype(str).iloc[start:start+args.batch].tolist()
            x=tok(batch,truncation=True,padding=True,max_length=args.max_length,return_tensors='pt')
            ids=model(**x).logits.argmax(dim=-1).tolist()
            pred.extend(model.config.id2label[int(i)] for i in ids)
    result['test']=txt_metrics(test.label.tolist(),pred)
    result['test_evaluated']=True
    save_json(rp,result)
    print('Text Test độc lập đã hoàn tất:',rp)


def frozen_test_se(args, data):
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    import torch
    out=Path(args.out); folder=out/'se_multilabel'/'model'
    rp=out/'reports'/'se_multilabel_results.json'
    if not folder.is_dir() or not rp.exists():
        raise FileNotFoundError('Chưa có model + Validation JSON được lưu; chạy --train trước')
    result=json.loads(rp.read_text(encoding='utf-8'))
    if result.get('test_evaluated'):
        raise RuntimeError('Test đã được đánh giá. Không chạy lại để tinh chỉnh.')
    thresholds=np.asarray(result['thresholds'],dtype=float)
    tok=AutoTokenizer.from_pretrained(str(folder))
    model=AutoModelForSequenceClassification.from_pretrained(str(folder));model.eval()
    if len(model.config.id2label)!=6:raise ValueError('Checkpoint không phải mô hình sáu nhãn')
    test=data[data.split.eq('test')];probs=[]
    with torch.inference_mode():
        for start in range(0,len(test),args.batch):
            batch=test.text.astype(str).iloc[start:start+args.batch].tolist()
            x=tok(batch,truncation=True,padding=True,max_length=args.max_length,return_tensors='pt')
            p=model(**x).logits.sigmoid().numpy()
            probs.append(p)
    result['test']=multi_metrics(test[SE_COLS].to_numpy(dtype=int),np.concatenate(probs),thresholds)
    result['test_evaluated']=True
    save_json(rp,result)
    print('SE Test độc lập đã hoàn tất:',rp)

def main_text(args):
    req=['sample_id','group_id','split','label_status','text','label']
    d=validate_table(args.csv,req,TEXT_LABELS)
    if d.text.astype(str).str.strip().eq('').any():raise ValueError('Tin nhắn rỗng')
    print('Verified 3-class data:',d.groupby(['split','label']).size().to_string())
    if args.test_only:
        frozen_test_text(args,d);return
    if not args.train:print('Chưa huấn luyện. Thêm --train sau khi xác nhận nhãn.'); return
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification, Trainer, TrainingArguments, EarlyStoppingCallback
    import inspect
    torch.manual_seed(SEED)
    tok=AutoTokenizer.from_pretrained(args.model)
    ids={k:i for i,k in enumerate(TEXT_LABELS)}
    class Dataset(torch.utils.data.Dataset):
        def __init__(self,part):
            self.e=tok(part.text.astype(str).tolist(),truncation=True,padding=True,max_length=args.max_length)
            self.y=part.label.map(ids).tolist()
        def __len__(self):return len(self.y)
        def __getitem__(self,i):return {**{k:torch.tensor(v[i]) for k,v in self.e.items()},'labels':torch.tensor(self.y[i])}
    train, val, test=(d[d.split.eq(s)] for s in ('train','validation','test'))
    # Use training labels only to calculate class weights; never Validation/Test.
    train_counts=np.bincount(train.label.map(ids).to_numpy(dtype=int), minlength=3)
    if (train_counts == 0).any():
        raise ValueError('Train chưa có đủ 3 lớp để tính trọng số')
    inv=np.sqrt(train_counts.sum()/(3.0*train_counts.astype(float)))
    inv=np.clip(inv,0.5,8.0)
    inv=inv / np.average(inv,weights=train_counts)
    class_weights=torch.tensor(inv,dtype=torch.float32)
    print('Train counts:',dict(zip(TEXT_LABELS,train_counts.tolist())))
    print('Class weights:',dict(zip(TEXT_LABELS,np.round(inv,3).tolist())))
    m=AutoModelForSequenceClassification.from_pretrained(args.model,num_labels=3,
             id2label={i:n for n,i in ids.items()},label2id=ids)
    out=Path(args.out)/'text_3class'
    kw={'output_dir':str(out/'checkpoints'),'num_train_epochs':args.epochs,
        'per_device_train_batch_size':args.batch,'per_device_eval_batch_size':args.batch,
        'learning_rate':2e-5,'weight_decay':0.01,'seed':SEED,'save_strategy':'epoch',
        'eval_strategy':'epoch','load_best_model_at_end':True,'metric_for_best_model':'macro_f1',
        'greater_is_better':True,'save_total_limit':2,'report_to':'none'}
    if 'eval_strategy' not in inspect.signature(TrainingArguments).parameters:
        kw['evaluation_strategy']=kw.pop('eval_strategy')
    def measure(result):
        probs=np.asarray(result.predictions); indices=probs.argmax(axis=1)
        y=np.asarray(result.label_ids)
        return {'macro_f1':float(f1_score(y,indices,average='macro',zero_division=0)),
                'accuracy':float((y==indices).mean())}
    class WeightedTextTrainer(Trainer):
        def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
            inputs=inputs.copy()
            labels=inputs.pop('labels')
            outputs=model(**inputs)
            weights=class_weights.to(device=outputs.logits.device,dtype=outputs.logits.dtype)
            if args.text_loss=='weighted':
                loss=torch.nn.functional.cross_entropy(outputs.logits.float(),labels.long(),weight=weights.float())
            else:
                loss=torch.nn.functional.cross_entropy(outputs.logits.float(),labels.long())
            return (loss,outputs) if return_outputs else loss
    tr=WeightedTextTrainer(model=m,args=TrainingArguments(**kw),train_dataset=Dataset(train),
        eval_dataset=Dataset(val),processing_class=tok,compute_metrics=measure,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=2)])
    tr.train()
    tr.save_model(str(out/'model'))
    tok.save_pretrained(str(out/'model'))
    def eval_part(part):
        r=tr.predict(Dataset(part)); pred=np.asarray(r.predictions).argmax(axis=1)
        return txt_metrics(part.label.tolist(),[TEXT_LABELS[i] for i in pred])
    results={'task':'tri_class_labeled','source':args.csv,'label_mapping':ids,
       'train_class_counts':dict(zip(TEXT_LABELS,train_counts.tolist())),
       'loss_type':args.text_loss,'class_weights':dict(zip(TEXT_LABELS,inv.tolist())),
       'validation':eval_part(val),'test':eval_part(test) if args.run_test else None,
       'test_evaluated':args.run_test,'model_dir':str(out/'model'),'model_source':args.model}
    save_json(Path(args.out)/'reports'/'text_3class_results.json',results)
    print('Đã lưu text_3class_results.json; Test:',args.run_test)


def main_se(args):
    req=['sample_id','group_id','split','label_status','text']+SE_COLS
    d=validate_table(args.csv,req)
    for c in SE_COLS:
        try: d[c]=pd.to_numeric(d[c],errors='raise').astype(int)
        except Exception as e: raise ValueError(f'{c}: chỉ nhận 0 hoặc 1') from e
        if not d[c].isin([0,1]).all():raise ValueError(f'{c}: chỉ nhận 0 hoặc 1')
        if d[d.split=='train'][c].nunique()<2:
            raise ValueError(f'{c}: tập train không có đủ ví dụ 0 và 1')
    print('SE input data:',d.groupby('split').size().to_dict())
    if args.test_only:
        frozen_test_se(args,d);return
    if not args.train:print('Chưa huấn luyện. Thêm --train sau khi xác nhận nhãn.');return
    import torch, inspect
    from transformers import AutoTokenizer, AutoModelForSequenceClassification, Trainer, TrainingArguments
    torch.manual_seed(SEED)
    tok=AutoTokenizer.from_pretrained(args.model)
    class Dataset(torch.utils.data.Dataset):
        def __init__(self,part):
            self.e=tok(part.text.astype(str).tolist(),truncation=True,padding=True,max_length=args.max_length)
            self.y=part[SE_COLS].to_numpy(dtype='float32')
        def __len__(self):return len(self.y)
        def __getitem__(self,i):return {**{k:torch.tensor(v[i]) for k,v in self.e.items()},'labels':torch.tensor(self.y[i])}
    train,val,test=(d[d.split.eq(s)] for s in ('train','validation','test'))
    model=AutoModelForSequenceClassification.from_pretrained(args.model,num_labels=6,
         problem_type='multi_label_classification',id2label={i:n for i,n in enumerate(SE_COLS)},
         label2id={n:i for i,n in enumerate(SE_COLS)})
    out=Path(args.out)/'se_multilabel'
    kw=dict(output_dir=str(out/'checkpoints'),num_train_epochs=args.epochs,
            per_device_train_batch_size=args.batch,per_device_eval_batch_size=args.batch,
            learning_rate=2e-5,seed=SEED,save_strategy='epoch',eval_strategy='epoch',
            load_best_model_at_end=True,metric_for_best_model='micro_f1',
            greater_is_better=True,save_total_limit=2,report_to='none')
    if 'eval_strategy' not in inspect.signature(TrainingArguments).parameters:
        kw['evaluation_strategy']=kw.pop('eval_strategy')
    def probs(pred):
        x=np.asarray(pred)
        return 1/(1+np.exp(-np.clip(x,-40,40)))
    def metrics(r):return {'micro_f1':multi_metrics(np.asarray(r.label_ids),probs(r.predictions),np.ones(6)*.5)['micro_f1']}
    tr=Trainer(model=model,args=TrainingArguments(**kw),train_dataset=Dataset(train),
        eval_dataset=Dataset(val),processing_class=tok,compute_metrics=metrics)
    tr.train(); tr.save_model(str(out/'model'));tok.save_pretrained(str(out/'model'))
    val_probs=probs(tr.predict(Dataset(val)).predictions)
    val_y=val[SE_COLS].to_numpy(dtype=int)
    thresholds=[]
    for i in range(6):
        scores=[(float(f1_score(val_y[:,i],val_probs[:,i]>=t,zero_division=0)),float(t)) for t in np.arange(.1,.91,.05)]
        thresholds.append(max(scores,key=lambda v:(v[0],-v[1]))[1])
    th=np.array(thresholds)
    results={'task':'six_label_labeled_se','source':args.csv,'label_names':SE_COLS,
            'validation':multi_metrics(val_y,val_probs,th),'thresholds':th.tolist(),
            'test':multi_metrics(test[SE_COLS].to_numpy(dtype=int),
                    probs(tr.predict(Dataset(test)).predictions),th) if args.run_test else None,
            'test_evaluated':args.run_test,'model_dir':str(out/'model')}
    save_json(Path(args.out)/'reports'/'se_multilabel_results.json',results)
    print('Đã lưu se_multilabel_results.json; Test:',args.run_test)


def score_binary(y,p,cut):
    y=np.asarray(y,dtype=int);p=np.asarray(p,dtype=float)
    pred=(p>=cut).astype(int)
    tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
    return {'n':int(len(y)),'precision':float(tp/max(tp+fp,1)),
       'recall':float(tp/max(tp+fn,1)),'f1':float(f1_score(y,pred,zero_division=0)),
       'fpr':float(fp/max(fp+tn,1)),'pr_auc':float(average_precision_score(y,p)),
       'roc_auc':float(roc_auc_score(y,p)),
       'brier':float(brier_score_loss(y,p)),
       'confusion_matrix':[[int(tn),int(fp)],[int(fn),int(tp)]], 'threshold':float(cut)}


def main_fusion(args):
    req=['sample_id','group_id','split','label_status','text','url','y_phishing','p_text_phishing','p_url_phishing']
    d=validate_table(args.csv,req)
    if d.text.astype(str).str.strip().eq('').any() or d.url.astype(str).str.strip().eq('').any():
        raise ValueError('Để so sánh công bằng trên cùng mẫu, mỗi hàng phải có cả text và URL thực tế')
    if not d.y_phishing.astype(str).str.strip().isin(['0','1']).all():
        raise ValueError('y_phishing phải là 0 hoặc 1, độc lập với nhãn spam nguồn')
    d['y_phishing']=pd.to_numeric(d.y_phishing).astype(int)
    for col in ['p_text_phishing','p_url_phishing']:
        d[col]=pd.to_numeric(d[col],errors='raise')
        if not d[col].between(0,1).all():raise ValueError(f'{col} phải thuộc [0,1]')
    for s in ['validation','test']:
        if set(d.loc[d.split==s,'y_phishing'])!={0,1}:
            raise ValueError(f'{s} cần đủ hai lớp để tính ROC-AUC/PR-AUC')
    # Avoid source label mismatch: user has to supply true phishing probabilities from appropriate models.
    val=d[d.split=='validation'];test=d[d.split=='test']
    if args.test_only:
        rp=Path(args.out)/'reports'/'fusion_paired_results.json'
        if not rp.exists():raise FileNotFoundError('Thiếu Validation JSON; chạy fusion không kèm --test-only trước')
        report=json.loads(rp.read_text(encoding='utf-8'))
        if report.get('test_evaluated'):
            raise RuntimeError('Fusion Test đã đánh giá. Không chạy lại để chọn mô hình/ngưỡng theo Test.')
        if report.get('paired_rows')!=len(d) or report.get('split_counts')!=d.groupby('split').size().to_dict():
            raise ValueError('Dữ liệu cặp thay đổi so với Validation đã khóa; cần audit lại trước Test')
        v=report['validation']
        alpha=v['fusion']['alpha']
        thresholds={k:v[k]['threshold'] for k in ['text_only','url_only','fusion']}
        y=test.y_phishing.to_numpy(dtype=int)
        pt=test.p_text_phishing.to_numpy(dtype=float)
        pu=test.p_url_phishing.to_numpy(dtype=float)
        report['test']={'text_only':score_binary(y,pt,thresholds['text_only']),
                        'url_only':score_binary(y,pu,thresholds['url_only']),
                        'fusion':score_binary(y,alpha*pt+(1-alpha)*pu,thresholds['fusion'])}
        report['test_evaluated']=True
        save_json(rp,report)
        print('Fusion Test độc lập đã hoàn tất:',rp)
        return
    yt=val.y_phishing.to_numpy(dtype=int)
    ptext=val.p_text_phishing.to_numpy(dtype=float)
    purl=val.p_url_phishing.to_numpy(dtype=float)
    def select(p):
        arr=[(score_binary(yt,p,float(t)),float(t)) for t in np.arange(.1,.91,.02)]
        best=max(arr,key=lambda m:(m[0]['f1'],-m[0]['fpr'],-m[1]))
        return best[0]
    text_val=select(ptext);url_val=select(purl)
    candidates=[]
    for a in np.linspace(0,1,21):
        blended=a*ptext+(1-a)*purl
        report=select(blended)
        candidates.append({'alpha':round(float(a),2),**report})
    best=max(candidates,key=lambda r:(r['f1'],-r['fpr'],-r['alpha']))
    report={'task':'paired_genuine_phishing_binary','paired_rows':len(d),
       'split_counts':d.groupby('split').size().to_dict(),
       'label_status':'provided','validation':{'text_only':text_val,'url_only':url_val,'fusion':best},
       'alpha_selected_validation':best['alpha'],'thresholds_validation':{
           'text':text_val['threshold'],'url':url_val['threshold'],'fusion':best['threshold']},
       'test':None,'test_evaluated':bool(args.run_test),
       'warning':'Điểm p_text_phishing phải từ mô hình phishing phù hợp và xác suất đã được hiệu chuẩn nếu muốn diễn giải xác suất tuyệt đối.'}
    if args.run_test:
        y=test.y_phishing.to_numpy(dtype=int);pt=test.p_text_phishing.to_numpy(dtype=float);pu=test.p_url_phishing.to_numpy(dtype=float)
        report['test']={
            'text_only':score_binary(y,pt,text_val['threshold']),
            'url_only':score_binary(y,pu,url_val['threshold']),
            'fusion':score_binary(y,best['alpha']*pt+(1-best['alpha'])*pu,best['threshold'])}
    save_json(Path(args.out)/'reports'/'fusion_paired_results.json',report)
    pd.DataFrame(candidates).drop(columns=['confusion_matrix']).to_csv(Path(args.out)/'reports'/'fusion_grid_validation.csv',index=False)
    print('Fusion Validation xong; Test:',args.run_test,'alpha:',best['alpha'],'f1:',best['f1'])


def cli():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='job',required=True)
    for job in ['text','se','fusion']:
        c=sub.add_parser(job)
        c.add_argument('--csv',required=True)
        c.add_argument('--out',default='research_completion')
        c.add_argument('--test-only',action='store_true',help='Đánh giá Test từ cấu hình/checkpoint đã khóa, không train/tune lại')
        if job!='fusion':
            c.add_argument('--model',default='FacebookAI/xlm-roberta-base')
            c.add_argument('--train',action='store_true')
            c.add_argument('--epochs',type=int,default=3)
            c.add_argument('--batch',type=int,default=4)
            c.add_argument('--max-length',type=int,default=128)
            if job=='text':
                c.add_argument('--text-loss',choices=['standard','weighted'],default='weighted',
                    help='weighted uses sqrt inverse class frequency from Train only')
    args=p.parse_args()
    args.run_test=False  # Test chỉ chạy từ cấu hình/checkpoint đã khóa với --test-only
    if args.job!='fusion' and args.train and args.test_only:
        p.error('--train và --test-only không được bật đồng thời')
    if args.job=='text':main_text(args)
    elif args.job=='se':main_se(args)
    else:main_fusion(args)

if __name__=='__main__':cli()
