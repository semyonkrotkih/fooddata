import type { FindFoodsResponse, FoodAmount, Nutrient } from '../types/food';
import { getJson, postJson } from './client';

export function findFoods(query: string, threshold = 0.85): Promise<FindFoodsResponse> {
  return getJson<FindFoodsResponse>('/get_matches', {
    query,
    threshold: String(threshold),
  });
}

export function getFoodNutrients(foods: FoodAmount[]): Promise<Nutrient[]> {
  return postJson<Nutrient[]>('/nutrients', foods);
}
