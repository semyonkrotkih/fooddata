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

// One saved row: the recipe ingredient and the food chosen for it (if any).
export type IngredientSelection = {
  ingredient: string;
  amount: number | null;
  units: string | null;
  foodId: number | null;
  foodName: string | null;
};
