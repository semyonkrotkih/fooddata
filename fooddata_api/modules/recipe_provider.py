import os

import pyodbc
import re
import anthropic

from fastapi import HTTPException
import requests

from contracts.fooddata_contracts import RECIPE_FACTS, Ingredient, Recipe, RecipeFact, RecipeIngredient, RecipeIngredients
from config import SQL_CONNECTION_STRING
from modules import food_provider
from modules.nutrition_calculator import grams_per_food


def extract_ingredients(url: str, apiKey: str) -> list[Ingredient]:

    try:
        page = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        page.raise_for_status()
    except requests.RequestException as e:
        raise HTTPException(status_code=502, detail=f"Could not fetch URL: {e}")

    claude = anthropic.Anthropic(api_key=apiKey)
    # Scripts and styles carry no recipe content and can be most of the page's tokens
    html = re.sub(r"<(script|style|svg)\b[^>]*>.*?</\1>", "", page.text, flags=re.DOTALL | re.IGNORECASE)

    response = claude.beta.messages.parse(
        model="claude-opus-5-5",
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=(
            "You extract recipe ingredients from HTML pages. Return every ingredient in the recipe, "
            "keeping ingredient names and units in the page's original language. "
            "amount is a number (convert fractions like 1/2 to 0.5); use null for amount or units "
            "when the recipe gives none (e.g. 'salt to taste'); try to convert units to grams when possible. "
            "If the page contains no recipe, return an empty list."
        ),
        messages=[{"role": "user", "content": html}],
        output_format=RecipeIngredients,
    )

    if response.stop_reason == "refusal":
        raise HTTPException(status_code=422, detail="Claude declined to process this page")
    return response.parsed_output.ingredients

def fetch_all() -> list[Recipe]:
    sql = f"""
            SELECT Id, Name, NameDanish
            FROM [dbo].[Recipes]
        """
    with pyodbc.connect(SQL_CONNECTION_STRING) as conn:
        rows = conn.cursor().execute(sql).fetchall()

    return [Recipe(Id=row.Id, Name=row.Name, DanishName=row.NameDanish) for row in rows if row.NameDanish]

def fetch_ingredients(id: int) -> list[RecipeIngredient]:
    sql = f"""
            SELECT Id, Name, NameDanish, FoodId, Quantity, Units
            FROM [dbo].[RecipeIngredients]
            WHERE RecipeId = '{id}'
            ORDER BY Id
        """
    with pyodbc.connect(SQL_CONNECTION_STRING) as conn:
        rows = conn.cursor().execute(sql).fetchall()

    return [RecipeIngredient(Id=row.Id, Name=row.Name, DanishName=row.NameDanish,
                              FoodId=row.FoodId, Quantity=row.Quantity, Units=row.Units) 
                              for row in rows if row.NameDanish]

def create(recipe: Recipe, userId: int) -> int:
    recipe_sql = """
            INSERT INTO [dbo].[Recipes] ([Name], [NameDanish], [UserId])
            OUTPUT INSERTED.Id
            VALUES (?, ?, ?)
        """
    ingredient_sql = """
            INSERT INTO [dbo].[RecipeIngredients]
                ([Name], [NameDanish], [FoodId], [UnknownFoodId], [RecipeId], [Quantity], [Units])
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """

    # pyodbc's connection context manager commits on success and rolls back on error,
    # so the recipe and its ingredients are inserted atomically
    with pyodbc.connect(SQL_CONNECTION_STRING) as conn:
        cursor = conn.cursor()
        recipe_id = cursor.execute(recipe_sql, recipe.Name, recipe.DanishName, userId).fetchval()

        for ingredient in recipe.Ingredients:
            if ingredient.FoodId is None:
                ingredient.UnknownFoodId = food_provider.get_or_create_unknown(ingredient.DanishName, cursor)

        if recipe.Ingredients:
            cursor.executemany(ingredient_sql, [
                (i.Name, i.DanishName, i.FoodId, i.UnknownFoodId, recipe_id, i.Quantity, i.Units)
                for i in recipe.Ingredients if i.Quantity is not None and i.Units is not None
            ])

        insert_or_update_recipe_facts(recipe_id, cursor)

    return recipe_id


def update(recipe: Recipe) -> bool:
    """Updates the Danish name, quantity, units and food link of each of the recipe's ingredients.

    An ingredient with a FoodId is linked to that food. One without is linked to the
    unknown food with its Danish name, which is created if it does not exist yet.
    """
    sql = """
            UPDATE [dbo].[RecipeIngredients]
            SET [FoodId] = ?, [UnknownFoodId] = ?, [NameDanish] = ?, [Quantity] = ?, [Units] = ?
            WHERE [Id] = ? AND [RecipeId] = ?
        """

    # All ingredients are updated in one transaction, rolled back if any update fails
    with pyodbc.connect(SQL_CONNECTION_STRING) as conn:
        cursor = conn.cursor()
        updated = 0
        for ingredient in recipe.Ingredients:
            if ingredient.FoodId is not None:
                ingredient.UnknownFoodId = None
                
            else:
                ingredient.UnknownFoodId = food_provider.get_or_create_unknown(ingredient.DanishName, cursor)

            updated += cursor.execute(sql, ingredient.FoodId, ingredient.UnknownFoodId,
                                      ingredient.DanishName, ingredient.Quantity, ingredient.Units,
                                      ingredient.Id, recipe.Id).rowcount

        insert_or_update_recipe_facts(recipe.Id, cursor)

    return updated == len(recipe.Ingredients)

def calculate_recipe_facts(recipeId: int, cursor: pyodbc.Cursor) -> dict[int, float]:
    """Sums each RECIPE_FACTS component over all of the recipe's ingredients.

    FoodComponents values are per 100 g, so each ingredient contributes
    ResVal * grams / 100. Volumes are converted to grams via the food's density.
    Ingredients without a FoodId, or whose units are neither a weight nor a volume,
    contribute nothing. Runs on the caller's cursor so it sees rows written
    earlier in the same transaction.
    """
    ingredient_sql = """
            SELECT [FoodId], [Quantity], [Units]
            FROM [dbo].[RecipeIngredients]
            WHERE [RecipeId] = ? AND [FoodId] IS NOT NULL
        """
    rows = cursor.execute(ingredient_sql, recipeId).fetchall()
    grams = grams_per_food([(row.FoodId, row.Quantity, row.Units) for row in rows], cursor)

    component_ids = [component_id for component_id, _ in RECIPE_FACTS.values()]
    totals = {component_id: 0.0 for component_id in component_ids}
    food_ids = [food_id for food_id, amount in grams.items() if amount > 0]
    if not food_ids:
        return totals

    component_sql = f"""
            SELECT [FoodId], [ComponentId], [ResVal]
            FROM [dbo].[FoodComponents]
            WHERE [FoodId] IN ({",".join("?" * len(food_ids))})
              AND [ComponentId] IN ({",".join("?" * len(component_ids))})
        """
    for row in cursor.execute(component_sql, *food_ids, *component_ids).fetchall():
        totals[row.ComponentId] += float(row.ResVal) * grams[row.FoodId] / 100

    return totals


def insert_or_update_recipe_facts(recipeId: int, cursor: pyodbc.Cursor) -> int:
    """Calculates the recipe's facts (energy, protein, fat, carbohydrates) and stores them in RecipeFacts.

    Each quantity is the sum of that component over all of the recipe's ingredients.
    If a fact with the same name already exists for the recipe, it is updated; otherwise, it is inserted.
    Returns the number of facts written.
    """
    sql = """
            MERGE [dbo].[RecipeFacts] AS target
            USING (VALUES (?, ?, ?, ?, ?)) AS source ([RecipeId], [ComponentId], [FactName], [Quantity], [Units])
            ON target.[RecipeId] = source.[RecipeId] AND target.[FactName] = source.[FactName]
            WHEN MATCHED THEN
                UPDATE SET target.[ComponentId] = source.[ComponentId],
                           target.[Quantity] = source.[Quantity], target.[Units] = source.[Units]
            WHEN NOT MATCHED THEN
                INSERT ([RecipeId], [ComponentId], [FactName], [Quantity], [Units])
                VALUES (source.[RecipeId], source.[ComponentId], source.[FactName], source.[Quantity], source.[Units]);
        """

    totals = calculate_recipe_facts(recipeId, cursor)
    written = 0
    for fact_name, (component_id, units) in RECIPE_FACTS.items():
        # RecipeFacts.Quantity is an int column
        written += cursor.execute(sql, recipeId, component_id, fact_name,
                                  round(totals[component_id]), units).rowcount
    return written


def get_recipe_facts(recipeId: int) -> list[RecipeFact]:
    """Returns the stored facts of the recipe, in the order of RECIPE_FACTS."""
    sql = """
            SELECT [FactName], [Quantity], [Units]
            FROM [dbo].[RecipeFacts]
            WHERE [RecipeId] = ?
        """
    with pyodbc.connect(SQL_CONNECTION_STRING) as conn:
        rows = conn.cursor().execute(sql, recipeId).fetchall()

    order = list(RECIPE_FACTS)
    facts = [RecipeFact(FactName=row.FactName, Quantity=row.Quantity, Units=row.Units) for row in rows]
    return sorted(facts, key=lambda f: order.index(f.FactName) if f.FactName in order else len(order))

