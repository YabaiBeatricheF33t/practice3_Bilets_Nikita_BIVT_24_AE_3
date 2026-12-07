"""Расчёт отказоустойчивости и TCO. Все исходные числа вынесены вверх: подставь свои, если есть реальные цены."""
from math import comb
import json

# ---------- 1. Доступность ----------
A_NODE = 0.995          # допущение: доступность одного узла/сервиса 99,5%
HOURS = 8760

def k_of_n(k, n, a=A_NODE):
    """Система работает, если исправны не менее k из n узлов."""
    return sum(comb(n, i) * a**i * (1 - a)**(n - i) for i in range(k, n + 1))

# (название, k, n) — сколько узлов нужно из скольки
components_ha = [
    ("Kafka (3 брокера, min.isr=2)", 2, 3),
    ("MinIO (4 узла, erasure coding, чтение нужно 2 из 4)", 2, 4),
    ("Оркестратор Airflow (2 реплики)", 1, 2),
    ("Spark/Flink обработка (2 воркера)", 1, 2),
    ("Каталог данных (2 реплики)", 1, 2),
    ("Сервис прогноза + Grafana (2 реплики)", 1, 2),
]
components_single = [(name, 1, 1) for name, _, _ in components_ha]

def serial(components):
    a = 1.0
    for _, k, n in components:
        a *= k_of_n(k, n)
    return a

a_single, a_ha = serial(components_single), serial(components_ha)
def downtime(a): return (1 - a) * HOURS

print("Доступность одного узла:", A_NODE)
for name, k, n in components_ha:
    print(f"  {name}: {k_of_n(k, n)*100:.4f}%")
print(f"Без резервирования: {a_single*100:.3f}%  простой {downtime(a_single):.1f} ч/год")
print(f"С резервированием:  {a_ha*100:.3f}%  простой {downtime(a_ha):.2f} ч/год")

# ---------- 2. TCO за 3 года (руб.) ----------
YEARS = 3
FTE_YEAR = 3_000_000       # допущение: годовая стоимость одного инженера
scen = {
  "On-prem": {
    "capex": {"Серверы (6 узлов)": 7_200_000, "Сеть и СХД": 900_000},
    "opex_year": {"Электричество и стойки": 360_000, "Поддержка оборудования (10% capex)": 810_000,
                  "Команда (2.0 FTE)": 2.0 * FTE_YEAR},
  },
  "Cloud": {
    "capex": {},
    "opex_year": {"Вычисления (ВМ, Kafka, Spark)": 5_400_000, "Хранилище 10 ТБ": 360_000,
                  "Трафик и бэкапы": 240_000, "Команда (1.0 FTE)": 1.0 * FTE_YEAR},
  },
  "Hybrid": {
    "capex": {"Серверы on-prem (3 узла)": 3_600_000, "Сеть и СХД": 500_000},
    "opex_year": {"Электричество и стойки": 180_000, "Поддержка оборудования (10% capex)": 410_000,
                  "Облако: streaming и модель": 2_400_000, "Облако: хранилище и бэкапы": 240_000,
                  "Команда (1.5 FTE)": 1.5 * FTE_YEAR},
  },
}
res = {}
print("\nTCO за", YEARS, "года:")
for name, s in scen.items():
    capex = int(sum(s["capex"].values())); opex = int(sum(s["opex_year"].values()))
    total = capex + opex * YEARS
    res[name] = {"capex": capex, "opex_year": opex, "tco": total}
    print(f"  {name}: capex {capex:,} + opex {opex:,}/год x {YEARS} = {total:,}".replace(",", " "))

json.dump({"availability": {"single_percent": round(a_single*100, 3), "ha_percent": round(a_ha*100, 3),
           "downtime_single_h": round(downtime(a_single), 1), "downtime_ha_h": round(downtime(a_ha), 2)},
           "tco_rub": res}, open("/output/calc.json", "w"), ensure_ascii=False, indent=2)
