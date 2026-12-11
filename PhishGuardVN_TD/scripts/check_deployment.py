"""Kiểm tra cấu hình triển khai mà không gọi URL bên ngoài hay sửa checkpoint.

Chạy: python scripts/check_deployment.py
Nếu không có models/, ghi rõ thiếu; không tuyên bố Web đã tích hợp 3 lớp.
"""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
manifest=ROOT/'models'/'manifest.json'
files=['text_model.joblib','se_models.joblib','url_model.json','url_background.joblib']
result={'manifest_found':manifest.exists(),'required_model_files':{x:(ROOT/'models'/x).exists() for x in files},
        'engine_runtime_text_task':'binary_source_Legitimate_vs_SpamScam',
        'three_class_checkpoint_used_by_engine':False,
        'model_loading_tested':False,
        'notes':'Tập ZIP không kèm checkpoint, chưa kiểm tra được predict_proba đầu cuối.'}
if manifest.exists():
    m=json.loads(manifest.read_text(encoding='utf-8'))
    result.update({'manifest_text_model':m.get('text_model'),'url_selected':m.get('url_selected'),
                   'fusion_alpha':m.get('fusion',{}).get('alpha'),'feature_columns':m.get('feature_columns'),
                   'text_threshold':m.get('text_threshold'),'url_threshold':m.get('url_threshold')})
    result['status']='READY_FOR_RUNTIME_CHECK' if all(result['required_model_files'].values()) else 'MISSING_MODEL_FILES'
else:result['status']='MISSING_MANIFEST'
out=ROOT/'reports'/'deployment_consistency.json';out.parent.mkdir(exist_ok=True,parents=True)
out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
