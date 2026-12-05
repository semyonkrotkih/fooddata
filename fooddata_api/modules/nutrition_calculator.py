import pyodbc

from config import SQL_CONNECTION_STRING
from contracts.fooddata_contracts import Nutrient

# Grams per unit for the weight units
GRAMS_PER_UNIT = {
    "mg": 0.001,
    "g": 1, "gr": 1, "gram": 1,
    "kg": 1000, "kilo": 1000, "kilogram": 1000,
}

# Millilitres per unit for the volume units (Danish standard kitchen measures)
ML_PER_UNIT = {
    "ml": 1, "cl": 10, "dl": 100, "l": 1000, "liter": 1000, "litre": 1000,
    "spsk": 15, "tsk": 5, "knsp": 0.5,
    "tbsp": 15, "tsp": 5, "cup": 240, "cups": 240,
}

# [dbo].[Components] Id of "Massefylde" (density), stored in g/ml
DENSITY_COMPONENT_ID = 363
# Used when neither the food nor any food in its group has a density (water)
DEFAULT_DENSITY = 1.0


def _normalize_unit(units: str | None) -> str:
    return (units or "").strip().lower().rstrip(".")


def get_densities(food_ids: list[int], cursor: pyodbc.Cursor) -> dict[int, float]:
    """Returns the density in g/ml of each food.

    A food without its own density gets the average density of the foods in its
    group, and DEFAULT_DENSITY when no food in its group has one.
    """
    if not food_ids:
        return {}
    sql = f"""
        SELECT f.Id AS FoodId, own.ResVal AS OwnDensity, grp.AvgDensity AS GroupDensity
        FROM [dbo].[Foods] f
        LEFT JOIN [dbo].[FoodComponents] own
            ON own.FoodId = f.Id AND own.ComponentId = ? AND own.ResVal > 0
        LEFT JOIN (
            SELECT gf.GroupId, AVG(gfc.ResVal) AS AvgDensity
            FROM [dbo].[FoodComponents] gfc
            INNER JOIN [dbo].[Foods] gf ON gf.Id = gfc.FoodId
            WHERE gfc.ComponentId = ? AND gfc.ResVal > 0
            GROUP BY gf.GroupId
        ) grp ON grp.GroupId = f.GroupId
        WHERE f.Id IN ({",".join("?" * len(food_ids))})
    """
    rows = cursor.execute(sql, DENSITY_COMPONENT_ID, DENSITY_COMPONENT_ID, *food_ids).fetchall()
    densities = {food_id: DEFAULT_DENSITY for food_id in food_ids}
    for row in rows:
        density = row.OwnDensity if row.OwnDensity is not None else row.GroupDensity
        if density is not None:
            densities[row.FoodId] = float(density)
    return densities


def grams_per_food(ingredients: list[tuple[int | None, float | None, str | None]],
                   cursor: pyodbc.Cursor | None = None) -> dict[int, float]:
    """Sums the grams of each food over (FoodId, Quantity, Units) ingredients.

    Weight units are converted directly; volume units (l, dl, spsk., tsk., ...)
    via the food's density. Ingredients without a FoodId or with other units
    (stk., ...) are skipped. Pass a cursor to run inside the caller's transaction.
    """
    grams: dict[int, float] = {}
    volumes: dict[int, float] = {}  # ml per food, converted once densities are known
    for food_id, quantity, units in ingredients:
        if food_id is None or not quantity:
            continue
        unit = _normalize_unit(units)
        if unit in GRAMS_PER_UNIT:
            grams[food_id] = grams.get(food_id, 0) + float(quantity) * GRAMS_PER_UNIT[unit]
        elif unit in ML_PER_UNIT:
            volumes[food_id] = volumes.get(food_id, 0) + float(quantity) * ML_PER_UNIT[unit]

    if volumes:
        if cursor is not None:
            densities = get_densities(list(volumes), cursor)
        else:
            with pyodbc.connect(SQL_CONNECTION_STRING) as conn:
                densities = get_densities(list(volumes), conn.cursor())
        for food_id, ml in volumes.items():
            grams[food_id] = grams.get(food_id, 0) + ml * densities[food_id]

    return grams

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