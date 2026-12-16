# Shared feature dictionary • sparkov-5

See [stream.py](../src/fraudshield/stream.py). Offline columns are amt, trans_date_trans_time, merchant, category, lat, long, merch_lat and merch_long. cc_num groups records and is discarded. Online inputs are cents divided by 100, UTC event time, synthetic profile and merchant lookup. Windows include the left edge and exclude the current second. Counts, sums, peaks and familiarity use only earlier attempts for this card. The 47 base features require no labels. The eight extra features use a frozen training lookup and earlier payments. A missing required input fails validation. Examples below are illustrative.

|Feature|Inputs and definition|Purpose and example|Online method, missing history and leakage guard|
|---|---|---|---|
|amount|amt in USD|Scale, 6000 cents → 60|Validated current value|
|log_amount|ln(1+amt)|Compress tail, 60 → 4.11|Current only|
|hour, weekday, weekend|Clock hour 0–23, Monday=0, weekday≥5|Saturday 22:00 → 22,5,1|UTC components in simulator, local-clock proxy in data|
|sin, cos|sin and cos of π hour/12|Cyclic midnight wrap, 6 → 1,0|Clock only|
|latitude, longitude|merch_lat and merch_long|Place proxy, 40.72,−74.01|Merchant lookup, no future location. May encode regional bias|
|km|Haversine from lat,long to merchant on radius 6371 km|One equatorial degree ≈111.19 km|Current known coordinates, reject missing profiles|
|mean, sd|30-day sum/n and √max(0, sumsq/n−mean²)|20,40 → 30,10|Expire sums before querying, defaults 50,0|
|ratio, z|amt/max(1,mean) and (amt−mean)/max(1,sd)|60 with mean 30 and sd 10 → 2,3|Use earlier moments only, one-dollar floor|
|five, half_hour, hour_count, six, day, week, month|Counts over 300,1800,3600,21600,86400,604800,2592000 seconds|Velocity and frequency, attempts 4 and 9 minutes ago → five=1, half_hour=2|Deque lengths, zero when empty|
|sum7, sum30, mean7|Sum of amt over 7 and 30 days, week sum/week|Two recent payments 20,40 → 60,60,30|Running totals rounded to cents, empty → 0|
|minutes, previous|Floor elapsed seconds/60 and last amt|125 seconds since $40 → 2,40|Last strictly earlier row, defaults −1,0|
|peak24, peak7|Maximum amt in one day or week|20 and 40 today → 40,40|Scan unexpired queues, empty → 0|
|new_merchant, new_category, unusual_hour|Indicators that corresponding merchant, category, hour have zero occurrences over 30 days|First midnight payment → unusual_hour=1|Expiring counters, unseen → 1|
|geo_delta|Absolute difference of km and 30-day mean km|Current 50, historical 20 → 30|Historic distance sum, empty → 0|
|cold|No attempts in 30 days|First purchase → 1|Deque empty after expiry|
|14 category indicators|One for exact category match, else 0|grocery_pos → grocery_pos=1, others 0|Fixed vocabulary below. Unknown merchant rejected|

Vocabulary in schema order: entertainment, food_dining, gas_transport, grocery_net, grocery_pos, health_fitness, home, kids_pets, misc_net, misc_pos, personal_care, shopping_net, shopping_pos, travel. The 47-vector is converted to float32. For training, stable sorting preserves file order within ties. The online ordering of equal-timestamp history is deterministic by merchant and amount. Subsequent last-payment features can differ for ties. Merchant locations in the demo include long distances outside the typical Sparkov range.

## Additional LightGBM inputs

[Context code](../src/fraudshield/context.py) maps a previous payment to an estimated risk using category, amount band and night flag. The lookup uses the first 280,000 labels. Its rate equals the fraud count plus ten times overall prefix prevalence, divided by bucket count plus ten. Empty buckets inherit prefix prevalence. All history features below default to zero.

|Feature|Definition|
|---|---|
|night|Current hour from 22 through 03 inclusive|
|prior_risk|Risk lookup of last payment within 72 hours|
|risk_peak24, risk_peak72|Maximum lookup over the preceding 24 or 72 hours|
|risk_sum24|Sum of lookup rates in 24 hours|
|risk_count72|Count at or above 10% estimated risk in 72 hours|
|prior_night|Night flag of last payment within 72 hours|
|recent_high_amount|Payments of at least $500 in 72 hours|
