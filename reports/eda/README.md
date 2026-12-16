# Sparkov data card
CC0 [kartik2112 fraud detection](https://www.kaggle.com/datasets/kartik2112/fraud-detection), original 2020 archive. Content version SHA-256 4e32829b9ba5a6b17af707c513c15204011044df0e8971e431cedca3d8c0a8a1. See [file hashes and counts](integrity.json). The archive was already available locally. No independent future sample was supplied. Exclude names, gender, address, age and card or transaction numbers as predictors. Only synthetic card grouping and ID integrity checks use IDs.

Fraud prevalence fell from 7,506 of 1,296,675 to 2,145 of 555,719. No missing entries or repeated transaction IDs were found. Stable sorting fixed a single timestamp reversal before chronological replay. Test begins after training ends. Aggregates below combine both historical splits for description only. The customer state chart gives regional rates without sample-size adjustment. Correlations are marginal and can reflect shared inputs. [Numeric summaries](distributions.csv).

![Class counts](class.png)
![Amount bands](amount.png)
![Merchant groups](category.png)
![Time of day](hour.png)
![Monthly rates](month.png)
![Regional rates](geography.png)
![Spending](spending.png)
![Correlations](correlation.png)
![Velocity](velocity.png)
![95th percentile shift](shift.png)
