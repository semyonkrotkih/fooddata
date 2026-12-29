import os
import traceback
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from contracts.fooddata_contracts import (AppleSignIn, GoogleSignIn, Ingredient, Nutrient, Recipe, RecipeFact,
                                         SavedRecipeIngredients, SessionResponse, User)
from config import ANTHROPIC_API_KEY
from modules.food_matcher import get_pairs_and_embeddings, match_food
from modules.nutrition_calculator import calculate, grams_per_food
from modules import auth, recipe_provider
from modules.auth import CurrentUser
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


# Sign-in and the health probes (at the end) are the only endpoints that do not require a session token
@app.post("/auth/google")
def sign_in_google(body: GoogleSignIn) -> SessionResponse:
    user = auth.sign_in_with_google(body.idToken)
    return SessionResponse(token=auth.issue_session_token(user), user=user)

@app.post("/auth/apple")
def sign_in_apple(body: AppleSignIn) -> SessionResponse:
    user = auth.sign_in_with_apple(body.identityToken, body.fullName)
    return SessionResponse(token=auth.issue_session_token(user), user=user)

# Called with "X-ZUMO-AUTH: <authenticationToken from /.auth/login/aad>"; Easy Auth checks it
# and passes the user on in X-MS-CLIENT-PRINCIPAL* headers
@app.post("/auth/microsoft")
def sign_in_microsoft(request: Request) -> SessionResponse:
    user = auth.sign_in_with_microsoft(request)
    return SessionResponse(token=auth.issue_session_token(user), user=user)


# Every endpoint on this router requires "Authorization: Bearer <session token>" and
# answers 401 without one. Add `user: CurrentUser` to an endpoint to get the signed-in user.
api = APIRouter(dependencies=[Depends(auth.get_current_user)])

@api.get("/auth/me")
def me(user: CurrentUser) -> User:
    return user

@api.get("/list_recipes")
def list_recipes() -> list[Recipe]:
    return recipe_provider.fetch_all()

@api.get("/fetch_recipe")
def fetch_recipe(recipeId: int) -> SavedRecipeIngredients:
    # Full rows (with Id and FoodId) so the app can edit and post them back
    return SavedRecipeIngredients(ingredients=recipe_provider.fetch_ingredients(recipeId))

@api.get("/get_matches")
def get_matches(query: str, threshold: float = 0.7, top_count: int = 5):
    pairs, cleaned_pairs, db_embeddings = get_pairs_and_embeddings()
    matches, cleaned_query = match_food(cleaned_pairs, db_embeddings, query, threshold, top_count)
    return {
        "cleaned_query": cleaned_query,
        "matches": [
            {"food_id": key, "food_name": pairs[idx].value, "score": score}
            for key, score, idx in matches
        ],
    }


@api.get("/extract_ingredients")
def extract_ingredients(url: str) -> list[Ingredient]:

    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="URL must start with http:// or https://")

    return extract_recipe_ingredients(url, ANTHROPIC_API_KEY)

@api.post("/post_recipe")
def post_recipe(recipe: Recipe, user: CurrentUser) -> int:
    # A recipe without an Id is new; one with an Id updates its ingredients
    if recipe.Id is None:
        recipeId = recipe_provider.create(recipe, user.Id)
    else:
        recipe_provider.update(recipe)
        recipeId = recipe.Id

    return recipeId

@api.get("/get_recipe_facts")
def get_recipe_facts(recipeId: int) -> list[RecipeFact]:
    return recipe_provider.get_recipe_facts(recipeId)

@api.post("/nutrients")
def get_nutrients(recipeId: int) -> list[Nutrient]:
    # Ingredients not matched to a food (only an UnknownFoodId) have no nutrition data
    # and are skipped; volumes are converted to grams via the food's density
    amounts = grams_per_food([(i.FoodId, i.Quantity, i.Units)
                              for i in recipe_provider.fetch_ingredients(recipeId)])
    if not amounts:
        return []

    return calculate(amounts)

app.include_router(api)


#´´´´´´ Health ´´´´´´´#
# On `app`, not the protected router: probes call these without a session token
@app.get("/health/live")
def get_liveliness() -> bool:
    return True

@app.get("/health/ready")
def get_readiness() -> bool:
    pairs, _, _ = get_pairs_and_embeddings()
    return bool(pairs)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
