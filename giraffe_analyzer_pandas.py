import sys
import pandas as pd

CSV_PATH = r"giraffes_info.csv"

COL_NAME = "Название (RU)"
COL_LEVEL = "Уровень (вид/подвид)"
COL_PARENT = "Вид"
COL_POP = "Численность (оценка 2025)"
COL_TREND = "Тренд популяции"
COL_STATUS = "Статус IUCN"


def print_header(title):
    print("\n" + "=" * 60)
    print(title.center(60))
    print("=" * 60)


def clean_population(s: pd.Series) -> pd.Series:
    """'~140 000' / '43 926' -> 140000 / 43926 (int), нечисловое -> NaN."""
    return pd.to_numeric(s.astype(str).str.replace(r"[^0-9]", "", regex=True),
                         errors="coerce")


def load_data(path=CSV_PATH) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8-sig")
    df["_pop"] = clean_population(df[COL_POP])
    return df


def species_table(df: pd.DataFrame) -> pd.DataFrame:
    """Виды (без сводной строки 'Giraffa spp.') с численностью."""
    sp = df[(df[COL_LEVEL] == "Вид") & (df[COL_PARENT] == "-") &
            (df["Научное название"] != "Giraffa spp.")].copy()
    return sp.sort_values("_pop", ascending=False)


def summary(df: pd.DataFrame):
    print_header("ОБЩАЯ СВОДКА")
    n_species = len(species_table(df))
    n_sub = len(df[df[COL_LEVEL] == "Подвид"])
    total = int(df.loc[df["Научное название"] == "Giraffa spp.", "_pop"].iloc[0])
    print(f"Всего записей: {len(df)}")
    print(f"Видов: {n_species}, подвидов: {n_sub}")
    print(f"Общая численность (оценка 2025): {total:,}".replace(",", " "))


def species_stats(df: pd.DataFrame):
    print_header("ЧИСЛЕННОСТЬ ПО ВИДАМ")
    sp = species_table(df)
    total = sp["_pop"].sum()
    share = (sp["_pop"] / total * 100).round(1)
    for (_, r), sh in zip(sp.iterrows(), share):
        print(f"{r[COL_NAME]:<20} {int(r['_pop']):>8,}  ({sh:5.1f}%)  {r[COL_TREND]}".replace(",", " "))


def subspecies_by_species(df: pd.DataFrame):
    print_header("ПОДВИДЫ ВНУТРИ ВИДОВ")
    subs = df[df[COL_LEVEL] == "Подвид"].sort_values("_pop", ascending=False)
    for parent, group in subs.groupby(COL_PARENT, sort=False):
        print(f"\n{parent}:")
        for _, r in group.iterrows():
            print(f"  - {r[COL_NAME]:<35} {int(r['_pop']):>8,}  [{r[COL_STATUS]}]".replace(",", " "))


def iucn_stats(df: pd.DataFrame):
    print_header("РАСПРЕДЕЛЕНИЕ ПО СТАТУСАМ IUCN (все таксоны)")
    tmp = df.copy()
    tmp["Статус"] = tmp[COL_STATUS].str.split("(").str[0].str.strip()
    agg = tmp.groupby("Статус").agg(таксонов=(COL_NAME, "count"),
                                    особей=("_pop", "sum")).sort_values("особей", ascending=False)
    print(agg.to_string())


def vulnerable(df: pd.DataFrame):
    print_header("НАИБОЛЕЕ УЯЗВИМЫЕ ТАКСОНЫ (< 3000 особей)")
    at_risk = df[df["_pop"] < 3000].sort_values("_pop")
    for _, r in at_risk.iterrows():
        print(f"{int(r['_pop']):>7,}  {r[COL_NAME]:<32} {r[COL_STATUS]:<40} {r['Распространение']}".replace(",", " "))


def trends(df: pd.DataFrame):
    print_header("ТРЕНДЫ ПОПУЛЯЦИЙ (виды)")
    for _, r in species_table(df).iterrows():
        print(f"{r[COL_NAME]:<20} -> {r[COL_TREND]}")


def search(df: pd.DataFrame, keyword: str):
    print_header(f"ПОИСК: «{keyword}»")
    mask = df.apply(lambda row: row.astype(str).str.contains(keyword, case=False).any(), axis=1)
    found = df[mask]
    if found.empty:
        print("Ничего не найдено.")
    for _, r in found.iterrows():
        print(f"- {r[COL_NAME]} ({r['Научное название']}): {r['Распространение']}")


def make_charts(df: pd.DataFrame):
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("\nmatplotlib не установлен — графики пропущены.")
        print("Установите: python -m pip install matplotlib")
        return

    sp = species_table(df)
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    # 1. Столбчатая диаграмма численности
    bars = axes[0].bar(sp[COL_NAME], sp["_pop"],
                       color=["#c98a3d", "#a0622d", "#8c4b1f", "#6e3813"])
    for b, p in zip(bars, sp["_pop"]):
        axes[0].text(b.get_x() + b.get_width() / 2, b.get_height() + 800,
                     f"{int(p):,}".replace(",", " "), ha="center", fontsize=9)
    axes[0].set_title("Численность видов жирафов (оценка 2025)")
    axes[0].set_ylabel("Особей")
    axes[0].tick_params(axis="x", rotation=20)
    axes[0].set_ylim(0, sp["_pop"].max() * 1.15)

    # 2. Круговая диаграмма статусов IUCN
    statuses = sp[COL_STATUS].str.split("(").str[0].str.strip()
    counts = statuses.value_counts()
    axes[1].pie(counts.values, labels=counts.index, autopct="%1.0f%%",
                startangle=90, colors=["#d64545", "#e8a04c", "#6aa84f"])
    axes[1].set_title("Статусы IUCN по видам")

    plt.tight_layout()
    plt.savefig("giraffe_analysis.png", dpi=150)
    print("\nГрафики сохранены в giraffe_analysis.png")


def main():
    try:
        df = load_data()
    except FileNotFoundError:
        sys.exit(f"Файл {CSV_PATH} не найден. Положите его рядом со скриптом.")

    summary(df)
    species_stats(df)
    subspecies_by_species(df)
    iucn_stats(df)
    vulnerable(df)
    trends(df)
    make_charts(df)

    print_header("ПОИСК ПО КЛЮЧЕВОМУ СЛОВУ")
    kw = input("Введите слово (страна, угроза, вид...) или Enter для выхода: ").strip()
    if kw:
        search(df, kw)


if __name__ == "__main__":
    main()
