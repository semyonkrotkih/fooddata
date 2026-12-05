export type FoodMatch = {
  food_id: number;
  food_name: string;
  score: number;
};

export type FindFoodsResponse = {
  cleaned_query: string;
  matches: FoodMatch[];
};

// Item returned by /nutrients: a nutrient's total for the whole recipe.
export type Nutrient = {
  Name: string;
  Value: number;
  Min: number;
  Median: number;
  Max: number;
  NumberOfDeterminations: number;
};

// Units the user can pick for an ingredient.
export const UNITS = ['g', 'mg', 'kg', 'tsk', 'spsk', 'stk', 'dl', 'l', 'kop', 'portion'] as const;

// The user's choice for one recipe ingredient. Every field may be empty while editing.
// foodId is null when the name doesn't match a known food (a user-typed food).
export type IngredientEdit = {
  nameDanish: string;
  foodId: number | null;
  quantity: number | null;
  unit: string | null;
};
