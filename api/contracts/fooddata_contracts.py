
from pydantic import BaseModel

class FoodData(BaseModel):
    key: int
    value: str

class Ingredient(BaseModel):
    ingredientName: str
    amount: float | None
    units: str | None

class RecipeIngredients(BaseModel):
    ingredients: list[Ingredient]

class Nutrient(BaseModel):
    Name: str
    Value: float
    Min: float
    Median: float
    Max: float
    NumberOfDeterminations: int

class RecipeIngredient(BaseModel):
    Id: int | None = None
    Name: str
    DanishName: str
    FoodId: int | None
    Quantity: float
    Units: str
    UnknownFoodId: int | None = None

class SavedRecipeIngredients(BaseModel):
    ingredients: list[RecipeIngredient]

class Recipe(BaseModel):
    Id: int | None = None
    Name: str
    DanishName: str
    Ingredients: list[RecipeIngredient] = []

class RecipeFact(BaseModel):
    FactName: str
    Quantity: int | None
    Units: str

# Facts stored per recipe: fact name -> (ComponentId in [dbo].[Components], units)
RECIPE_FACTS: dict[str, tuple[int, str]] = {
    'energy': (356, 'kcal'),
    'protein': (218, 'g'),
    'fat': (141, 'g'),
    'carbohydrates': (172, 'g'),
}

class User(BaseModel):
    # Users.Id: the signed-in user's ID, to store alongside posted data
    Id: int
    Email: str | None = None
    Name: str | None = None

class GoogleSignIn(BaseModel):
    # The ID token from GoogleSignin.signIn() in the app
    idToken: str

class AppleSignIn(BaseModel):
    # The identityToken from AppleAuthentication.signInAsync() in the app
    identityToken: str
    # Apple sends the name to the app on the first sign-in only (it is not in the token)
    fullName: str | None = None

class SessionResponse(BaseModel):
    # Send as "Authorization: Bearer <token>" on every other API request
    token: str
    user: User
