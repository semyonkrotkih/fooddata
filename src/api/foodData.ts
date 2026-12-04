import type { FindFoodsResponse, Nutrient } from '../types/food';
import { getJson, postJson } from './client';

type FindFoodsOptions = {
  threshold?: number;
  topCount?: number;
  signal?: AbortSignal;
};

export function findFoods(
  query: string,
  { threshold = 0.85, topCount = 5, signal }: FindFoodsOptions = {},
): Promise<FindFoodsResponse> {
  return getJson<FindFoodsResponse>(
    '/get_matches',
    { query, threshold: String(threshold), top_count: String(topCount) },
    signal,
  );
}

// The backend sums the nutrients of the recipe's stored ingredients.
export function getRecipeNutrients(recipeId: number): Promise<Nutrient[]> {
  return postJson<Nutrient[]>(`/nutrients?recipeId=${encodeURIComponent(recipeId)}`, undefined);
}
