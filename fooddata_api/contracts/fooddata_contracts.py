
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
