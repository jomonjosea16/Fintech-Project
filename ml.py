"""Offline academic prototype; no real lending decisions."""
import argparse, hashlib, json, platform
from pathlib import Path
import joblib, numpy as np, pandas as pd, sklearn, xgboost
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split, StratifiedKFold, GridSearchCV
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, average_precision_score, brier_score_loss, ConfusionMatrixDisplay, RocCurveDisplay, PrecisionRecallDisplay)
from sklearn.inspection import permutation_importance
from xgboost import XGBClassifier
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
FEATURES=['LIMIT_BAL','SEX','EDUCATION','MARRIAGE','AGE','PAY_0','PAY_2','PAY_3','PAY_4','PAY_5','PAY_6']+[f'BILL_AMT{i}' for i in range(1,7)]+[f'PAY_AMT{i}' for i in range(1,7)]
CAT=['SEX','EDUCATION','MARRIAGE']; NUM=[x for x in FEATURES if x not in CAT]
SEED=42

def load_data(path):
    d=pd.read_excel(path,header=1) if str(path).lower().endswith('.xls') else pd.read_csv(path)
    d.columns=[str(c).strip().upper() for c in d.columns]
    aliases={'DEFAULT.PAYMENT.NEXT.MONTH':'TARGET','DEFAULT PAYMENT NEXT MONTH':'TARGET','DEFAULT_PAYMENT_NEXT_MONTH':'TARGET','Y':'TARGET','PAY_1':'PAY_0'}
    d=d.rename(columns={k:v for k,v in aliases.items() if v not in d.columns})
    if all(f'X{i}' in d.columns for i in range(1,24)):
        d=d.rename(columns={f'X{i}':f for i,f in enumerate(FEATURES,1)})
    if len(d)!=30000: raise ValueError('Expected 30,000 original records; verify provenance')
    if 'ID' in d and (d.ID.isna().any() or d.ID.duplicated().any()): raise ValueError('Invalid or repeated IDs; inspect source')
    if d.columns.duplicated().any(): raise ValueError('Duplicate columns')
    d=d[FEATURES+['TARGET']].apply(pd.to_numeric,errors='raise').replace([np.inf,-np.inf],np.nan)
    if d.TARGET.isna().any() or set(d.TARGET.unique())!={0,1}: raise ValueError('Invalid target')
    return d

def pipeline(est):
    pre=ColumnTransformer([('num',Pipeline([('impute',SimpleImputer(strategy='median')),('scale',StandardScaler())]),NUM),('cat',Pipeline([('impute',SimpleImputer(strategy='most_frequent')),('encode',OneHotEncoder(handle_unknown='ignore'))]),CAT)])
    return Pipeline([('pre',pre),('model',est)])

def risk(p):
    if not np.isfinite(p) or not 0<=p<=1: raise ValueError('Invalid probability')
    return 0 if p<.2 else 1 if p<.5 else 2

def predict(model, values):
    if set(values)!=set(FEATURES): raise ValueError('Feature schema mismatch')
    x=pd.DataFrame([values],columns=FEATURES).apply(pd.to_numeric,errors='raise')
    if not np.isfinite(x.to_numpy()).all(): raise ValueError('Non-finite input')
    p=float(model.predict_proba(x)[0,1]); return p,risk(p)

def run(path):
    out=ROOT/'results'; mods=ROOT/'models'; out.mkdir(exist_ok=True); mods.mkdir(exist_ok=True)
    d=load_data(path); X=d[FEATURES]; y=d.TARGET.astype(int)
    # Keep exact repeated feature vectors together across train/test and CV.
    groups=pd.util.hash_pandas_object(X,index=False).to_numpy()
    from sklearn.model_selection import StratifiedGroupKFold
    splitter=StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=SEED)
    tr,te=next(splitter.split(X,y,groups)); a,b=X.iloc[tr],X.iloc[te]; c,e=y.iloc[tr],y.iloc[te]
    cv=list(StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=SEED).split(a,c,groups[tr]))
    audit={'rows':len(d),'missing':d.isna().sum().to_dict(),'repeated_feature_rows':int(X.duplicated().sum()),'train':len(tr),'test':len(te),'default_counts':y.value_counts().to_dict(),'dataset_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest()}
    (out/'data_audit.json').write_text(json.dumps(audit,indent=2)); pd.DataFrame({'row':d.index,'partition':np.where(d.index.isin(te),'test','train')}).to_csv(out/'split.csv',index=False)
    a.describe().to_csv(out/'training_descriptive_statistics.csv'); c.value_counts().sort_index().plot.bar(); plt.ylabel('Training observations'); plt.tight_layout(); plt.savefig(out/'training_class_distribution.png'); plt.close()
    candidates={
       'logistic':(LogisticRegression(max_iter=2000,random_state=SEED),{'model__C':[.1,1],'model__class_weight':[None,'balanced']}),
       'random_forest':(RandomForestClassifier(n_estimators=50,n_jobs=2,random_state=SEED),{'model__max_depth':[6,12],'model__class_weight':[None,'balanced']}),
       'xgboost':(XGBClassifier(n_estimators=50,n_jobs=2,random_state=SEED,eval_metric='logloss'),{'model__max_depth':[3,5],'model__learning_rate':[.1],'model__scale_pos_weight':[1,float((c==0).sum()/(c==1).sum())]})}
    fits={}; scores={}
    for name,(est,grid) in candidates.items():
        search=GridSearchCV(pipeline(est),grid,cv=cv,scoring='average_precision',n_jobs=1,refit=True,error_score='raise'); search.fit(a,c)
        fits[name]=search.best_estimator_; scores[name]=float(search.best_score_)
        pd.DataFrame(search.cv_results_).to_csv(out/f'{name}_cv.csv',index=False); joblib.dump(fits[name],mods/f'{name}.joblib')
    best=max(scores,key=scores.get); joblib.dump(fits[best],mods/'best_model.joblib')
    model_hash=hashlib.sha256((mods/'best_model.joblib').read_bytes()).hexdigest()
    metadata={'selected':best,'selection':'training CV average precision','cv_scores':scores,'seed':SEED,'classification_threshold':.5,'risk_thresholds':[.2,.5],'features':FEATURES,'model_sha256':model_hash,'python':platform.python_version(),'sklearn':sklearn.__version__,'xgboost':xgboost.__version__}
    (mods/'metadata.json').write_text(json.dumps(metadata,indent=2))
    rows=[]; fig1,ax1=plt.subplots(); fig2,ax2=plt.subplots()
    for name,model in fits.items():
        p=model.predict_proba(b)[:,1]; z=(p>=.5).astype(int)
        rows.append(dict(model=name,accuracy=accuracy_score(e,z),precision=precision_score(e,z,zero_division=0),recall=recall_score(e,z,zero_division=0),f1=f1_score(e,z,zero_division=0),roc_auc=roc_auc_score(e,p),average_precision=average_precision_score(e,p),brier=brier_score_loss(e,p)))
        disp=ConfusionMatrixDisplay.from_predictions(e,z,labels=[0,1]); disp.figure_.savefig(out/f'{name}_confusion.png',bbox_inches='tight'); plt.close(disp.figure_)
        RocCurveDisplay.from_predictions(e,p,name=name,ax=ax1); PrecisionRecallDisplay.from_predictions(e,p,name=name,ax=ax2)
    pd.DataFrame(rows).to_csv(out/'metrics.csv',index=False); fig1.savefig(out/'roc.png',bbox_inches='tight'); fig2.savefig(out/'precision_recall.png',bbox_inches='tight'); plt.close('all')
    pi=permutation_importance(fits[best],b,e,scoring='average_precision',n_repeats=3,random_state=SEED,n_jobs=1)
    pd.DataFrame({'feature':FEATURES,'importance':pi.importances_mean,'std':pi.importances_std}).sort_values('importance',ascending=False).to_csv(out/'feature_importance.csv',index=False)
    print(pd.DataFrame(rows).to_string(index=False)); print('Selected by training CV:',best)

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('dataset'); run(parser.parse_args().dataset)
