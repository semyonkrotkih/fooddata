// Field names mirror the backend contracts (fooddata_api/contracts/fooddata_contracts.py).
export type Ingredient = {
  ingredientName: string;
  amount: number | null;
  units: string | null;
};

// Item returned by /list_recipes.
export type RecipeSummary = {
  Id: number;
  Name: string;
  DanishName: string;
};

// Item of /get_recipe_facts: a stored nutrition fact of a recipe (sum over its ingredients).
export type RecipeFact = {
  FactName: string;
  Quantity: number | null;
  Units: string;
};

// Request body for /post_recipe.
export type RecipeIngredientInput = {
  Id: number | null;
  Name: string;
  DanishName: string;
  FoodId: number | null;
  Quantity: number;
  Units: string;
};

export type RecipeInput = {
  Id: number | null;
  Name: string;
  DanishName: string;
  Ingredients: RecipeIngredientInput[];
};

// Item of /fetch_recipe: a stored recipe ingredient.
export type SavedRecipeIngredient = RecipeIngredientInput & { Id: number };

// An ingredient shown in the app. For one just extracted from a URL, id, nameDanish
// and foodId are null until the recipe is saved.
export type RecipeItem = {
  id: number | null;
  ingredientName: string;
  amount: number | null;
  units: string | null;
  nameDanish: string | null;
  foodId: number | null;
};

// The recipe shown in the app: either a saved one (id set) or one just extracted from a URL.
export type Recipe = {
  id: number | null;
  name: string;
  ingredients: RecipeItem[];
};
