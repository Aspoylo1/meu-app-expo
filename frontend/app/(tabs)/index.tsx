import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  Image,
  TextInput,
  SafeAreaView,
  Alert,
  RefreshControl,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import axios from 'axios';

const BACKEND_URL = process.env.EXPO_PUBLIC_BACKEND_URL;

interface Recipe {
  _id?: string;
  spoonacular_id?: number;
  title: string;
  image?: string;
  ready_in_minutes?: number;
  servings?: number;
  ingredients: string[];
  instructions?: string;
}

export default function RecipesScreen() {
  const [recipes, setRecipes] = useState<Recipe[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    loadRecipes();
  }, []);

  const loadRecipes = async () => {
    try {
      setIsLoading(true);
      const response = await axios.get(`${BACKEND_URL}/api/recipes`);
      setRecipes(response.data);
    } catch (error) {
      console.error('Erro ao carregar receitas:', error);
      Alert.alert('Erro', 'Não foi possível carregar as receitas');
    } finally {
      setIsLoading(false);
    }
  };

  const searchRecipes = async () => {
    if (!searchQuery.trim()) return;

    try {
      setIsLoading(true);
      const response = await axios.post(`${BACKEND_URL}/api/recipes/search`, {
        query: searchQuery,
        number: 10,
      });
      setRecipes(response.data);
    } catch (error) {
      console.error('Erro na busca:', error);
      Alert.alert('Erro', 'Não foi possível buscar receitas');
    } finally {
      setIsLoading(false);
    }
  };

  const onRefresh = async () => {
    setRefreshing(true);
    await loadRecipes();
    setRefreshing(false);
  };

  const addToFavorites = async (recipe: Recipe) => {
    try {
      // Implementar quando o sistema de usuários estiver pronto
      Alert.alert('Sucesso', 'Receita adicionada aos favoritos!');
    } catch (error) {
      Alert.alert('Erro', 'Não foi possível adicionar aos favoritos');
    }
  };

  const formatTime = (minutes?: number) => {
    if (!minutes) return 'Tempo não informado';
    if (minutes < 60) return `${minutes}min`;
    const hours = Math.floor(minutes / 60);
    const mins = minutes % 60;
    return `${hours}h ${mins > 0 ? mins + 'min' : ''}`;
  };

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>🍳 Receitas</Text>
        <View style={styles.searchContainer}>
          <TextInput
            style={styles.searchInput}
            placeholder="Buscar receitas..."
            value={searchQuery}
            onChangeText={setSearchQuery}
            onSubmitEditing={searchRecipes}
          />
          <TouchableOpacity style={styles.searchButton} onPress={searchRecipes}>
            <Ionicons name="search" size={20} color="#fff" />
          </TouchableOpacity>
        </View>
      </View>

      <ScrollView
        style={styles.content}
        refreshControl={
          <RefreshControl refreshing={refreshing} onRefresh={onRefresh} />
        }
      >
        {isLoading && recipes.length === 0 ? (
          <View style={styles.loadingContainer}>
            <Text style={styles.loadingText}>Carregando receitas...</Text>
          </View>
        ) : (
          <>
            {recipes.length === 0 ? (
              <View style={styles.emptyState}>
                <Ionicons name="restaurant-outline" size={64} color="#ccc" />
                <Text style={styles.emptyText}>
                  Nenhuma receita encontrada
                </Text>
                <Text style={styles.emptySubtext}>
                  Tente buscar por algo específico
                </Text>
              </View>
            ) : (
              <View style={styles.recipesGrid}>
                {recipes.map((recipe, index) => (
                  <View key={recipe._id || index} style={styles.recipeCard}>
                    {recipe.image && (
                      <Image
                        source={{ uri: recipe.image }}
                        style={styles.recipeImage}
                        resizeMode="cover"
                      />
                    )}
                    <View style={styles.recipeContent}>
                      <Text style={styles.recipeTitle} numberOfLines={2}>
                        {recipe.title}
                      </Text>
                      
                      <View style={styles.recipeInfo}>
                        {recipe.ready_in_minutes && (
                          <View style={styles.infoItem}>
                            <Ionicons name="time-outline" size={16} color="#666" />
                            <Text style={styles.infoText}>
                              {formatTime(recipe.ready_in_minutes)}
                            </Text>
                          </View>
                        )}
                        {recipe.servings && (
                          <View style={styles.infoItem}>
                            <Ionicons name="people-outline" size={16} color="#666" />
                            <Text style={styles.infoText}>
                              {recipe.servings} porções
                            </Text>
                          </View>
                        )}
                      </View>

                      {recipe.ingredients.length > 0 && (
                        <View style={styles.ingredientsPreview}>
                          <Text style={styles.ingredientsTitle}>Ingredientes:</Text>
                          <Text style={styles.ingredientsText} numberOfLines={2}>
                            {recipe.ingredients.slice(0, 3).join(', ')}
                            {recipe.ingredients.length > 3 && '...'}
                          </Text>
                        </View>
                      )}

                      <View style={styles.recipeActions}>
                        <TouchableOpacity
                          style={styles.favoriteButton}
                          onPress={() => addToFavorites(recipe)}
                        >
                          <Ionicons name="heart-outline" size={20} color="#FF6B35" />
                        </TouchableOpacity>
                        <TouchableOpacity style={styles.viewButton}>
                          <Text style={styles.viewButtonText}>Ver Receita</Text>
                        </TouchableOpacity>
                      </View>
                    </View>
                  </View>
                ))}
              </View>
            )}
          </>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f8f9fa',
  },
  header: {
    backgroundColor: '#fff',
    paddingHorizontal: 20,
    paddingTop: 10,
    paddingBottom: 15,
    borderBottomWidth: 1,
    borderBottomColor: '#e9ecef',
  },
  title: {
    fontSize: 28,
    fontWeight: 'bold',
    color: '#333',
    marginBottom: 15,
  },
  searchContainer: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  searchInput: {
    flex: 1,
    height: 44,
    backgroundColor: '#f8f9fa',
    borderRadius: 22,
    paddingHorizontal: 20,
    fontSize: 16,
    marginRight: 10,
  },
  searchButton: {
    width: 44,
    height: 44,
    backgroundColor: '#FF6B35',
    borderRadius: 22,
    justifyContent: 'center',
    alignItems: 'center',
  },
  content: {
    flex: 1,
  },
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    paddingTop: 50,
  },
  loadingText: {
    fontSize: 16,
    color: '#666',
    marginTop: 10,
  },
  emptyState: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    paddingTop: 100,
  },
  emptyText: {
    fontSize: 18,
    fontWeight: '600',
    color: '#666',
    marginTop: 16,
  },
  emptySubtext: {
    fontSize: 14,
    color: '#999',
    marginTop: 8,
  },
  recipesGrid: {
    padding: 15,
  },
  recipeCard: {
    backgroundColor: '#fff',
    borderRadius: 12,
    marginBottom: 16,
    shadowColor: '#000',
    shadowOffset: {
      width: 0,
      height: 2,
    },
    shadowOpacity: 0.1,
    shadowRadius: 4,
    elevation: 3,
  },
  recipeImage: {
    width: '100%',
    height: 200,
    borderTopLeftRadius: 12,
    borderTopRightRadius: 12,
  },
  recipeContent: {
    padding: 15,
  },
  recipeTitle: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#333',
    marginBottom: 10,
  },
  recipeInfo: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    marginBottom: 12,
  },
  infoItem: {
    flexDirection: 'row',
    alignItems: 'center',
    marginRight: 15,
    marginBottom: 5,
  },
  infoText: {
    fontSize: 14,
    color: '#666',
    marginLeft: 4,
  },
  ingredientsPreview: {
    marginBottom: 15,
  },
  ingredientsTitle: {
    fontSize: 14,
    fontWeight: '600',
    color: '#333',
    marginBottom: 4,
  },
  ingredientsText: {
    fontSize: 14,
    color: '#666',
    lineHeight: 20,
  },
  recipeActions: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  favoriteButton: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: '#fff2ee',
    justifyContent: 'center',
    alignItems: 'center',
  },
  viewButton: {
    backgroundColor: '#FF6B35',
    paddingHorizontal: 20,
    paddingVertical: 10,
    borderRadius: 20,
  },
  viewButtonText: {
    color: '#fff',
    fontSize: 14,
    fontWeight: '600',
  },
});