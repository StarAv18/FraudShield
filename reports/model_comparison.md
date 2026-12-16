# Comparative evaluation • sparkov-5

Each learner uses its own validation-selected policy. Costs use the selection period. Alert metrics use the historical test period. [Release notes](reliability_v5.md)

|Candidate|Selection cost USD|Calibration|Alert from|AP|ROC AUC|Precision|Recall|F1|Brier|FP|FN|
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|XGBoost|10054.65|platt|0.03|0.956768|0.998791|0.682561|0.954312|0.795879|0.000567|952|98|
|Forest|8180.64|platt|0.05|0.921109|0.995075|0.617765|0.930536|0.74256|0.000782|1235|149|
|MLP|13347.09|isotonic|0.03|0.914809|0.997103|0.630387|0.934266|0.752817|0.0008|1175|141|
|LightGBM|7236.98|platt|0.05|0.982741|0.999326|0.870075|0.967832|0.916354|0.000258|310|69|
|Logistic|44314.59|isotonic|0.1|0.635122|0.966994|0.494553|0.698368|0.579049|0.00198|1531|647|
|NoHistory|26491.98|platt|0.1|0.777825|0.995003|0.421509|0.838695|0.561048|0.001631|2469|346|
|Ensemble|5498.28|platt|0.05|0.982232|0.999362|0.844779|0.969231|0.902736|0.000258|382|66|
|Equal|5580.32|platt|0.05|0.970566|0.998256|0.754902|0.969231|0.848745|0.00041|675|66|
|WithoutXGBoost|6270.3|platt|0.05|0.970514|0.997852|0.732275|0.967832|0.833735|0.000392|759|69|
|WithoutForest|6403.5|platt|0.1|0.975594|0.999206|0.837181|0.963636|0.895969|0.000372|402|78|
|WithoutMLP|4682.13|platt|0.1|0.971657|0.998198|0.823295|0.962238|0.88736|0.000386|443|81|
|WithoutLightGBM|8648.56|platt|0.1|0.950819|0.997527|0.765667|0.93986|0.843868|0.000565|617|129|

---

# Comparative evaluation • sparkov-4
Each row uses its own policy-window alert threshold. Positive means review or block. Calibration selection and thresholds preceded the final historical benchmark. Costs in this table use a separate 64,834-row selection window from the training period. Ranking and threshold metrics come from the 555,719-row historical test file.

|Candidate|Selection cost USD|Calibration|Alert from|AP|ROC AUC|Precision|Recall|F1|Brier|FP|FN|
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|XGBoost|10055|platt|0.03|0.956768|0.998791|0.682561|0.954312|0.795879|0.000567|952|98|
|Forest|8181|platt|0.05|0.921109|0.995075|0.617765|0.930536|0.74256|0.000782|1235|149|
|MLP|13347|isotonic|0.03|0.914809|0.997103|0.630387|0.934266|0.752817|0.0008|1175|141|
|LightGBM|7672|platt|0.03|0.951819|0.998558|0.650814|0.950583|0.772641|0.000571|1094|106|
|Logistic|44315|isotonic|0.1|0.635122|0.966994|0.494553|0.698368|0.579049|0.00198|1531|647|
|NoHistory|26492|platt|0.1|0.777825|0.995003|0.421509|0.838695|0.561048|0.001631|2469|346|
|Ensemble|9366|platt|0.03|0.957979|0.998775|0.659724|0.959907|0.781998|0.000536|1062|86|
|Equal|7028|platt|0.05|0.952426|0.997675|0.676519|0.94965|0.790147|0.000546|974|108|
|WithoutXGBoost|7798|isotonic|0.03|0.936862|0.994153|0.669528|0.945455|0.78392|0.000585|1001|117|
|WithoutForest|8583|platt|0.03|0.95679|0.99876|0.645232|0.958974|0.771423|0.000544|1131|88|
|WithoutMLP|6526|platt|0.05|0.950105|0.997582|0.691598|0.944056|0.798344|0.000562|903|120|
|WithoutLightGBM|8649|platt|0.1|0.950819|0.997527|0.765667|0.93986|0.843868|0.000565|617|129|
|ApproveAll|—|—|—|0.00386|0.5|0.0|0.0|0.0|0.00386|0|2145|

## Selection and exclusions

The first 68% of training rows were available for fitting. Expand from 40% to 54% and from 54% to 68% for model search. Two configurations per learner test subsampling, class weighting, tree shape or network regularization. Search uses 12% of training negatives and all positives. The forest finalist retains 35% of negatives. All validation distributions remain intact. The MLP uses a signed log transform, standardization, two hidden layers, dropout and AdamW. The loss is weighted BCE. The first configuration with unit weight won. See [all trials](trials.json) and [configuration](../scripts/candidates.py).

After 881,739 fit rows the exclusive end offsets are 985,473 for blending, 1,089,207 for calibration, 1,167,007 for policy and 1,231,841 for selection. The final 64,834 training rows were reserved and unused for selection. Earlier versions already used them. No independent real-world horizon exists.

The optimized blend searches 165 nonnegative eighth-step combinations. XGBoost 50%, forest 0%, MLP 25%, LightGBM 25%. Each score stream has its own Platt and isotonic fit. Choose the lower subsequent Brier, then minimize costs over 70 threshold pairs. The eligibility list includes the five individual supervised candidates and the AP-optimized blend. Rank by selection cost + 1,000,000 × Brier + 100 × local milliseconds + JSON bytes / 10,000. This heuristic reflects illustrative preferences. Equal and leave-one-out blends are diagnostics. Equal weights and the no-MLP equal blend actually had lower selection cost. Further work should include them in a preregistered future comparison. The optimized ensemble also ranked better than the champion on historical AP. No stacking or CatBoost experiment was run.

## What the errors mean

Of 2,145 frauds, the active policy flagged 2,039, including 1,782 blocked. The other 257 went to verification. Of 1,094 legitimate alerts, only 47 were blocked. The historical simulation yielded 1,304 verifications and no daily overflow at 20 slots. Median false alert size was $523.83 and median missed fraud was $46.97. For attempts below $50, 405/462 frauds were flagged with 325 false alerts. For amounts at least $500 the detector missed 14 frauds and flagged 551 legitimate purchases. No-history AP was .7778 versus .9518, with separate tuning. This does not isolate a causal effect.

Using original cents, alerts covered $1,115,240.34 of $1,133,324.68 labeled fraud and missed $18,084.34. Individual float32 totals in the JSON can differ by cents. Estimated scenario cost was $52,676.83, including residual fraud and friction. No savings have been measured. The 16 cold-start test cases were all fraud. The model flagged 13. Cold-start specificity is undefined even where software supplies a zero denominator fallback. This is especially important for short demo sessions.

Circular 7-day block bootstrap, 1,000 resamples, 95% intervals for alerts gave precision 61.63–68.04%, recall 93.99–96.15% and F1 74.72–79.39%. See [monthly and category slices](slices.json), [all metrics](comparison.json), [reliability and loss](validation.json), [curves](curves.png), [SHAP](shap.png) and [release manifest](release.json). SHAP uses the first blending vector as one reference, takes every thousandth test example and reconstructs all 556 sampled margins to numerical tolerance. The waterfall is the highest margin in that sample. The explanation is for the LightGBM margin before calibration.

## Previous release comparison

The previous history-3 lab entry (AP .9666, precision 96.31%, recall 88.90%) had stronger precision and AP than this new checkout. At its separately chosen F1 cutoff, sparkov-4 gets 92.94% precision and 88.34% recall. The old version trained on more rows and was never wired into checkout. It remains available. The 3% checkout boundary deliberately favors verification. This is a functional deployment and policy change, not evidence of a universal model improvement.
