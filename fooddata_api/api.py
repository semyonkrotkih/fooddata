import os
import traceback
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from contracts.fooddata_contracts import Ingredient, Nutrient, Recipe, RecipeIngredients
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
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="URL must start with http:// or https://")

    return extract_recipe_ingredients(url)

@app.post("/post_recipe")
def post_recipe(recipe: Recipe) -> list[Nutrient]:
    if recipe.Id is None:
        recipe_provider.update(recipe)
        recipeId = recipe.Id
    else:
        recipeId = recipe_provider.create(recipe)

    return recipeId

@app.post("/nutrients")
def get_nutrients(recipeId: int) -> list[Nutrient]:
    amounts: dict[int, float] = {}
    for ingredient in recipe_provider.fetch_ingredients(recipeId):
        # Ingredients not matched to a food (only an UnknownFoodId) have no nutrition data
        if ingredient.FoodId is None:
            continue
        amounts[ingredient.FoodId] = amounts.get(ingredient.FoodId, 0) + ingredient.Quantity
    if not amounts:
        return []

    return calculate(amounts)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
