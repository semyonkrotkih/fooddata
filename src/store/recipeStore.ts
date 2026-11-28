import { useSyncExternalStore } from 'react';
import type { Recipe } from '../types/recipe';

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

// Records the id and name a new recipe got when saved.
export function markRecipeSaved(id: number, name: string) {
  if (state.recipe) update({ recipe: { ...state.recipe, id, name } });
}

export function getRecipe() {
  return state.recipe;
}

export function useRecipe() {
  return useSyncExternalStore(subscribe, getRecipe, getRecipe);
}

