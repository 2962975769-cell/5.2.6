import math
import time
import json
import threading
from typing import List, Dict, Optional, Tuple, Any, Set
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import random

@dataclass
class WeightConfig:
    location: float = 0.40
    type_match: float = 0.25
    rating: float = 0.15
    points: float = 0.10
    hours: float = 0.05
    collaborative: float = 0.05
    popularity: float = 0.30
    
    def to_dict(self) -> Dict[str, float]:
        return {
            'location': self.location,
            'type_match': self.type_match,
            'rating': self.rating,
            'points': self.points,
            'hours': self.hours,
            'collaborative': self.collaborative,
            'popularity': self.popularity
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, float]) -> 'WeightConfig':
        return cls(
            location=data.get('location', 0.40),
            type_match=data.get('type_match', 0.25),
            rating=data.get('rating', 0.15),
            points=data.get('points', 0.10),
            hours=data.get('hours', 0.05),
            collaborative=data.get('collaborative', 0.05),
            popularity=data.get('popularity', 0.30)
        )
    
    def validate(self) -> bool:
        total = (self.location + self.type_match + self.rating + 
                 self.points + self.hours + self.collaborative)
        return abs(total - 1.0) < 0.001
    
    def normalize(self):
        total = (self.location + self.type_match + self.rating + 
                 self.points + self.hours + self.collaborative)
        if total > 0:
            self.location /= total
            self.type_match /= total
            self.rating /= total
            self.points /= total
            self.hours /= total
            self.collaborative /= total

@dataclass
class SimilarityCache:
    user_similarities: Dict[str, Dict[str, float]] = field(default_factory=lambda: defaultdict(dict))
    item_similarities: Dict[str, Dict[str, float]] = field(default_factory=lambda: defaultdict(dict))
    last_update_time: float = field(default_factory=time.time)
    cache_ttl_seconds: int = 3600
    
    def is_valid(self) -> bool:
        return time.time() - self.last_update_time < self.cache_ttl_seconds
    
    def invalidate(self):
        self.user_similarities.clear()
        self.item_similarities.clear()
        self.last_update_time = time.time()
    
    def update_timestamp(self):
        self.last_update_time = time.time()

@dataclass
class TypeMatchIndex:
    category_to_points: Dict[str, Set[int]] = field(default_factory=lambda: defaultdict(set))
    point_to_categories: Dict[int, Set[str]] = field(default_factory=lambda: defaultdict(set))
    last_build_time: float = field(default_factory=time.time)
    
    def build_from_recycling_points(self, recycling_points: List[Dict[str, Any]]):
        self.category_to_points.clear()
        self.point_to_categories.clear()
        
        for point in recycling_points:
            point_id = point['id']
            waste_types = point['waste_types']
            
            if isinstance(waste_types, str):
                waste_types = [t.strip() for t in waste_types.split(',')]
            
            for waste_type in waste_types:
                self.category_to_points[waste_type].add(point_id)
                self.point_to_categories[point_id].add(waste_type)
        
        self.last_build_time = time.time()
    
    def get_points_for_category(self, category: str) -> Set[int]:
        exact_match = self.category_to_points.get(category, set())
        if exact_match:
            return exact_match
        
        partial_matches = set()
        for cat, points in self.category_to_points.items():
            if category in cat or cat in category:
                partial_matches.update(points)
        
        return partial_matches
    
    def get_categories_for_point(self, point_id: int) -> Set[str]:
        return self.point_to_categories.get(point_id, set())
    
    def type_match_score(self, point_id: int, user_category: str) -> float:
        point_categories = self.get_categories_for_point(point_id)
        
        if user_category in point_categories:
            return 1.0
        
        for cat in point_categories:
            if user_category in cat or cat in user_category:
                return 0.8
        
        return 0.0

class RecommendationEngine:
    DEFAULT_WEIGHTS = WeightConfig()
    MIN_INTERACTIONS_FOR_COLLABORATIVE = 3
    CACHE_REFRESH_INTERVAL = 300
    EPSILON = 1e-10
    
    def __init__(self, database=None):
        self.database = database
        self.user_item_matrix = defaultdict(dict)
        self.weight_config = self._load_weights()
        self.similarity_cache = SimilarityCache()
        self.type_index = TypeMatchIndex()
        self._popularity_cache: Dict[int, Dict[str, Any]] = {}
        self._last_popularity_refresh = 0.0
        self._index_initialized = False
        self._matrix_built = False
        self._lock = threading.Lock()
        
        self._start_background_refresh()
    
    def _load_weights(self) -> WeightConfig:
        if self.database:
            saved_weights = self.database.get_latest_recommendation_weights()
            if saved_weights:
                return WeightConfig.from_dict(saved_weights)
        return self.DEFAULT_WEIGHTS
    
    def _save_weights(self) -> bool:
        if self.database:
            version = f"v_{int(time.time())}"
            return self.database.save_recommendation_weights(
                self.weight_config.to_dict(),
                version
            )
        return False
    
    def _start_background_refresh(self):
        def refresh_loop():
            while True:
                time.sleep(self.CACHE_REFRESH_INTERVAL)
                self._refresh_cache_if_needed()
        
        refresh_thread = threading.Thread(target=refresh_loop, daemon=True)
        refresh_thread.start()
    
    def _refresh_cache_if_needed(self):
        with self._lock:
            if not self.similarity_cache.is_valid():
                self._rebuild_similarity_cache()
            
            if time.time() - self._last_popularity_refresh > self.CACHE_REFRESH_INTERVAL:
                self._refresh_popularity_cache()
    
    def _rebuild_similarity_cache(self):
        if self._matrix_built and self.user_item_matrix:
            self._calculate_all_similarities()
            self.similarity_cache.update_timestamp()
    
    def _refresh_popularity_cache(self):
        if self.database:
            self._popularity_cache = self.database.get_recycling_point_popularity()
            self._last_popularity_refresh = time.time()
    
    def _ensure_index_built(self, recycling_points: List[Dict[str, Any]]):
        if not self._index_initialized:
            self.type_index.build_from_recycling_points(recycling_points)
            self._index_initialized = True
    
    def _calculate_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        R = 6371.0
        
        lat1_rad = math.radians(lat1)
        lon1_rad = math.radians(lon1)
        lat2_rad = math.radians(lat2)
        lon2_rad = math.radians(lon2)
        
        dlat = lat2_rad - lat1_rad
        dlon = lon2_rad - lon1_rad
        
        a = math.sin(dlat / 2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        
        return R * c
    
    def _calculate_location_score(self, user_lat: float, user_lon: float, 
                                   point_lat: float, point_lon: float,
                                   max_distance: float = 10.0) -> float:
        distance = self._calculate_distance(user_lat, user_lon, point_lat, point_lon)
        
        if distance > max_distance:
            return 0.0
        
        if max_distance <= 0:
            return 0.0
        
        score = 1.0 - (distance / max_distance)
        
        return max(0.0, min(1.0, score))
    
    def _calculate_rating_score(self, rating: float, total_reviews: int) -> float:
        if total_reviews == 0:
            return 0.0
        
        base_score = rating / 5.0 if rating > 0 else 0.0
        
        review_factor = min(total_reviews / 50.0, 1.0)
        
        return base_score * (0.7 + 0.3 * review_factor)
    
    def _calculate_type_match_score(self, point_waste_types: List[str], 
                                      user_waste_type: str,
                                      point_id: int = None) -> float:
        if point_id is not None and self._index_initialized:
            return self.type_index.type_match_score(point_id, user_waste_type)
        
        if isinstance(point_waste_types, str):
            point_waste_types = [t.strip() for t in point_waste_types.split(',')]
        
        if user_waste_type in point_waste_types:
            return 1.0
        elif user_waste_type in ['recyclable', 'kitchen', 'hazardous', 'other']:
            for point_type in point_waste_types:
                if user_waste_type in point_type or point_type in user_waste_type:
                    return 0.8
        
        return 0.0
    
    def _calculate_points_score(self, points_per_kg: float, waste_type: str) -> float:
        base_points = {
            'recyclable': 2.0,
            'hazardous': 0.0,
            'kitchen': 1.0,
            'other': 0.5
        }
        
        if points_per_kg <= 0:
            return 0.0
        
        base = base_points.get(waste_type, 1.0)
        
        if base <= 0:
            return 0.0
        
        return min(points_per_kg / base, 1.0)
    
    def _calculate_hours_score(self, working_hours: str) -> float:
        if not working_hours:
            return 0.5
        
        hours_lower = working_hours.lower()
        
        if '24' in hours_lower or '全天' in hours_lower:
            return 1.0
        elif '7:00' in hours_lower or '8:00' in hours_lower:
            if '21:00' in hours_lower or '20:00' in hours_lower:
                return 0.9
            else:
                return 0.7
        else:
            return 0.6
    
    def _calculate_popularity_score(self, point_id: int, 
                                     popularity_data: Dict[int, Dict[str, Any]] = None) -> float:
        data = popularity_data.get(point_id) if popularity_data else self._popularity_cache.get(point_id)
        
        if not data:
            return 0.0
        
        interaction_count = data.get('interaction_count', 0)
        rating = data.get('rating', 0)
        total_reviews = data.get('total_reviews', 0)
        
        if interaction_count == 0 and total_reviews == 0:
            return 0.0
        
        rating_score = self._calculate_rating_score(rating, total_reviews)
        
        popularity_factor = min(interaction_count / 100.0, 1.0)
        
        final_score = 0.6 * rating_score + 0.4 * popularity_factor
        
        return final_score
    
    def _build_user_item_matrix(self):
        if not self.database:
            return
        
        interactions = self.database.get_all_user_recycling_interactions()
        
        if not interactions:
            return
        
        self.user_item_matrix.clear()
        
        for interaction in interactions:
            user_id = interaction['user_id']
            point_id = interaction['recycling_point_id']
            waste_type = interaction['waste_type']
            weight = interaction['weight'] or 1.0
            points_earned = interaction['points_earned'] or 0
            
            item_key = f"{point_id}_{waste_type}"
            
            implicit_rating = self._calculate_implicit_rating(
                weight, points_earned, interaction.get('rating')
            )
            
            self.user_item_matrix[user_id][item_key] = implicit_rating
        
        self._matrix_built = True
    
    def _calculate_implicit_rating(self, weight: float, points_earned: int, 
                                     explicit_rating: float = None) -> float:
        if explicit_rating is not None and explicit_rating > 0:
            return explicit_rating
        
        base_rating = 3.0
        
        if weight >= 5.0:
            base_rating += 1.0
        elif weight >= 2.0:
            base_rating += 0.5
        
        if points_earned >= 100:
            base_rating += 0.5
        
        return min(base_rating, 5.0)
    
    def _get_user_interaction_count(self, user_id: str) -> int:
        if self.database:
            return self.database.get_user_interaction_count(user_id)
        return len(self.user_item_matrix.get(user_id, {}))
    
    def _is_new_user(self, user_id: str) -> bool:
        count = self._get_user_interaction_count(user_id)
        return count < self.MIN_INTERACTIONS_FOR_COLLABORATIVE
    
    def _calculate_all_similarities(self):
        if not self.user_item_matrix:
            return
        
        user_ids = list(self.user_item_matrix.keys())
        
        for i, user1 in enumerate(user_ids):
            for user2 in user_ids[i+1:]:
                sim = self._calculate_user_similarity(user1, user2)
                if sim > 0:
                    self.similarity_cache.user_similarities[user1][user2] = sim
                    self.similarity_cache.user_similarities[user2][user1] = sim
        
        all_items = set()
        for items in self.user_item_matrix.values():
            all_items.update(items.keys())
        all_items = list(all_items)
        
        for i, item1 in enumerate(all_items):
            for item2 in all_items[i+1:]:
                sim = self._calculate_item_similarity(item1, item2)
                if sim > 0:
                    self.similarity_cache.item_similarities[item1][item2] = sim
                    self.similarity_cache.item_similarities[item2][item1] = sim
    
    def _calculate_item_similarity(self, item1: str, item2: str) -> float:
        common_users = set()
        users_item1 = set()
        users_item2 = set()
        
        for user_id, items in self.user_item_matrix.items():
            if item1 in items:
                users_item1.add(user_id)
            if item2 in items:
                users_item2.add(user_id)
        
        common_users = users_item1.intersection(users_item2)
        
        if not common_users:
            return 0.0
        
        numerator = 0.0
        denom_item1 = 0.0
        denom_item2 = 0.0
        
        for user_id in common_users:
            rating1 = self.user_item_matrix[user_id][item1]
            rating2 = self.user_item_matrix[user_id][item2]
            numerator += rating1 * rating2
            denom_item1 += rating1 ** 2
            denom_item2 += rating2 ** 2
        
        if denom_item1 <= self.EPSILON or denom_item2 <= self.EPSILON:
            return 0.0
        
        similarity = numerator / (math.sqrt(denom_item1) * math.sqrt(denom_item2))
        
        return similarity
    
    def _calculate_user_similarity(self, user1: str, user2: str) -> float:
        items_user1 = set(self.user_item_matrix.get(user1, {}).keys())
        items_user2 = set(self.user_item_matrix.get(user2, {}).keys())
        
        common_items = items_user1.intersection(items_user2)
        
        if not common_items:
            return 0.0
        
        user1_ratings = self.user_item_matrix[user1]
        user2_ratings = self.user_item_matrix[user2]
        
        if not user1_ratings or not user2_ratings:
            return 0.0
        
        user1_mean = sum(user1_ratings.values()) / len(user1_ratings)
        user2_mean = sum(user2_ratings.values()) / len(user2_ratings)
        
        numerator = 0.0
        denom_user1 = 0.0
        denom_user2 = 0.0
        
        for item in common_items:
            rating1 = user1_ratings[item] - user1_mean
            rating2 = user2_ratings[item] - user2_mean
            numerator += rating1 * rating2
            denom_user1 += rating1 ** 2
            denom_user2 += rating2 ** 2
        
        if denom_user1 <= self.EPSILON or denom_user2 <= self.EPSILON:
            return 0.0
        
        similarity = numerator / (math.sqrt(denom_user1) * math.sqrt(denom_user2))
        
        return max(0.0, similarity)
    
    def _get_similar_users(self, user_id: str, top_n: int = 10) -> List[Tuple[str, float]]:
        if not self.similarity_cache.is_valid():
            if not self._matrix_built:
                self._build_user_item_matrix()
            self._calculate_all_similarities()
        
        user_sims = self.similarity_cache.user_similarities.get(user_id, {})
        
        similarities = [
            (other_user, sim) 
            for other_user, sim in user_sims.items() 
            if other_user != user_id and sim > 0
        ]
        
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        return similarities[:top_n]
    
    def _get_collaborative_recommendations(self, user_id: str, 
                                             recycling_points: List[Dict[str, Any]],
                                             top_n: int = 5) -> Dict[int, float]:
        if self._is_new_user(user_id):
            return {}
        
        if not self._matrix_built:
            self._build_user_item_matrix()
        
        if not self.user_item_matrix:
            return {}
        
        similar_users = self._get_similar_users(user_id, top_n=20)
        
        if not similar_users:
            return {}
        
        item_scores = defaultdict(float)
        item_support = defaultdict(int)
        
        user_items = set(self.user_item_matrix.get(user_id, {}).keys())
        point_id_map = {p['id']: p for p in recycling_points}
        
        for similar_user, similarity in similar_users:
            for item_key, rating in self.user_item_matrix.get(similar_user, {}).items():
                if item_key not in user_items:
                    try:
                        point_id = int(item_key.split('_')[0])
                    except (ValueError, IndexError):
                        continue
                    
                    if point_id in point_id_map:
                        item_scores[point_id] += similarity * rating
                        item_support[point_id] += 1
        
        if not item_scores:
            return {}
        
        max_score = max(item_scores.values())
        min_score = min(item_scores.values())
        score_range = max_score - min_score
        
        normalized_scores = {}
        
        for point_id, score in item_scores.items():
            support = item_support.get(point_id, 1)
            
            if score_range > self.EPSILON:
                normalized = (score - min_score) / score_range
            else:
                normalized = 0.5 if max_score > 0 else 0.0
            
            support_factor = min(support / 5.0, 1.0)
            final_score = normalized * (0.7 + 0.3 * support_factor)
            
            normalized_scores[point_id] = final_score
        
        return normalized_scores
    
    def _get_popularity_based_recommendations(self, 
                                                recycling_points: List[Dict[str, Any]],
                                                user_lat: float, user_lon: float,
                                                waste_type: str,
                                                top_n: int = 5) -> Dict[int, float]:
        if not self._popularity_cache:
            self._refresh_popularity_cache()
        
        scored_points = []
        
        for point in recycling_points:
            point_id = point['id']
            
            type_score = self._calculate_type_match_score(
                point['waste_types'], waste_type, point_id
            )
            
            if type_score <= 0:
                continue
            
            popularity_score = self._calculate_popularity_score(point_id)
            
            location_score = self._calculate_location_score(
                user_lat, user_lon,
                point['latitude'], point['longitude']
            )
            
            weight_pop = self.weight_config.popularity
            weight_loc = self.weight_config.location
            weight_type = self.weight_config.type_match
            
            total_weight = weight_pop + weight_loc + weight_type
            if total_weight > self.EPSILON:
                final_score = (
                    weight_pop * popularity_score +
                    weight_loc * location_score +
                    weight_type * type_score
                ) / total_weight
            else:
                final_score = (popularity_score + location_score + type_score) / 3.0
            
            scored_points.append((point_id, final_score))
        
        scored_points.sort(key=lambda x: x[1], reverse=True)
        
        return {point_id: score for point_id, score in scored_points[:top_n]}
    
    def get_recommendations(self, user_id: str, latitude: float, longitude: float,
                            waste_type: str, top_n: int = 5) -> List[Dict[str, Any]]:
        if not self.database:
            return []
        
        recycling_points = self.database.get_recycling_points(waste_type)
        
        if not recycling_points:
            recycling_points = self.database.get_recycling_points()
        
        if not recycling_points:
            return []
        
        self._ensure_index_built(recycling_points)
        
        is_new_user = self._is_new_user(user_id)
        
        collaborative_scores = {}
        popularity_scores = {}
        
        if is_new_user:
            popularity_scores = self._get_popularity_based_recommendations(
                recycling_points, latitude, longitude, waste_type, top_n * 2
            )
        else:
            collaborative_scores = self._get_collaborative_recommendations(
                user_id, recycling_points, top_n
            )
            
            if not collaborative_scores:
                popularity_scores = self._get_popularity_based_recommendations(
                    recycling_points, latitude, longitude, waste_type, top_n * 2
                )
        
        scored_points = []
        point_map = {p['id']: p for p in recycling_points}
        
        for point in recycling_points:
            point_id = point['id']
            
            location_score = self._calculate_location_score(
                latitude, longitude,
                point['latitude'], point['longitude']
            )
            
            rating_score = self._calculate_rating_score(
                point['rating'], point['total_reviews']
            )
            
            type_match_score = self._calculate_type_match_score(
                point['waste_types'], waste_type, point_id
            )
            
            points_score = self._calculate_points_score(
                point['points_per_kg'], waste_type
            )
            
            hours_score = self._calculate_hours_score(point['working_hours'])
            
            if is_new_user or not collaborative_scores:
                collaborative_score = popularity_scores.get(point_id, 0.0)
            else:
                collaborative_score = collaborative_scores.get(point_id, 0.0)
            
            distance = self._calculate_distance(
                latitude, longitude,
                point['latitude'], point['longitude']
            )
            
            weights = self.weight_config
            
            if is_new_user or not collaborative_scores:
                total_score = (
                    weights.location * location_score +
                    weights.type_match * type_match_score +
                    weights.rating * rating_score +
                    weights.points * points_score +
                    weights.hours * hours_score +
                    weights.popularity * collaborative_score
                )
            else:
                total_score = (
                    weights.location * location_score +
                    weights.type_match * type_match_score +
                    weights.rating * rating_score +
                    weights.points * points_score +
                    weights.hours * hours_score +
                    weights.collaborative * collaborative_score
                )
            
            scored_points.append({
                'point': point,
                'total_score': total_score,
                'location_score': location_score,
                'type_match_score': type_match_score,
                'rating_score': rating_score,
                'points_score': points_score,
                'hours_score': hours_score,
                'collaborative_score': collaborative_score,
                'distance': distance,
                'is_new_user': is_new_user
            })
        
        scored_points.sort(key=lambda x: x['total_score'], reverse=True)
        
        top_recommendations = []
        for item in scored_points[:top_n]:
            point = item['point']
            recommendation = {
                'id': point['id'],
                'name': point['name'],
                'address': point['address'],
                'latitude': point['latitude'],
                'longitude': point['longitude'],
                'distance_km': round(item['distance'], 2),
                'waste_types': point['waste_types'],
                'working_hours': point['working_hours'],
                'contact_info': point['contact_info'],
                'rating': point['rating'],
                'total_reviews': point['total_reviews'],
                'points_per_kg': point['points_per_kg'],
                'recommendation_score': round(item['total_score'] * 100, 2),
                'is_new_user': item['is_new_user'],
                'recommendation_type': 'popularity_based' if item['is_new_user'] else 'collaborative',
                'scores': {
                    'location': round(item['location_score'] * 100, 2),
                    'type_match': round(item['type_match_score'] * 100, 2),
                    'rating': round(item['rating_score'] * 100, 2),
                    'points': round(item['points_score'] * 100, 2),
                    'hours': round(item['hours_score'] * 100, 2),
                    'collaborative': round(item['collaborative_score'] * 100, 2)
                }
            }
            top_recommendations.append(recommendation)
        
        return top_recommendations
    
    def record_user_interaction(self, user_id: str, point_id: int, 
                                 waste_type: str, weight: float = 1.0,
                                 rating: float = None, points_earned: int = 0):
        item_key = f"{point_id}_{waste_type}"
        
        if rating is None:
            rating = self._calculate_implicit_rating(weight, points_earned)
        
        self.user_item_matrix[user_id][item_key] = rating
        
        with self._lock:
            self.similarity_cache.invalidate()
        
        if self.database:
            self.database.record_user_recycling(
                user_id, point_id, waste_type, weight, points_earned
            )
    
    def update_weights(self, new_weights: Dict[str, float], save: bool = True) -> bool:
        try:
            updated_config = WeightConfig.from_dict(new_weights)
            updated_config.normalize()
            
            self.weight_config = updated_config
            
            if save:
                self._save_weights()
            
            return True
        except Exception as e:
            print(f"Error updating weights: {e}")
            return False
    
    def get_current_weights(self) -> Dict[str, float]:
        return self.weight_config.to_dict()
    
    def record_feedback(self, user_id: str, recommendation_id: int,
                         waste_type: str, is_accepted: bool,
                         actual_point_id: int = None) -> bool:
        if self.database:
            success = self.database.save_recommendation_feedback(
                user_id, recommendation_id, waste_type, is_accepted, actual_point_id
            )
            
            if success and is_accepted and actual_point_id:
                self.record_user_interaction(
                    user_id, actual_point_id, waste_type,
                    rating=5.0 if is_accepted else 2.0
                )
            
            return success
        return False
    
    def get_feedback_stats(self) -> Dict[str, Any]:
        if self.database:
            return self.database.get_recommendation_feedback_stats()
        return {'total': 0, 'accepted': 0, 'rejected': 0, 'acceptance_rate': 0.0}
    
    def get_engine_status(self) -> Dict[str, Any]:
        user_count = len(self.user_item_matrix)
        total_interactions = sum(len(items) for items in self.user_item_matrix.values())
        
        return {
            'user_count': user_count,
            'total_interactions': total_interactions,
            'is_matrix_built': self._matrix_built,
            'is_index_initialized': self._index_initialized,
            'cache_valid': self.similarity_cache.is_valid(),
            'cache_age_seconds': time.time() - self.similarity_cache.last_update_time,
            'current_weights': self.get_current_weights(),
            'min_interactions_for_collaborative': self.MIN_INTERACTIONS_FOR_COLLABORATIVE
        }
    
    def force_refresh(self):
        with self._lock:
            self._build_user_item_matrix()
            self._rebuild_similarity_cache()
            self._refresh_popularity_cache()
            self._index_initialized = False
    
    def adjust_weights_based_on_feedback(self) -> Dict[str, float]:
        stats = self.get_feedback_stats()
        
        if stats['total'] < 10:
            return self.get_current_weights()
        
        acceptance_rate = stats['acceptance_rate']
        
        if acceptance_rate < 0.3:
            new_weights = self.get_current_weights()
            new_weights['location'] = min(new_weights['location'] + 0.1, 0.6)
            new_weights['type_match'] = min(new_weights['type_match'] + 0.05, 0.4)
            
            self.update_weights(new_weights)
        
        return self.get_current_weights()
