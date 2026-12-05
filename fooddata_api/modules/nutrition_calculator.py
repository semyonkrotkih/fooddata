import pyodbc

from config import SQL_CONNECTION_STRING
from contracts.fooddata_contracts import Nutrient

# Grams per unit for the weight units that can be converted
GRAMS_PER_UNIT = {
    "mg": 0.001,
    "g": 1, "gr": 1, "gram": 1,
    "kg": 1000, "kilo": 1000, "kilogram": 1000,
}

def to_grams(quantity: float, units: str | None) -> float:
    """Converts a quantity to grams; 0 for units that are not a weight (spsk., stk., ...)."""
    unit = (units or "").strip().lower().rstrip(".")
    return quantity * GRAMS_PER_UNIT.get(unit, 0)

def calculate(amounts: dict[int, float]) -> list[Nutrient]:
    placeholders = ",".join("?" * len(amounts))
    sql = f"""
        SELECT c.NameDanish, fc.ComponentId, fc.FoodId,
               ISNULL(fc.ResVal, 0) val, ISNULL(fc.Min, 0) min_val,
               ISNULL(fc.Median, 0) median_val, ISNULL(fc.Max, 0) max_val,
               ISNULL(fc.NumberOfDeterminations, 0) NumberOfDeterminations
        FROM [dbo].[FoodComponents] fc
        INNER JOIN [dbo].[Components] c ON c.Id = fc.ComponentId
        WHERE fc.FoodId IN ({placeholders})
    """
    with pyodbc.connect(SQL_CONNECTION_STRING) as conn:
        rows = conn.cursor().execute(sql, *amounts.keys()).fetchall()

    # DB values are per 100 g, so each food contributes value * grams / 100
    totals: dict[int, Nutrient] = {}
    for row in rows:
        factor = amounts[row.FoodId] / 100
        total = totals.setdefault(row.ComponentId, Nutrient(
            Name=row.NameDanish, Value=0, Min=0, Median=0, Max=0, NumberOfDeterminations=0))
        total.Value += float(row.val) * factor
        total.Min += float(row.min_val) * factor
        total.Median += float(row.median_val) * factor
        total.Max += float(row.max_val) * factor
        total.NumberOfDeterminations += int(row.NumberOfDeterminations)

    return [totals[component_id] for component_id in sorted(totals)]