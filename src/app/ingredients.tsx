import { Redirect, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { findFoods } from '../api/foodData';
import { fetchRecipe, postRecipe } from '../api/recipe';
import { IngredientEditModal } from '../components/IngredientEditModal';
import { markRecipeSaved, useRecipe } from '../store/recipeStore';
import { UNITS, type IngredientEdit } from '../types/food';
import type { RecipeInput, RecipeItem } from '../types/recipe';

type RowState = IngredientEdit & {
  loading: boolean;
  error: string | null;
};

// Spellings the recipe extractor may return for the units the user can pick.
const UNIT_ALIASES: Record<string, string> = {
  gr: 'g',
  gram: 'g',
  milligram: 'mg',
  kilo: 'kg',
  kilogram: 'kg',
  teske: 'tsk',
  teskefuld: 'tsk',
  spiseske: 'spsk',
  spiseskefuld: 'spsk',
  stykke: 'stk',
  stk: 'stk',
  skefuld: 'spsk',
  dl: 'dl',
  deciliter: 'dl',
  liter: 'l',
  l: 'l',
  kop: 'kop',
  kopper: 'kop',
  portion: 'portion',
  portioner: 'portion',
};

// Maps an extracted unit onto one of UNITS; null when it isn't one of them.
function normalizeUnit(units: string | null): string | null {
  const unit = (units ?? '').trim().toLowerCase().replace(/\.$/, '');
  if ((UNITS as readonly string[]).includes(unit)) return unit;
  return UNIT_ALIASES[unit] ?? null;
}

function formatAmount(quantity: number | null, unit: string | null) {
  if (quantity == null) return unit ?? '';
  const amount = String(quantity).replace('.', ',');
  return unit ? `${amount} ${unit}` : amount;
}

function initialRow(item: RecipeItem, isSaved: boolean): RowState {
  // A stored ingredient keeps what was saved; a new one waits for its first match.
  if (isSaved) {
    return {
      loading: false,
      error: null,
      nameDanish: item.nameDanish ?? '',
      foodId: item.foodId,
      quantity: item.amount,
      unit: item.units || null,
    };
  }
  return {
    loading: true,
    error: null,
    nameDanish: '',
    foodId: null,
    quantity: item.amount,
    unit: normalizeUnit(item.units),
  };
}

function missingFields(row: RowState) {
  return {
    name: row.nameDanish.trim() === '',
    quantity: row.quantity == null,
    unit: !row.unit,
  };
}

function isComplete(row: RowState) {
  const missing = missingFields(row);
  return !missing.name && !missing.quantity && !missing.unit;
}

export default function IngredientsScreen() {
  const recipe = useRecipe();
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const ingredients = recipe?.ingredients ?? [];
  // A recipe opened from the saved list already has its foods; don't look up matches for it.
  const isSaved = recipe?.id != null;
  const [rows, setRows] = useState<RowState[]>(() =>
    ingredients.map((item) => initialRow(item, isSaved)),
  );
  // Whether a saved recipe has edits that are not stored yet.
  const [dirty, setDirty] = useState(false);
  const [editingIndex, setEditingIndex] = useState<number | null>(null);
  // Missing fields are only marked red after the user has tried to save.
  const [showErrors, setShowErrors] = useState(false);
  const [name, setName] = useState(recipe?.name ?? '');
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  function updateRow(index: number, patch: Partial<RowState>) {
    setRows((prev) => prev.map((row, i) => (i === index ? { ...row, ...patch } : row)));
  }

  useEffect(() => {
    if (isSaved) return;
    let cancelled = false;

    ingredients.forEach((item, index) => {
      // Only the best match is needed; the user can search for others in the edit dialog.
      findFoods(item.ingredientName, { topCount: 1 })
        .then((res) => {
          if (cancelled) return;
          const best = [...res.matches].sort((a, b) => b.score - a.score)[0];
          updateRow(index, {
            loading: false,
            nameDanish: best?.food_name ?? '',
            foodId: best?.food_id ?? null,
          });
        })
        .catch((e) => {
          if (cancelled) return;
          updateRow(index, {
            loading: false,
            error: e instanceof Error ? e.message : 'Fejl',
          });
        });
    });

    return () => {
      cancelled = true;
    };
    // Run once per recipe.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [recipe]);

  if (!recipe) {
    return <Redirect href="/" />;
  }

  const stillLoading = rows.some((r) => r.loading);
  const trimmedName = name.trim();
  const disabled = stillLoading || saving || (!isSaved && trimmedName.length === 0);
  const editingRow = editingIndex != null ? rows[editingIndex] : undefined;

  async function handleSubmit() {
    if (!recipe || disabled) return;

    // A saved recipe without edits only needs to show its nutrients.
    if (!isSaved || dirty) {
      if (!rows.every(isComplete)) {
        setShowErrors(true);
        setSaveError('Udfyld fødevare, mængde og enhed for de markerede ingredienser');
        return;
      }

      const recipeName = isSaved ? recipe.name : trimmedName;
      const input: RecipeInput = {
        Id: recipe.id,
        Name: recipeName,
        DanishName: recipeName,
        Ingredients: ingredients.map((item, index) => {
          const row = rows[index];
          return {
            Id: item.id,
            Name: item.ingredientName,
            DanishName: row.nameDanish.trim(),
            FoodId: row.foodId,
            Quantity: row.quantity ?? 0,
            Units: row.unit ?? '',
          };
        }),
      };
      setSaving(true);
      setSaveError(null);
      try {
        const id = await postRecipe(input);
        // Reload the stored rows so later edits can update them by their Id.
        const stored = await fetchRecipe(id);
        markRecipeSaved(id, recipeName, stored);
        setRows(stored.map((item) => initialRow(item, true)));
        setDirty(false);
        setShowErrors(false);
      } catch (e) {
        setSaveError(e instanceof Error ? e.message : 'Noget gik galt');
        return;
      } finally {
        setSaving(false);
      }
    }

    router.push('/nutrients');
  }

  function handleEditSave(value: IngredientEdit) {
    if (editingIndex == null) return;
    const next = rows.map((row, i) => (i === editingIndex ? { ...row, ...value, error: null } : row));
    setRows(next);
    setDirty(true);
    setEditingIndex(null);
    if (next.every(isComplete)) setSaveError(null);
  }

  return (
    <View style={styles.container}>
      <FlatList
        data={ingredients}
        keyExtractor={(_, index) => String(index)}
        contentContainerStyle={styles.list}
        extraData={rows}
        ListHeaderComponent={
          <>
            {isSaved ? (
              <Text style={styles.title}>{recipe.name}</Text>
            ) : (
              <TextInput
                style={styles.nameInput}
                value={name}
                onChangeText={setName}
                placeholder="Opskriftens navn"
                accessibilityLabel="Opskriftens navn"
                returnKeyType="done"
                editable={!saving}
              />
            )}
            <View style={styles.headerRow}>
              <Text style={[styles.headerCell, styles.colName]}>Ingrediens</Text>
              <Text style={[styles.headerCell, styles.colFood]}>Fødevare</Text>
              <Text style={[styles.headerCell, styles.colAmount, styles.right]}>Mængde</Text>
            </View>
          </>
        }
        ItemSeparatorComponent={() => <View style={styles.separator} />}
        renderItem={({ item, index }) => {
          const row = rows[index];
          if (!row) return null;
          const missing = missingFields(row);
          const invalid = showErrors && !isComplete(row);
          return (
            <View style={[styles.row, invalid && styles.rowInvalid]}>
              <Text style={[styles.cell, styles.colName]}>{item.ingredientName}</Text>
              <View style={[styles.colFood, styles.foodCell]}>
                {row.loading ? (
                  <ActivityIndicator size="small" color="#2e7d32" />
                ) : (
                  <Text
                    style={[
                      styles.cell,
                      styles.foodText,
                      !row.nameDanish && styles.muted,
                      showErrors && missing.name && styles.invalidText,
                    ]}
                    numberOfLines={2}
                  >
                    {row.error ? 'Fejl' : row.nameDanish || 'Ingen match'}
                  </Text>
                )}
                <Pressable
                  onPress={() => setEditingIndex(index)}
                  disabled={row.loading || saving}
                  accessibilityRole="button"
                  accessibilityLabel={`Opdater ${item.ingredientName}`}
                  hitSlop={6}
                  style={({ pressed }) => [
                    styles.updateButton,
                    pressed && styles.updatePressed,
                    (row.loading || saving) && styles.updateDisabled,
                  ]}
                >
                  <Text style={styles.updateText}>Opdater</Text>
                </Pressable>
              </View>
              <Text
                style={[
                  styles.cell,
                  styles.colAmount,
                  styles.right,
                  styles.amount,
                  showErrors && (missing.quantity || missing.unit) && styles.invalidText,
                ]}
              >
                {formatAmount(row.quantity, row.unit) ||
                  (showErrors && (missing.quantity || missing.unit) ? 'Mangler' : '')}
              </Text>
            </View>
          );
        }}
      />

      <View style={[styles.footer, { paddingBottom: 12 + insets.bottom }]}>
        {saveError && <Text style={styles.error}>{saveError}</Text>}
        <Pressable
          onPress={handleSubmit}
          disabled={disabled}
          accessibilityRole="button"
          style={({ pressed }) => [
            styles.submit,
            disabled && styles.submitDisabled,
            pressed && styles.submitPressed,
          ]}
        >
          {saving ? (
            <ActivityIndicator color="#fff" />
          ) : (
            <Text style={styles.submitText}>Gem</Text>
          )}
        </Pressable>
      </View>

      {editingIndex != null && editingRow && (
        <IngredientEditModal
          key={editingIndex}
          ingredient={ingredients[editingIndex].ingredientName}
          value={editingRow}
          onSave={handleEditSave}
          onCancel={() => setEditingIndex(null)}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#fff',
    paddingTop: 100,
  },
  list: {
    paddingHorizontal: 16,
    paddingBottom: 16,
  },
  title: {
    fontSize: 22,
    fontWeight: '700',
    color: '#222',
    marginTop: 16,
    marginBottom: 12,
  },
  nameInput: {
    height: 48,
    marginTop: 16,
    marginBottom: 12,
    paddingHorizontal: 16,
    borderWidth: 1,
    borderColor: '#ccc',
    borderRadius: 24,
    fontSize: 16,
    backgroundColor: '#fafafa',
  },
  headerRow: {
    flexDirection: 'row',
    gap: 8,
    paddingBottom: 8,
    borderBottomWidth: 1,
    borderBottomColor: '#e0e0e0',
  },
  headerCell: {
    fontSize: 12,
    fontWeight: '600',
    color: '#777',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingVertical: 10,
  },
  rowInvalid: {
    backgroundColor: '#fdecea',
    marginHorizontal: -8,
    paddingHorizontal: 8,
    borderRadius: 8,
    borderLeftWidth: 3,
    borderLeftColor: '#c62828',
  },
  foodCell: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  foodText: {
    flex: 1,
  },
  muted: {
    color: '#999',
  },
  invalidText: {
    color: '#c62828',
    fontWeight: '600',
  },
  updateButton: {
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#2e7d32',
  },
  updatePressed: {
    backgroundColor: '#f0f7f0',
  },
  updateDisabled: {
    opacity: 0.4,
  },
  updateText: {
    fontSize: 12,
    fontWeight: '600',
    color: '#2e7d32',
  },
  separator: {
    height: StyleSheet.hairlineWidth,
    backgroundColor: '#e0e0e0',
  },
  cell: {
    fontSize: 15,
    color: '#222',
  },
  colName: {
    flex: 3,
  },
  colFood: {
    flex: 4,
  },
  colAmount: {
    flex: 2,
  },
  right: {
    textAlign: 'right',
  },
  amount: {
    color: '#555',
    fontVariant: ['tabular-nums'],
  },
  footer: {
    paddingHorizontal: 16,
    paddingTop: 12,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: '#e0e0e0',
    backgroundColor: '#fff',
  },
  submit: {
    height: 48,
    borderRadius: 24,
    backgroundColor: '#2e7d32',
    alignItems: 'center',
    justifyContent: 'center',
  },
  submitPressed: {
    opacity: 0.8,
  },
  submitDisabled: {
    backgroundColor: '#9e9e9e',
  },
  error: {
    color: '#c62828',
    marginBottom: 8,
    textAlign: 'center',
  },
  submitText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
});
