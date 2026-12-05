import type {
  Ingredient,
  RecipeFact,
  RecipeInput,
  RecipeItem,
  RecipeSummary,
  SavedRecipeIngredient,
} from '../types/recipe';
import { getJson, postJson } from './client';

export async function readRecipe(url: string): Promise<RecipeItem[]> {
  const ingredients = await getJson<Ingredient[]>('/extract_ingredients', { url });
  return ingredients.map((i) => ({
    id: null,
    ingredientName: i.ingredientName,
    amount: i.amount,
    units: i.units,
    nameDanish: null,
    foodId: null,
  }));
}

export function listRecipes(): Promise<RecipeSummary[]> {
  return getJson<RecipeSummary[]>('/list_recipes', {});
}

export function getRecipeFacts(recipeId: number): Promise<RecipeFact[]> {
  return getJson<RecipeFact[]>('/get_recipe_facts', { recipeId: String(recipeId) });
}

export async function fetchRecipe(recipeId: number): Promise<RecipeItem[]> {
  const res = await getJson<{ ingredients: SavedRecipeIngredient[] }>('/fetch_recipe', {
    recipeId: String(recipeId),
  });
  return res.ingredients.map((i) => ({
    id: i.Id,
    ingredientName: i.Name,
    amount: i.Quantity,
    units: i.Units,
    nameDanish: i.DanishName,
    foodId: i.FoodId,
  }));
}

// Creates the recipe when Id is null, otherwise updates its ingredients (matched by Id).
// Returns the recipe's id.
export function postRecipe(recipe: RecipeInput): Promise<number> {
  return postJson<number>('/post_recipe', recipe);
}
