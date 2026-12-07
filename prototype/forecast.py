"""Прототип прогнозной модели: прогноз месячной выручки с учётом внешних факторов.
Данные синтетические. Обучаем на истории, прогнозируем последние 6 месяцев и сравниваем с фактом."""
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

rng = np.random.default_rng(42)
LAG = 6          # внешние факторы влияют на выручку с лагом 6 мес -> на момент прогноза они известны
HORIZON = 6      # прогнозируем 6 месяцев

# 1. Данные -----------------------------------------------------------------
idx = pd.date_range("2021-01-01", "2026-12-01", freq="MS")
n = len(idx)
t = np.arange(n)
usd = 75 + 10 * np.sin(t / 9) + np.cumsum(rng.normal(0, 0.8, n))        # внешний фактор: курс USD/RUB
key = 8 + 6 * np.sin(t / 14 + 1) + rng.normal(0, 0.4, n)                # внешний фактор: ключевая ставка, %
season = 1 + 0.18 * np.sin(2 * np.pi * (idx.month - 3) / 12)
usd_lag = pd.Series(usd).shift(LAG).bfill().to_numpy()
key_lag = pd.Series(key).shift(LAG).bfill().to_numpy()
revenue = (100 + 1.1 * t + 0.35 * (usd_lag - 75) - 1.8 * (key_lag - 8)) * season + rng.normal(0, 2.5, n)
df = pd.DataFrame({"month": idx, "revenue": revenue, "usd_rub": usd, "key_rate": key})
df.to_csv("/output/data.csv", index=False)

# 2. Признаки ---------------------------------------------------------------
X = pd.DataFrame({
    "t": t,
    "sin": np.sin(2 * np.pi * idx.month / 12),
    "cos": np.cos(2 * np.pi * idx.month / 12),
    "usd_lag": usd_lag,
    "key_lag": key_lag,
}, index=idx)
y = df["revenue"].to_numpy()
train, test = slice(0, n - HORIZON), slice(n - HORIZON, n)

sc = StandardScaler().fit(X.iloc[train])
model = Ridge(alpha=1.0).fit(sc.transform(X.iloc[train]), y[train])
pred_train = model.predict(sc.transform(X.iloc[train]))
sigma = float(np.std(y[train] - pred_train))
pred = model.predict(sc.transform(X.iloc[test]))

# 3. Метрики ----------------------------------------------------------------
fact = y[test]
mae = float(np.mean(np.abs(fact - pred)))
mape = float(np.mean(np.abs((fact - pred) / fact)) * 100)
json.dump({"MAE": round(mae, 2), "MAPE_percent": round(mape, 2), "sigma": round(sigma, 2)},
          open("/output/metrics.json", "w"), indent=2)
print(f"MAE={mae:.2f}  MAPE={mape:.2f}%")

# 4. График факт / прогноз --------------------------------------------------
fig, ax = plt.subplots(figsize=(11, 5))
ax.plot(idx, y, color="#1f4e79", lw=2, label="Факт")
ax.plot(idx[test], pred, color="#d9534f", lw=2, ls="--", marker="o", label="Прогноз")
ax.fill_between(idx[test], pred - 1.96 * sigma, pred + 1.96 * sigma, color="#d9534f", alpha=0.18, label="95% интервал")
ax.axvline(idx[n - HORIZON], color="gray", ls=":")
ax.text(idx[n - HORIZON], ax.get_ylim()[0], "  начало прогноза", color="gray", va="bottom")
ax.set_title(f"Выручка предприятия: факт и прогноз (MAPE = {mape:.1f}%)")
ax.set_ylabel("Выручка, млн руб. (синтетика)")
ax.legend(loc="upper left"); ax.grid(alpha=0.3)
fig.tight_layout(); fig.savefig("/output/forecast.png", dpi=130)
print("saved /output/forecast.png")
