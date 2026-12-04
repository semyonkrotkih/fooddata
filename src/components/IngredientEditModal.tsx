import { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { findFoods } from '../api/foodData';
import { UNITS, type FoodMatch, type IngredientEdit } from '../types/food';

// Wait this long after the last keystroke before asking the API for matches.
const SEARCH_DELAY_MS = 400;
// Only search once the text is longer than this.
const MIN_QUERY_LENGTH = 3;
const SUGGESTION_COUNT = 5;

type Props = {
  ingredient: string;
  value: IngredientEdit;
  onSave: (value: IngredientEdit) => void;
  onCancel: () => void;
};

function formatQuantity(quantity: number | null) {
  return quantity == null ? '' : String(quantity).replace('.', ',');
}

function parseQuantity(text: string): number | null {
  const trimmed = text.trim().replace(',', '.');
  if (trimmed === '') return null;
  const value = Number(trimmed);
  return Number.isFinite(value) ? value : null;
}

// Mount this only while editing; its state is initialised from `value` on mount.
export function IngredientEditModal({ ingredient, value, onSave, onCancel }: Props) {
  const [name, setName] = useState(value.nameDanish);
  const [foodId, setFoodId] = useState(value.foodId);
  const [quantityText, setQuantityText] = useState(formatQuantity(value.quantity));
  const [unit, setUnit] = useState(value.unit);
  const [unitOpen, setUnitOpen] = useState(false);

  const [suggestions, setSuggestions] = useState<FoodMatch[]>([]);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  // Only search after the user has typed, not for the prefilled or a picked name.
  const typedRef = useRef(false);
  // Every food name seen so far, so typing an exact name still links that food.
  const knownFoodsRef = useRef(
    new Map<string, number>(
      value.foodId != null && value.nameDanish
        ? [[value.nameDanish.trim().toLowerCase(), value.foodId]]
        : [],
    ),
  );

  useEffect(() => {
    if (!typedRef.current) return;
    const query = name.trim();
    if (query.length <= MIN_QUERY_LENGTH) return;

    const controller = new AbortController();
    const timer = setTimeout(() => {
      setSearching(true);
      setSearchError(null);
      findFoods(query, { threshold: 0.7, topCount: SUGGESTION_COUNT, signal: controller.signal })
        .then((res) => {
          const matches = [...res.matches].sort((a, b) => b.score - a.score);
          matches.forEach((m) => knownFoodsRef.current.set(m.food_name.trim().toLowerCase(), m.food_id));
          setSuggestions(matches);
          setSearching(false);
        })
        .catch((e) => {
          // A newer keystroke cancelled this request; its replacement updates the state.
          if (controller.signal.aborted) return;
          setSearchError(e instanceof Error ? e.message : 'Fejl');
          setSearching(false);
        });
    }, SEARCH_DELAY_MS);

    // Typing again cancels both the pending timer and any request still in flight.
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [name]);

  function handleChangeName(text: string) {
    typedRef.current = true;
    setName(text);
    if (text.trim().length <= MIN_QUERY_LENGTH) {
      setSuggestions([]);
      setSearching(false);
      setSearchError(null);
    }
    // A name that isn't a known food is the user's own food: no FoodId.
    setFoodId(knownFoodsRef.current.get(text.trim().toLowerCase()) ?? null);
  }

  function pickSuggestion(match: FoodMatch) {
    typedRef.current = false;
    setName(match.food_name);
    setFoodId(match.food_id);
    setSuggestions([]);
    setSearching(false);
  }

  function handleSave() {
    const nameDanish = name.trim();
    onSave({
      nameDanish,
      foodId: nameDanish ? foodId : null,
      quantity: parseQuantity(quantityText),
      unit,
    });
  }

  const showSuggestions = suggestions.length > 0 || searching || searchError != null;

  return (
    <Modal visible transparent animationType="fade" onRequestClose={onCancel}>
      <KeyboardAvoidingView
        style={styles.backdrop}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <Pressable style={StyleSheet.absoluteFill} onPress={onCancel} accessible={false} />
        <View style={styles.sheet}>
          <Text style={styles.title} numberOfLines={3}>
            {ingredient}
          </Text>

          <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={styles.body}>
            <Text style={styles.label}>Fødevare</Text>
            <TextInput
              style={styles.input}
              value={name}
              onChangeText={handleChangeName}
              placeholder="Navn på fødevare"
              accessibilityLabel="Fødevare"
              autoCorrect={false}
              returnKeyType="next"
            />
            <Text style={styles.hint}>
              {name.trim() === ''
                ? ' '
                : foodId != null
                  ? 'Koblet til fødevaredatabasen'
                  : 'Egen fødevare (ikke i databasen)'}
            </Text>

            {showSuggestions && (
              <View style={styles.suggestions}>
                {searching && suggestions.length === 0 && (
                  <ActivityIndicator style={styles.suggestionStatus} size="small" color="#2e7d32" />
                )}
                {searchError != null && (
                  <Text style={[styles.suggestionStatus, styles.errorText]}>{searchError}</Text>
                )}
                {suggestions.map((match, i) => (
                  <Pressable
                    key={match.food_id}
                    onPress={() => pickSuggestion(match)}
                    accessibilityRole="button"
                    style={({ pressed }) => [
                      styles.suggestion,
                      i > 0 && styles.suggestionBorder,
                      pressed && styles.pressed,
                    ]}
                  >
                    <Text style={styles.suggestionText}>{match.food_name}</Text>
                  </Pressable>
                ))}
              </View>
            )}

            <Text style={styles.label}>Mængde</Text>
            <TextInput
              style={styles.input}
              value={quantityText}
              onChangeText={(t) => setQuantityText(t.replace(/[^0-9.,]/g, ''))}
              placeholder="0"
              accessibilityLabel="Mængde"
              keyboardType="decimal-pad"
            />

            <Text style={styles.label}>Enhed</Text>
            <Pressable
              onPress={() => setUnitOpen((open) => !open)}
              accessibilityRole="button"
              accessibilityLabel="Enhed"
              accessibilityState={{ expanded: unitOpen }}
              style={({ pressed }) => [styles.input, styles.select, pressed && styles.pressed]}
            >
              <Text style={[styles.selectText, !unit && styles.placeholder]}>{unit ?? 'Vælg…'}</Text>
              <Text style={styles.chevron}>{unitOpen ? '▴' : '▾'}</Text>
            </Pressable>
            {unitOpen && (
              <View style={styles.suggestions}>
                {UNITS.map((u, i) => (
                  <Pressable
                    key={u}
                    onPress={() => {
                      setUnit(u);
                      setUnitOpen(false);
                    }}
                    accessibilityRole="radio"
                    accessibilityState={{ selected: u === unit }}
                    style={({ pressed }) => [
                      styles.suggestion,
                      i > 0 && styles.suggestionBorder,
                      pressed && styles.pressed,
                    ]}
                  >
                    <Text style={[styles.suggestionText, u === unit && styles.selected]}>{u}</Text>
                  </Pressable>
                ))}
              </View>
            )}
          </ScrollView>

          <View style={styles.actions}>
            <Pressable
              onPress={onCancel}
              accessibilityRole="button"
              style={({ pressed }) => [styles.button, styles.cancel, pressed && styles.pressed]}
            >
              <Text style={styles.cancelText}>Annuller</Text>
            </Pressable>
            <Pressable
              onPress={handleSave}
              accessibilityRole="button"
              style={({ pressed }) => [styles.button, styles.save, pressed && styles.savePressed]}
            >
              <Text style={styles.saveText}>Gem</Text>
            </Pressable>
          </View>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.35)',
    justifyContent: 'center',
    padding: 24,
  },
  sheet: {
    maxHeight: '85%',
    backgroundColor: '#fff',
    borderRadius: 16,
    paddingTop: 16,
    paddingBottom: 12,
  },
  title: {
    fontSize: 17,
    fontWeight: '600',
    color: '#222',
    paddingHorizontal: 16,
    paddingBottom: 8,
  },
  body: {
    paddingHorizontal: 16,
    paddingBottom: 8,
  },
  label: {
    fontSize: 12,
    fontWeight: '600',
    color: '#777',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
    marginTop: 12,
    marginBottom: 4,
  },
  input: {
    minHeight: 44,
    paddingHorizontal: 12,
    borderWidth: 1,
    borderColor: '#ccc',
    borderRadius: 10,
    fontSize: 16,
    backgroundColor: '#fafafa',
  },
  hint: {
    fontSize: 12,
    color: '#888',
    marginTop: 4,
  },
  select: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  selectText: {
    flex: 1,
    fontSize: 16,
    color: '#222',
  },
  placeholder: {
    color: '#999',
  },
  chevron: {
    color: '#666',
    fontSize: 14,
  },
  suggestions: {
    marginTop: 4,
    borderWidth: 1,
    borderColor: '#e0e0e0',
    borderRadius: 10,
    overflow: 'hidden',
  },
  suggestionStatus: {
    padding: 12,
  },
  suggestion: {
    paddingHorizontal: 12,
    paddingVertical: 12,
  },
  suggestionBorder: {
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: '#e0e0e0',
  },
  suggestionText: {
    fontSize: 15,
    color: '#222',
  },
  selected: {
    fontWeight: '700',
    color: '#2e7d32',
  },
  pressed: {
    backgroundColor: '#f0f7f0',
  },
  errorText: {
    color: '#c62828',
  },
  actions: {
    flexDirection: 'row',
    gap: 12,
    paddingHorizontal: 16,
    paddingTop: 12,
  },
  button: {
    flex: 1,
    height: 44,
    borderRadius: 22,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cancel: {
    borderWidth: 1,
    borderColor: '#ccc',
  },
  cancelText: {
    fontSize: 16,
    color: '#444',
  },
  save: {
    backgroundColor: '#2e7d32',
  },
  savePressed: {
    opacity: 0.8,
  },
  saveText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#fff',
  },
});
