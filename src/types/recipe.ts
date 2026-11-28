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

// The recipe shown in the app: either a saved one (id set) or one just extracted from a URL.
export type Recipe = {
  id: number | null;
  name: string;
  ingredients: Ingredient[];
};
