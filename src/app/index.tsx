import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { fetchRecipe, listRecipes, readRecipe } from '../api/recipe';
import { setRecipe } from '../store/recipeStore';
import type { RecipeSummary } from '../types/recipe';

const errorMessage = (e: unknown) => (e instanceof Error ? e.message : 'Noget gik galt');

export default function SearchScreen() {
  const router = useRouter();
  const [url, setUrl] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [recipes, setRecipes] = useState<RecipeSummary[]>([]);
  const [recipesLoading, setRecipesLoading] = useState(true);
  const [recipesError, setRecipesError] = useState<string | null>(null);
  const [openingId, setOpeningId] = useState<number | null>(null);

  const busy = loading || openingId != null;
  const canSearch = url.trim().length > 0 && !busy;

  // Reload on focus so a recipe saved on the ingredients screen shows up when returning.
  useFocusEffect(
    useCallback(() => {
      let cancelled = false;
      setRecipesLoading(true);
      setRecipesError(null);
      listRecipes()
        .then((data) => {
          if (!cancelled) setRecipes(data);
        })
        .catch((e) => {
          if (!cancelled) setRecipesError(errorMessage(e));
        })
        .finally(() => {
          if (!cancelled) setRecipesLoading(false);
        });
      return () => {
        cancelled = true;
      };
    }, []),
  );

  async function handleSearch() {
    if (!canSearch) return;
    const trimmed = url.trim();
    setLoading(true);
    setError(null);
    try {
      const ingredients = await readRecipe(trimmed);
      // The user names a URL-extracted recipe on the ingredients screen.
      setRecipe({ id: null, name: '', ingredients });
      router.push('/ingredients');
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setLoading(false);
    }
  }

  async function handleOpen(item: RecipeSummary) {
    if (busy) return;
    setOpeningId(item.Id);
    setError(null);
    try {
      const ingredients = await fetchRecipe(item.Id);
      setRecipe({ id: item.Id, name: item.DanishName, ingredients });
      router.push('/ingredients');
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setOpeningId(null);
    }
  }

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <View style={styles.content}>
        <TextInput
          style={styles.input}
          value={url}
          onChangeText={setUrl}
          placeholder="Indsæt opskrift-URL"
          autoCapitalize="none"
          autoCorrect={false}
          keyboardType="url"
          inputMode="url"
          returnKeyType="search"
          onSubmitEditing={handleSearch}
          editable={!busy}
        />

        <Pressable
          onPress={handleSearch}
          disabled={!canSearch}
          accessibilityRole="button"
          accessibilityLabel="Søg"
          style={({ pressed }) => [
            styles.button,
            !canSearch && styles.buttonDisabled,
            pressed && styles.buttonPressed,
          ]}
        >
          {loading ? (
            <ActivityIndicator color="#fff" />
          ) : (
            <Text style={styles.buttonText}>Søg</Text>
          )}
        </Pressable>

        {error && <Text style={styles.error}>{error}</Text>}

        <FlatList
          style={styles.list}
          data={recipes}
          keyExtractor={(item) => String(item.Id)}
          keyboardShouldPersistTaps="handled"
          ListHeaderComponent={<Text style={styles.listTitle}>Gemte opskrifter</Text>}
          ListEmptyComponent={
            recipesLoading ? (
              <ActivityIndicator style={styles.listStatus} color="#2e7d32" />
            ) : (
              <Text style={[styles.listStatus, recipesError ? styles.errorText : styles.muted]}>
                {recipesError ?? 'Ingen gemte opskrifter'}
              </Text>
            )
          }
          ItemSeparatorComponent={() => <View style={styles.separator} />}
          renderItem={({ item }) => (
            <Pressable
              onPress={() => handleOpen(item)}
              disabled={busy}
              accessibilityRole="button"
              style={({ pressed }) => [styles.item, pressed && styles.itemPressed]}
            >
              <Text style={styles.itemText} numberOfLines={2}>
                {item.DanishName}
              </Text>
              {openingId === item.Id && <ActivityIndicator size="small" color="#2e7d32" />}
            </Pressable>
          )}
        />
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#fff',
    alignItems: 'center',
    paddingHorizontal: 16,
    paddingTop: 126,
  },
  content: {
    flex: 1,
    width: '100%',
    maxWidth: 600,
    gap: 12,
  },
  input: {
    height: 48,
    paddingHorizontal: 16,
    borderWidth: 1,
    borderColor: '#ccc',
    borderRadius: 24,
    fontSize: 16,
    backgroundColor: '#fafafa',
  },
  button: {
    height: 48,
    width: '100%',
    paddingHorizontal: 20,
    borderRadius: 24,
    backgroundColor: '#2e7d32',
    alignItems: 'center',
    justifyContent: 'center',
  },
  buttonPressed: {
    opacity: 0.8,
  },
  buttonDisabled: {
    backgroundColor: '#9e9e9e',
  },
  buttonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
    textAlign: 'center',
  },
  error: {
    color: '#c62828',
  },
  list: {
    flex: 1,
  },
  listTitle: {
    fontSize: 12,
    fontWeight: '600',
    color: '#777',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
    paddingTop: 12,
    paddingBottom: 8,
    borderBottomWidth: 1,
    borderBottomColor: '#e0e0e0',
  },
  listStatus: {
    marginTop: 24,
    textAlign: 'center',
  },
  muted: {
    color: '#777',
  },
  errorText: {
    color: '#c62828',
  },
  separator: {
    height: StyleSheet.hairlineWidth,
    backgroundColor: '#e0e0e0',
  },
  item: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    paddingVertical: 14,
    paddingHorizontal: 4,
  },
  itemPressed: {
    backgroundColor: '#f0f7f0',
  },
  itemText: {
    flex: 1,
    fontSize: 16,
    color: '#222',
  },
});
