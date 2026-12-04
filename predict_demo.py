import json, joblib, hashlib
from ml import ROOT, predict
from integrate import digest
p=ROOT/'models/best_model.joblib'; meta=json.loads((ROOT/'models/metadata.json').read_text()); assert hashlib.sha256(p.read_bytes()).hexdigest()==meta['model_sha256']
prob,risk=predict(joblib.load(p),json.loads((ROOT/'data/demo_input.json').read_text()))
record={'probability':prob,'risk':risk,'decision':['APPROVE','MANUAL_REVIEW','REJECT'][risk],'model_sha256':meta['model_sha256']}
print(json.dumps({'record':record,'sha256':digest(record).hex(),'blockchain_executed':False},indent=2))
