import type { Ingredient, RecipeInput, RecipeSummary } from '../types/recipe';
import { getJson, postJson } from './client';

export function readRecipe(url: string): Promise<Ingredient[]> {
  return getJson<Ingredient[]>('/extract_ingredients', { url });
}

export function listRecipes(): Promise<RecipeSummary[]> {
  return getJson<RecipeSummary[]>('/list_recipes', {});
}

export async function fetchRecipe(recipeId: number): Promise<Ingredient[]> {
  const res = await getJson<{ ingredients: Ingredient[] }>('/fetch_recipe', {
    recipeId: String(recipeId),
  });
  return res.ingredients;
}

// Returns the id of the created (or updated) recipe.
export function postRecipe(recipe: RecipeInput): Promise<number> {
  return postJson<number>('/post_recipe', recipe);
}
