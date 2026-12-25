# BrewPulse: Final ML Report

BrewPulse turns synthetic coffee-shop sales into three forecasts made at the end of each day: tomorrow’s customer count, total profit for the next seven days, and the best-selling coffee over those seven days.

## 1. Dataset and cleaning

The [raw dataset](../data/raw/coffee_shop_transactions.csv) contains **167,184 transactions** across 15 coffee types, from January 1, 2023 to August 18, 2026. Each row records a sale, with its quantity, price, discount, cost, and context such as weather and promotions.

In the [cleaning notebook](../notebooks/01_data_cleaning.ipynb), we converted dates to a proper date type and checked for duplicate transaction IDs, invalid quantities, gaps in dates, and inconsistencies in financial calculations. No duplicate transaction IDs or missing calendar days were found. We filled missing payment methods and customer types with their most common values, and missing weather with the most common weather reported on the same date.

We then grouped transactions by day, counted unique customers, summed sales and profit, and added daily weather, calendar, and promotion information. A separate column for each coffee recorded how many units sold that day. The resulting [clean daily dataset](../data/processed/coffee_shop_daily_clean.csv) has **1,326 rows and 29 columns**, with one row per day and no missing values.

## 2. Exploratory data analysis (EDA)

The [EDA notebook](../notebooks/02_eda.ipynb) explored customer traffic, profit, and sales by coffee type. These three figures capture the main findings.

**Customer traffic rose over the period.** Daily counts varied considerably. The 7-day and 30-day averages made the longer-term increase easier to see.

![Daily customer counts with 7-day and 30-day rolling averages](figures/customer_avg.png)

**Busier days tended to be more profitable.** Daily customer count and profit had a strong positive correlation of **0.945**. Promotion days also had higher average customer counts and profit in this dataset.

![Scatter plot of daily customer count versus daily profit, colored by promotion status](figures/correlation_cust_prof.png)

**Cappuccino and Caffè Latte led sales.** They sold about **30,000** and **28,800** units, respectively. Together they also accounted for nearly **97%** of the seven-day winning labels, making it harder to learn the rarer winners.

![Total units sold by coffee type, led by Cappuccino and Caffè Latte](figures/bar_coffe_type.png)

See the [full EDA report](eda_report.md) for the weekday, weather, and monthly charts.

## 3. Feature engineering

The [feature engineering notebook](../notebooks/03_feature_engineering.ipynb) added information available at day close. It used customer and profit values from **1 and 7 days earlier**, **7- and 30-day averages** ending on the current day, and **7-day sales totals** for each coffee. Calendar features captured the time trend and the yearly cycle.

The three target columns looked forward from each day: the customer count on the following day, the sum of profit over the following seven days, and the coffee with the most units sold over those seven days. We kept the targets and the raw date out of the **56 model inputs**. Each model used rows with enough past data to calculate its features and enough future data to determine its target.

## 4. Model training and evaluation

We used chronological training, validation, and test sets with gaps at the split boundaries. The final block of dates was held out for testing. Each scikit-learn pipeline scaled numeric features and encoded categories such as weekday and weather alongside the estimator.

| Forecast | What we compared | Held-out test result |
| --- | --- | --- |
| [Next-day customers](../notebooks/04_customer_model.ipynb) | Today’s count as a baseline, Ridge, and Random Forest. Ridge had the lowest validation error. | **MAE 16.19 customers** · RMSE 20.92 |
| [Next-seven-day profit](../notebooks/05_profit_model.ipynb) | Recent weekly profit as a baseline, Ridge, and Random Forest. Ridge had the lowest validation error. | **MAE 174.12** · RMSE 211.64 · R² −0.26 |
| [Next-seven-day best-selling coffee](../notebooks/06_coffee_model.ipynb) | The most common coffee and the recent best seller as baselines, plus Logistic Regression, Random Forest, and Extra Trees. Random Forest led the tested classifiers on validation. | **55.1% accuracy** · 50.2% balanced accuracy · 0.41 macro F1 |

MAE is the average size of an error. The profit model’s negative test R² shows it struggled on the held-out dates. For coffee, macro F1 gives each class equal weight. On validation, the recent-best-seller baseline had a better macro F1 than the Random Forest, even though the forest had higher overall accuracy.

## 5. Final models and MLflow

After testing, we [refit the selected pipelines](../notebooks/07_finalize_models.ipynb) on all available labeled history for each task and exported three production `.joblib` files. The test scores above belong to the earlier evaluated models. The production refits included the formerly held-out dates.

In the [MLflow notebook](../notebooks/08_mlflow_tracking.ipynb), we used a local SQLite-backed MLflow setup and the `coffee-shop-predictive-system` experiment. We logged the evaluated pipelines with their settings, test metrics, sample inputs, and input/output signatures. We logged the refitted pipelines in separate production runs, linked each to its evaluation run, and registered all three production models as **version 1** with the **`champion`** alias. This alias identifies the model version selected for use. The GCP demo loaded the exported `.joblib` files bundled in its Docker images.

## 6. Prometheus and Grafana Monitoring

Prometheus collected measurements from the API and simulation worker. Grafana Cloud displayed those measurements and used them to evaluate alert rules.

**Development alert rules.** These rules flag problems such as an API outage, a worker that stops making progress, a high rate of server errors, or a failed prediction.

![Grafana development alert rules for the API, worker, and model predictions](../prometheus_queries/alert%20rules%20dev.png)

**API and worker health.** The green `UP` panels show that the API, worker, and Prometheus were reachable when the screenshot was taken. The other panels show API traffic, response times, server errors, and how recently the worker completed a tick.

![Grafana dashboard showing service health, API traffic, response times, and worker activity](../prometheus_queries/api%20health%20window.png)

**Model monitoring.** Grafana shows how often the customer, profit, and coffee models made predictions, how many succeeded, and how long they took. The screenshot shows 42 successful predictions per model and a 0% prediction error rate. Forecast accuracy is covered in the model evaluation section above.

![Grafana dashboard showing prediction counts, error rates, and response times for the three models](../prometheus_queries/grafan%20model%20monit.png)

## 7. GCP Deployment

We ran BrewPulse on a single Google Compute Engine virtual machine, a computer hosted in Google Cloud. Docker Compose ran the dashboard, API, database, worker, and Prometheus together on that machine.

![BrewPulse production architecture showing the browser, Docker services on Google Compute Engine, and Grafana Cloud](../images/brewpulse-production-architecture.png)

1. **The visitor opens the app.** The request reaches Nginx on the cloud VM. For the demo, Cloudflare Quick Tunnel provided a temporary HTTPS link that forwarded requests to Nginx. Nginx sends the React dashboard files to the browser.
2. **The dashboard asks for live data.** React runs in the browser and requests data through `/api`. Nginx forwards the request to FastAPI, which reads transactions, daily totals, or saved forecasts from PostgreSQL and sends the result back through Nginx so the dashboard can update.
3. **New data arrives in the background.** The worker generates simulated sales and saves them to PostgreSQL. At the end of each simulated day, it runs the models and saves the forecasts. The dashboard picks up those forecasts the next time it refreshes.

## 8. Final App

The BrewPulse dashboard shows the simulated shop’s current customer count, orders, revenue, and profit. It also charts customer traffic and profit over the last 16 completed days, shows the shop’s virtual clock, and gives visitors access to the latest forecasts and transactions.

![BrewPulse dashboard showing live shop totals, recent customer and profit trends, and simulation status](../images/dashb.png)


[Watch the BrewPulse app demo](https://drive.google.com/file/d/1-JQtmkHnXocuqKovWbNoKwy3Rwy6LcVk/view?usp=sharing)