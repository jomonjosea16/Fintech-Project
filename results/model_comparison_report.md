# Empirical model comparison

Data: user-supplied UCI_Credit_Card.csv (byte-identical copy in data/credit.csv). 30,000 rows, 23 predictors, 6,636 defaults; no missing values in selected columns. 56 repeated feature rows retained but grouped to prevent cross-partition leakage. Training 24,000; test 6,000. Five-fold group-stratified CV; training-only preprocessing; selection by mean CV average precision. Binary threshold 0.5.

        model  accuracy  precision   recall       f1  roc_auc  average_precision    brier
     logistic  0.814167   0.735556 0.249435 0.372538 0.730362           0.516695 0.143766
random_forest  0.820667   0.683212 0.352675 0.465209 0.786283           0.572684 0.133050
      xgboost  0.821167   0.687316 0.351168 0.464838 0.790544           0.578655 0.132614

Confusion counts:
        model   TN  FP  FN  TP
     logistic 4554 119 996 331
random_forest 4456 217 859 468
      xgboost 4461 212 861 466

XGBoost selected by CV average precision (0.552224), not by the test scores. Random forest has slightly higher test F1; XGBoost has higher ROC-AUC and average precision. Low recall limits use; probabilities are not calibrated. Demographic predictors remain included and fairness is not established. Historical default is not new-loan eligibility.

Offline demo uses the fitted model; digest check is local only. No blockchain transaction or latency measurements exist.
