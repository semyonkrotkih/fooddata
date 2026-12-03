import os

import pyodbc
import re
import anthropic

from fastapi import HTTPException
import requests

from contracts.fooddata_contracts import Ingredient, Recipe, RecipeIngredient, RecipeIngredients
from config import SQL_CONNECTION_STRING
from modules import food_provider



def extract_ingredients(url: str, apiKey: str) -> list[Ingredient]:

    raise HTTPException(status_code=500, detail="Claude API key is not set. API KEY:  " + apiKey)
    if apiKey is None or apiKey.strip() == "":
        raise HTTPException(status_code=500, detail="Claude API key is not set. Keyvault URL:  " + os.environ["KEY_VAULT_URL"])
    try:
        page = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        page.raise_for_status()
    except requests.RequestException as e:
        raise HTTPException(status_code=502, detail=f"Could not fetch URL: {e}")

    claude = anthropic.Anthropic(api_key=apiKey)
    # Scripts and styles carry no recipe content and can be most of the page's tokens
    html = re.sub(r"<(script|style|svg)\b[^>]*>.*?</\1>", "", page.text, flags=re.DOTALL | re.IGNORECASE)

    if claude.api_key is None:
        raise HTTPException(status_code=500, detail="Claude API key is not set. Keyvault URL:  " + os.environ["KEY_VAULT_URL"])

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
        """
    with pyodbc.connect(SQL_CONNECTION_STRING) as conn:
        rows = conn.cursor().execute(sql).fetchall()

    return [RecipeIngredient(Id=row.Id, Name=row.Name, DanishName=row.NameDanish,
                              FoodId=row.FoodId, Quantity=row.Quantity, Units=row.Units) 
                              for row in rows if row.NameDanish]

def create(recipe: Recipe) -> int:
    recipe_sql = """
            INSERT INTO [dbo].[Recipes] ([Name], [NameDanish])
            OUTPUT INSERTED.Id
            VALUES (?, ?)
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
        recipe_id = cursor.execute(recipe_sql, recipe.Name, recipe.DanishName).fetchval()

        for ingredient in recipe.Ingredients:
            if ingredient.FoodId is None:
                ingredient.UnknownFoodId = food_provider.get_or_create_unknown(ingredient.DanishName, cursor)

        if recipe.Ingredients:
            cursor.executemany(ingredient_sql, [
                (i.Name, i.DanishName, i.FoodId, i.UnknownFoodId, recipe_id, i.Quantity, i.Units)
                for i in recipe.Ingredients
            ])

    return recipe_id


def update(recipe: Recipe) -> bool:
    """Updates the food link of each of the recipe's ingredients.

    An ingredient with a FoodId is linked to that food. One without is linked to the
    unknown food with its Danish name, which is created if it does not exist yet.
    """
    sql = """
            UPDATE [dbo].[RecipeIngredients]
            SET [FoodId] = ?, [UnknownFoodId] = ?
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
                                      ingredient.Id, recipe.Id).rowcount

    return updated == len(recipe.Ingredients)
