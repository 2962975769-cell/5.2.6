import math
from typing import List, Dict, Optional, Tuple, Any
from collections import defaultdict
import random

class RecommendationEngine:
    def __init__(self, database=None):
        self.database = database
        self.user_item_matrix = defaultdict(dict)
        self.item_similarity = defaultdict(dict)
        self.user_similarity = defaultdict(dict)
        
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
        
        distance = R * c
        
        return distance
    
    def _calculate_location_score(self, user_lat: float, user_lon: float, 
                                   point_lat: float, point_lon: float,
                                   max_distance: float = 10.0) -> float:
        distance = self._calculate_distance(user_lat, user_lon, point_lat, point_lon)
        
        if distance > max_distance:
            return 0.0
        
        score = 1.0 - (distance / max_distance)
        
        return max(0.0, score)
    
    def _calculate_rating_score(self, rating: float, total_reviews: int) -> float:
        if total_reviews == 0:
            return 0.0
        
        base_score = rating / 5.0
        
        review_factor = min(total_reviews / 50.0, 1.0)
        
        return base_score * (0.7 + 0.3 * review_factor)
    
    def _calculate_type_match_score(self, point_waste_types: List[str], 
                                      user_waste_type: str) -> float:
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
    
    def _build_user_item_matrix(self):
        if not self.database:
            return
        
        recycling_points = self.database.get_recycling_points()
        user_history = {}
        
        for point in recycling_points:
            point_id = point['id']
            waste_types = point['waste_types']
            
            for waste_type in waste_types:
                item_key = f"{point_id}_{waste_type}"
                
                for user_id, interactions in user_history.items():
                    if item_key in interactions:
                        self.user_item_matrix[user_id][item_key] = interactions[item_key]
    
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
        
        if denom_item1 == 0 or denom_item2 == 0:
            return 0.0
        
        similarity = numerator / (math.sqrt(denom_item1) * math.sqrt(denom_item2))
        
        return similarity
    
    def _calculate_user_similarity(self, user1: str, user2: str) -> float:
        common_items = set()
        items_user1 = set(self.user_item_matrix[user1].keys())
        items_user2 = set(self.user_item_matrix[user2].keys())
        
        common_items = items_user1.intersection(items_user2)
        
        if not common_items:
            return 0.0
        
        user1_mean = sum(self.user_item_matrix[user1].values()) / len(self.user_item_matrix[user1])
        user2_mean = sum(self.user_item_matrix[user2].values()) / len(self.user_item_matrix[user2])
        
        numerator = 0.0
        denom_user1 = 0.0
        denom_user2 = 0.0
        
        for item in common_items:
            rating1 = self.user_item_matrix[user1][item] - user1_mean
            rating2 = self.user_item_matrix[user2][item] - user2_mean
            numerator += rating1 * rating2
            denom_user1 += rating1 ** 2
            denom_user2 += rating2 ** 2
        
        if denom_user1 == 0 or denom_user2 == 0:
            return 0.0
        
        similarity = numerator / (math.sqrt(denom_user1) * math.sqrt(denom_user2))
        
        return similarity
    
    def _get_similar_users(self, user_id: str, top_n: int = 10) -> List[Tuple[str, float]]:
        similarities = []
        
        for other_user in self.user_item_matrix.keys():
            if other_user == user_id:
                continue
            
            if other_user not in self.user_similarity.get(user_id, {}):
                sim = self._calculate_user_similarity(user_id, other_user)
                self.user_similarity[user_id][other_user] = sim
            else:
                sim = self.user_similarity[user_id][other_user]
            
            if sim > 0:
                similarities.append((other_user, sim))
        
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        return similarities[:top_n]
    
    def _get_collaborative_recommendations(self, user_id: str, 
                                             recycling_points: List[Dict[str, Any]],
                                             top_n: int = 5) -> Dict[int, float]:
        self._build_user_item_matrix()
        
        similar_users = self._get_similar_users(user_id, top_n=20)
        
        if not similar_users:
            return {}
        
        item_scores = defaultdict(float)
        item_support = defaultdict(int)
        
        user_items = set(self.user_item_matrix.get(user_id, {}).keys())
        
        for similar_user, similarity in similar_users:
            for item_key, rating in self.user_item_matrix[similar_user].items():
                if item_key not in user_items:
                    point_id = int(item_key.split('_')[0])
                    
                    for point in recycling_points:
                        if point['id'] == point_id:
                            item_scores[point_id] += similarity * rating
                            item_support[point_id] += 1
                            break
        
        max_score = max(item_scores.values()) if item_scores else 1.0
        
        normalized_scores = {
            point_id: score / (max_score * (item_support[point_id] or 1))
            for point_id, score in item_scores.items()
        }
        
        return normalized_scores
    
    def get_recommendations(self, user_id: str, latitude: float, longitude: float,
                            waste_type: str, top_n: int = 5) -> List[Dict[str, Any]]:
        if not self.database:
            return []
        
        recycling_points = self.database.get_recycling_points(waste_type)
        
        if not recycling_points:
            recycling_points = self.database.get_recycling_points()
        
        collaborative_scores = self._get_collaborative_recommendations(
            user_id, recycling_points, top_n
        )
        
        scored_points = []
        
        for point in recycling_points:
            location_score = self._calculate_location_score(
                latitude, longitude,
                point['latitude'], point['longitude']
            )
            
            rating_score = self._calculate_rating_score(
                point['rating'], point['total_reviews']
            )
            
            type_match_score = self._calculate_type_match_score(
                point['waste_types'], waste_type
            )
            
            points_score = self._calculate_points_score(
                point['points_per_kg'], waste_type
            )
            
            hours_score = self._calculate_hours_score(point['working_hours'])
            
            collaborative_score = collaborative_scores.get(point['id'], 0.0)
            
            distance = self._calculate_distance(
                latitude, longitude,
                point['latitude'], point['longitude']
            )
            
            weights = {
                'location': 0.40,
                'type_match': 0.25,
                'rating': 0.15,
                'points': 0.10,
                'hours': 0.05,
                'collaborative': 0.05
            }
            
            total_score = (
                weights['location'] * location_score +
                weights['type_match'] * type_match_score +
                weights['rating'] * rating_score +
                weights['points'] * points_score +
                weights['hours'] * hours_score +
                weights['collaborative'] * collaborative_score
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
                'distance': distance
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
                                 rating: float = None):
        item_key = f"{point_id}_{waste_type}"
        
        if rating is None:
            rating = 4.0 + random.uniform(0, 1)
        
        self.user_item_matrix[user_id][item_key] = rating
        
        if self.database:
            self.database.add_user_points(
                user_id, 
                int(weight * self.database.get_recycling_points()[point_id-1]['points_per_kg'])
            )
