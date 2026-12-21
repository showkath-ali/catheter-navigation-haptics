import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge, LinearRegression
from sklearn.dummy import DummyRegressor
from sklearn.model_selection import LeaveOneGroupOut, GroupKFold, GridSearchCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from spiral_ml import FEATURE_SETS, validate, bootstrap, observed_plot, interval_plot

def main():
 p=argparse.ArgumentParser(); p.add_argument('csv'); p.add_argument('--out',default='ridge_results'); a=p.parse_args(); out=Path(a.out); out.mkdir(exist_ok=True,parents=True)
 d=pd.read_csv(a.csv); f=FEATURE_SETS['All eligible features']; validate(d,f); x=d[f]; y=d.error_mm; g=d.subject
 preds={k:np.empty(len(d)) for k in ['Training mean','Linear regression','Ridge regression']}; rows=[]
 for tr,te in LeaveOneGroupOut().split(x,y,g):
  assert not set(g.iloc[tr]) & set(g.iloc[te])
  fit=GridSearchCV(make_pipeline(StandardScaler(),Ridge()),{'ridge__alpha':np.logspace(-4,4,17)},cv=GroupKFold(4),scoring='neg_mean_absolute_error',n_jobs=1)
  fit.fit(x.iloc[tr],y.iloc[tr],groups=g.iloc[tr]); preds['Ridge regression'][te]=fit.predict(x.iloc[te]); rows.append({'subject':g.iloc[te[0]],'alpha':fit.best_params_['ridge__alpha'],'inner_mae':-fit.best_score_,'n_test':len(te)})
  for k,m in [('Training mean',DummyRegressor()),('Linear regression',make_pipeline(StandardScaler(),LinearRegression()))]:
   m.fit(x.iloc[tr],y.iloc[tr]); preds[k][te]=m.predict(x.iloc[te])
 table,draws=bootstrap(d,preds,2000); table.to_csv(out/'ridge_metrics.csv',index=False); pd.DataFrame(rows).to_csv(out/'ridge_fold_alphas.csv',index=False); pd.DataFrame({'subject':g,'observed':y,**preds}).to_csv(out/'ridge_predictions.csv',index=False)
 changes=[]
 for k in ['Training mean','Linear regression']:
  delta=draws['Ridge regression']-draws[k]; point=np.abs(y-preds['Ridge regression']).mean()-np.abs(y-preds[k]).mean(); changes.append([k,point,*np.percentile(delta,[2.5,97.5])])
 pd.DataFrame(changes,columns=['reference','delta_mae','ci_low','ci_high']).to_csv(out/'ridge_paired_changes.csv',index=False)
 observed_plot(y.to_numpy(),preds['Ridge regression'],'Ridge regression (LOPO)',out/'ridge_predictions.png'); interval_plot(table[table.metric=='MAE'],out/'ridge_comparison.png','Held-out MAE (mm)')
 print(len(d),g.nunique()); print(table.to_string(index=False)); print(pd.DataFrame(rows).alpha.describe()); print(changes)
if __name__=='__main__': main()
