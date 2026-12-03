import os
import traceback
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from contracts.fooddata_contracts import Ingredient, Nutrient, Recipe, RecipeIngredients
from fooddata_api.config import ANTHROPIC_API_KEY
from modules.food_matcher import get_pairs_and_embeddings, match_food
from modules.nutrition_calculator import calculate
from modules import recipe_provider
from modules.recipe_provider import extract_ingredients as extract_recipe_ingredients

app = FastAPI()

# Return the stack trace of unhandled exceptions in the 500 response body.
# On by default; set SHOW_STACK_TRACES=false to return only a generic error.
# HTTPExceptions raised by the endpoints keep their own status code and detail.
SHOW_STACK_TRACES = os.getenv("SHOW_STACK_TRACES", "true").lower() in ("1", "true", "yes")

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    content = {"detail": "Internal Server Error"}
    if SHOW_STACK_TRACES:
        content.update({
            "error": f"{type(exc).__name__}: {exc}",
            "path": request.url.path,
            "traceback": traceback.format_exception(exc),
        })
    return JSONResponse(status_code=500, content=content)

@app.get("/list_recipes")
def list_recipes() -> list[Recipe]:
    return recipe_provider.fetch_all()

@app.get("/fetch_recipe")
def fetch_recipe(recipeId: int) -> RecipeIngredients:
    return RecipeIngredients(ingredients=[
        Ingredient(ingredientName=i.DanishName, amount=i.Quantity, units=i.Units)
        for i in recipe_provider.fetch_ingredients(recipeId)
    ])

@app.get("/get_matches")
def get_matches(query: str, threshold: float = 0.7, top_count: int = 5, force: bool = False):
    pairs, cleaned_pairs, db_embeddings = get_pairs_and_embeddings(force)
    matches, cleaned_query = match_food(cleaned_pairs, db_embeddings, query, threshold, top_count)
    return {
        "cleaned_query": cleaned_query,
        "matches": [
            {"food_id": key, "food_name": pairs[idx].value, "score": score}
            for key, score, idx in matches
        ],
    }


@app.get("/extract_ingredients")
def extract_ingredients(url: str) -> list[Ingredient]:
    if ANTHROPIC_API_KEY is None:
        raise HTTPException(status_code=500, detail="Claude API key is not set. Keyvault URL:  " + os.environ["KEY_VAULT_URL"])
    else:
        raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY is not None. Keyvault URL:  " + os.environ["KEY_VAULT_URL"])
    
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="URL must start with http:// or https://")

    return extract_recipe_ingredients(url)

@app.post("/post_recipe")
def post_recipe(recipe: Recipe) -> int:
    # A recipe without an Id is new; one with an Id updates its ingredients' food links
    if recipe.Id is None:
        recipeId = recipe_provider.create(recipe)
    else:
        recipe_provider.update(recipe)
        recipeId = recipe.Id

    return recipeId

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

@app.post("/nutrients")
def get_nutrients(recipeId: int) -> list[Nutrient]:
    amounts: dict[int, float] = {}
    for ingredient in recipe_provider.fetch_ingredients(recipeId):
        # Ingredients not matched to a food (only an UnknownFoodId) have no nutrition data
        if ingredient.FoodId is None:
            continue
        grams = to_grams(ingredient.Quantity, ingredient.Units)
        amounts[ingredient.FoodId] = amounts.get(ingredient.FoodId, 0) + grams
    if not amounts:
        return []

    return calculate(amounts)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
