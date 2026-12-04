import { useSyncExternalStore } from 'react';
import type { Recipe, RecipeItem } from '../types/recipe';

// Minimal app-wide store shared between pages.
type State = {
  recipe: Recipe | null;
};

let state: State = { recipe: null };
const listeners = new Set<() => void>();

function update(next: Partial<State>) {
  state = { ...state, ...next };
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function setRecipe(recipe: Recipe | null) {
  update({ recipe });
}

// Records the recipe as stored: its id, name and ingredients as the backend returned them.
export function markRecipeSaved(id: number, name: string, ingredients: RecipeItem[]) {
  if (state.recipe) update({ recipe: { ...state.recipe, id, name, ingredients } });
}

export function getRecipe() {
  return state.recipe;
}

export function useRecipe() {
  return useSyncExternalStore(subscribe, getRecipe, getRecipe);
}

