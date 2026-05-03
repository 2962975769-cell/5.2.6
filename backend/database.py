import sqlite3
import os
import json
from datetime import datetime
from typing import List, Dict, Optional, Any

class Database:
    def __init__(self, db_path: str = 'waste_assistant.db'):
        self.db_path = db_path
        self._init_database()
    
    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_database(self):
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS waste_types (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type_name TEXT NOT NULL UNIQUE,
                category TEXT NOT NULL,
                disposal_advice TEXT NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL UNIQUE,
                username TEXT,
                email TEXT,
                total_points INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS classification_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                image_id TEXT NOT NULL,
                waste_type TEXT NOT NULL,
                waste_category TEXT NOT NULL,
                confidence REAL,
                location TEXT,
                is_corrected INTEGER DEFAULT 0,
                correct_type TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS recycling_points (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                address TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                waste_types TEXT NOT NULL,
                working_hours TEXT,
                contact_info TEXT,
                rating REAL DEFAULT 0,
                total_reviews INTEGER DEFAULT 0,
                points_per_kg REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_recycling_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                recycling_point_id INTEGER NOT NULL,
                waste_type TEXT NOT NULL,
                weight REAL,
                points_earned INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(user_id),
                FOREIGN KEY (recycling_point_id) REFERENCES recycling_points(id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS active_learning_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                image_id TEXT NOT NULL,
                original_prediction TEXT,
                correct_label TEXT NOT NULL,
                user_id TEXT NOT NULL,
                location TEXT,
                is_used_for_training INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS model_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version TEXT NOT NULL,
                training_samples INTEGER DEFAULT 0,
                accuracy REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                description TEXT
            )
        ''')
        
        cursor.execute('SELECT COUNT(*) FROM waste_types')
        if cursor.fetchone()[0] == 0:
            self._init_default_waste_types(cursor)
        
        cursor.execute('SELECT COUNT(*) FROM recycling_points')
        if cursor.fetchone()[0] == 0:
            self._init_default_recycling_points(cursor)
        
        conn.commit()
        conn.close()
    
    def _init_default_waste_types(self, cursor):
        waste_types_data = [
            ('plastic_bottle', 'recyclable', '塑料瓶→清洗后投入可回收箱', 'PET塑料瓶，如矿泉水瓶、饮料瓶等'),
            ('glass_bottle', 'recyclable', '玻璃瓶→清洗后投入可回收箱，注意轻放', '玻璃容器，如酒瓶、酱油瓶等'),
            ('aluminum_can', 'recyclable', '易拉罐→压扁后投入可回收箱', '铝制易拉罐，如饮料罐、啤酒罐等'),
            ('paper', 'recyclable', '纸张→整理好投入可回收箱，避免污染', '废纸、报纸、办公用纸等'),
            ('cardboard', 'recyclable', '纸箱→拆开压扁后投入可回收箱', '瓦楞纸箱、快递盒等'),
            
            ('battery', 'hazardous', '电池→投入有害垃圾专用回收箱', '干电池、充电电池等，含有重金属'),
            ('medicine', 'hazardous', '药品→密封包装后投入有害垃圾专用回收箱', '过期药品、医疗用品等'),
            ('fluorescent_lamp', 'hazardous', '荧光灯→小心包装后投入有害垃圾专用回收箱', '荧光灯管、节能灯，含汞'),
            ('paint', 'hazardous', '油漆→密封包装后投入有害垃圾专用回收箱', '油漆、涂料、有机溶剂等'),
            
            ('fruit_peel', 'kitchen', '果皮→沥干水分后投入厨余垃圾桶', '水果皮、果核等'),
            ('vegetable_scraps', 'kitchen', '菜叶→沥干水分后投入厨余垃圾桶', '蔬菜叶、菜根等'),
            ('food_scraps', 'kitchen', '剩饭剩菜→沥干水分后投入厨余垃圾桶', '剩饭、剩菜、鱼骨等'),
            ('egg_shell', 'kitchen', '蛋壳→清洗后投入厨余垃圾桶', '鸡蛋壳、鸭蛋壳等'),
            
            ('cigarette_butt', 'other', '烟头→熄灭后投入其他垃圾桶', '抽完的烟头、烟灰等'),
            ('ceramic', 'other', '陶瓷→小心包装后投入其他垃圾桶', '碎陶瓷、陶瓷碗碟等'),
            ('tissue', 'other', '纸巾→投入其他垃圾桶', '用过的纸巾、卫生纸等'),
            ('styrofoam', 'other', '泡沫塑料→投入其他垃圾桶', '泡沫饭盒、泡沫塑料等'),
        ]
        
        for type_name, category, disposal_advice, description in waste_types_data:
            cursor.execute('''
                INSERT INTO waste_types (type_name, category, disposal_advice, description)
                VALUES (?, ?, ?, ?)
            ''', (type_name, category, disposal_advice, description))
    
    def _init_default_recycling_points(self, cursor):
        recycling_points_data = [
            ('市中心环保回收站', '北京市朝阳区建国路88号', 39.9042, 116.4074, 
             'recyclable,hazardous', '周一至周日 8:00-20:00', '010-12345678', 4.5, 120, 2.0),
            ('社区回收点A', '北京市海淀区中关村大街1号', 39.9847, 116.3046,
             'recyclable', '周一至周五 9:00-18:00', '010-87654321', 4.2, 85, 1.5),
            ('有害垃圾处理中心', '北京市丰台区丰台路50号', 39.8584, 116.2871,
             'hazardous', '周一至周六 8:30-17:30', '010-11112222', 4.8, 200, 0),
            ('大型垃圾回收站', '北京市通州区通州路100号', 39.9087, 116.6569,
             'recyclable,kitchen,other', '周一至周日 7:00-21:00', '010-33334444', 4.0, 150, 1.8),
            ('高校回收点', '北京市昌平区昌平路200号', 40.2200, 116.2500,
             'recyclable', '周一至周日 10:00-19:00', '010-55556666', 4.3, 90, 2.2),
        ]
        
        for name, address, lat, lng, waste_types, hours, contact, rating, reviews, points in recycling_points_data:
            cursor.execute('''
                INSERT INTO recycling_points 
                (name, address, latitude, longitude, waste_types, working_hours, contact_info, rating, total_reviews, points_per_kg)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (name, address, lat, lng, waste_types, hours, contact, rating, reviews, points))
    
    def get_disposal_advice(self, waste_type: str) -> Dict[str, Any]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT type_name, category, disposal_advice, description
            FROM waste_types
            WHERE type_name = ?
        ''', (waste_type,))
        
        result = cursor.fetchone()
        
        if result:
            advice = {
                'waste_type': result['type_name'],
                'category': result['category'],
                'advice': result['disposal_advice'],
                'description': result['description']
            }
        else:
            category_mapping = {
                'recyclable': '可回收物',
                'hazardous': '有害垃圾',
                'kitchen': '厨余垃圾',
                'other': '其他垃圾'
            }
            advice = {
                'waste_type': waste_type,
                'category': 'other',
                'advice': f'该物品暂时无法识别具体类型，请投入{category_mapping.get(waste_type, "其他")}垃圾桶',
                'description': '未知类型物品'
            }
        
        conn.close()
        return advice
    
    def get_all_waste_types(self) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT id, type_name, category, disposal_advice, description FROM waste_types')
        results = cursor.fetchall()
        
        waste_types = []
        for row in results:
            waste_types.append({
                'id': row['id'],
                'type_name': row['type_name'],
                'category': row['category'],
                'disposal_advice': row['disposal_advice'],
                'description': row['description']
            })
        
        conn.close()
        return waste_types
    
    def get_user_history(self, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, image_id, waste_type, waste_category, confidence, location, 
                   is_corrected, correct_type, created_at
            FROM classification_history
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
        ''', (user_id, limit))
        
        results = cursor.fetchall()
        
        history = []
        for row in results:
            history.append({
                'id': row['id'],
                'image_id': row['image_id'],
                'waste_type': row['waste_type'],
                'waste_category': row['waste_category'],
                'confidence': row['confidence'],
                'location': row['location'],
                'is_corrected': bool(row['is_corrected']),
                'correct_type': row['correct_type'],
                'created_at': row['created_at']
            })
        
        conn.close()
        return history
    
    def save_classification(self, user_id: str, image_id: str, waste_type: str, 
                           waste_category: str, confidence: float = None, 
                           location: str = None) -> bool:
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('INSERT OR IGNORE INTO users (user_id) VALUES (?)', (user_id,))
            
            cursor.execute('''
                INSERT INTO classification_history 
                (user_id, image_id, waste_type, waste_category, confidence, location)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (user_id, image_id, waste_type, waste_category, confidence, location))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error saving classification: {e}")
            return False
    
    def get_recycling_points(self, waste_type: str = None) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        if waste_type:
            cursor.execute('''
                SELECT id, name, address, latitude, longitude, waste_types, 
                       working_hours, contact_info, rating, total_reviews, points_per_kg
                FROM recycling_points
                WHERE waste_types LIKE ?
            ''', (f'%{waste_type}%',))
        else:
            cursor.execute('''
                SELECT id, name, address, latitude, longitude, waste_types, 
                       working_hours, contact_info, rating, total_reviews, points_per_kg
                FROM recycling_points
            ''')
        
        results = cursor.fetchall()
        
        points = []
        for row in results:
            points.append({
                'id': row['id'],
                'name': row['name'],
                'address': row['address'],
                'latitude': row['latitude'],
                'longitude': row['longitude'],
                'waste_types': row['waste_types'].split(','),
                'working_hours': row['working_hours'],
                'contact_info': row['contact_info'],
                'rating': row['rating'],
                'total_reviews': row['total_reviews'],
                'points_per_kg': row['points_per_kg']
            })
        
        conn.close()
        return points
    
    def get_user_info(self, user_id: str) -> Optional[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, user_id, username, email, total_points, created_at, last_active
            FROM users
            WHERE user_id = ?
        ''', (user_id,))
        
        result = cursor.fetchone()
        
        if result:
            user_info = {
                'id': result['id'],
                'user_id': result['user_id'],
                'username': result['username'],
                'email': result['email'],
                'total_points': result['total_points'],
                'created_at': result['created_at'],
                'last_active': result['last_active']
            }
        else:
            user_info = None
        
        conn.close()
        return user_info
    
    def add_user_points(self, user_id: str, points: int) -> bool:
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                UPDATE users
                SET total_points = total_points + ?, last_active = CURRENT_TIMESTAMP
                WHERE user_id = ?
            ''', (points, user_id))
            
            if cursor.rowcount == 0:
                cursor.execute('''
                    INSERT INTO users (user_id, total_points)
                    VALUES (?, ?)
                ''', (user_id, points))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error adding user points: {e}")
            return False
    
    def save_active_learning_data(self, image_id: str, original_prediction: str, 
                                   correct_label: str, user_id: str, 
                                   location: str = None) -> bool:
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO active_learning_data
                (image_id, original_prediction, correct_label, user_id, location)
                VALUES (?, ?, ?, ?, ?)
            ''', (image_id, original_prediction, correct_label, user_id, location))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error saving active learning data: {e}")
            return False
    
    def get_pending_training_data(self, limit: int = 100) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, image_id, original_prediction, correct_label, user_id, location, created_at
            FROM active_learning_data
            WHERE is_used_for_training = 0
            ORDER BY created_at ASC
            LIMIT ?
        ''', (limit,))
        
        results = cursor.fetchall()
        
        data = []
        for row in results:
            data.append({
                'id': row['id'],
                'image_id': row['image_id'],
                'original_prediction': row['original_prediction'],
                'correct_label': row['correct_label'],
                'user_id': row['user_id'],
                'location': row['location'],
                'created_at': row['created_at']
            })
        
        conn.close()
        return data
    
    def mark_data_as_used(self, data_ids: List[int]) -> bool:
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            placeholders = ','.join(['?' for _ in data_ids])
            cursor.execute(f'''
                UPDATE active_learning_data
                SET is_used_for_training = 1
                WHERE id IN ({placeholders})
            ''', data_ids)
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error marking data as used: {e}")
            return False
    
    def save_model_version(self, version: str, training_samples: int, 
                           accuracy: float = None, description: str = None) -> bool:
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO model_versions (version, training_samples, accuracy, description)
                VALUES (?, ?, ?, ?)
            ''', (version, training_samples, accuracy, description))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error saving model version: {e}")
            return False
    
    def get_latest_model_version(self) -> Optional[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, version, training_samples, accuracy, created_at, description
            FROM model_versions
            ORDER BY created_at DESC
            LIMIT 1
        ''')
        
        result = cursor.fetchone()
        
        if result:
            version_info = {
                'id': result['id'],
                'version': result['version'],
                'training_samples': result['training_samples'],
                'accuracy': result['accuracy'],
                'created_at': result['created_at'],
                'description': result['description']
            }
        else:
            version_info = None
        
        conn.close()
        return version_info
    
    def get_all_user_recycling_interactions(self, limit: int = 10000) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT urh.id, urh.user_id, urh.recycling_point_id, urh.waste_type, 
                   urh.weight, urh.points_earned, urh.created_at,
                   rp.name as point_name, rp.rating, rp.total_reviews
            FROM user_recycling_history urh
            LEFT JOIN recycling_points rp ON urh.recycling_point_id = rp.id
            ORDER BY urh.created_at DESC
            LIMIT ?
        ''', (limit,))
        
        results = cursor.fetchall()
        
        interactions = []
        for row in results:
            interactions.append({
                'id': row['id'],
                'user_id': row['user_id'],
                'recycling_point_id': row['recycling_point_id'],
                'waste_type': row['waste_type'],
                'weight': row['weight'],
                'points_earned': row['points_earned'],
                'created_at': row['created_at'],
                'point_name': row['point_name'],
                'rating': row['rating'],
                'total_reviews': row['total_reviews']
            })
        
        conn.close()
        return interactions
    
    def get_user_recycling_history(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT urh.id, urh.recycling_point_id, urh.waste_type, 
                   urh.weight, urh.points_earned, urh.created_at,
                   rp.name as point_name, rp.address, rp.rating
            FROM user_recycling_history urh
            LEFT JOIN recycling_points rp ON urh.recycling_point_id = rp.id
            WHERE urh.user_id = ?
            ORDER BY urh.created_at DESC
            LIMIT ?
        ''', (user_id, limit))
        
        results = cursor.fetchall()
        
        history = []
        for row in results:
            history.append({
                'id': row['id'],
                'recycling_point_id': row['recycling_point_id'],
                'waste_type': row['waste_type'],
                'weight': row['weight'],
                'points_earned': row['points_earned'],
                'created_at': row['created_at'],
                'point_name': row['point_name'],
                'address': row['address'],
                'rating': row['rating']
            })
        
        conn.close()
        return history
    
    def get_user_interaction_count(self, user_id: str) -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT COUNT(*) as count
            FROM user_recycling_history
            WHERE user_id = ?
        ''', (user_id,))
        
        result = cursor.fetchone()
        count = result['count'] if result else 0
        
        conn.close()
        return count
    
    def get_all_users_with_interactions(self) -> List[str]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT DISTINCT user_id
            FROM user_recycling_history
            ORDER BY user_id
        ''')
        
        results = cursor.fetchall()
        user_ids = [row['user_id'] for row in results]
        
        conn.close()
        return user_ids
    
    def get_recycling_point_popularity(self) -> Dict[int, Dict[str, Any]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                rp.id,
                rp.name,
                rp.rating,
                rp.total_reviews,
                COUNT(urh.id) as interaction_count,
                AVG(urh.weight) as avg_weight,
                SUM(urh.points_earned) as total_points
            FROM recycling_points rp
            LEFT JOIN user_recycling_history urh ON rp.id = urh.recycling_point_id
            GROUP BY rp.id
            ORDER BY interaction_count DESC, rating DESC
        ''')
        
        results = cursor.fetchall()
        
        popularity = {}
        for row in results:
            popularity[row['id']] = {
                'id': row['id'],
                'name': row['name'],
                'rating': row['rating'] or 0,
                'total_reviews': row['total_reviews'] or 0,
                'interaction_count': row['interaction_count'] or 0,
                'avg_weight': row['avg_weight'] or 0,
                'total_points': row['total_points'] or 0
            }
        
        conn.close()
        return popularity
    
    def save_recommendation_feedback(self, user_id: str, recommendation_id: int,
                                      waste_type: str, is_accepted: bool,
                                      actual_point_id: int = None) -> bool:
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS recommendation_feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    recommendation_id INTEGER,
                    waste_type TEXT NOT NULL,
                    is_accepted INTEGER NOT NULL,
                    actual_point_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            cursor.execute('''
                INSERT INTO recommendation_feedback
                (user_id, recommendation_id, waste_type, is_accepted, actual_point_id)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, recommendation_id, waste_type, int(is_accepted), actual_point_id))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error saving recommendation feedback: {e}")
            return False
    
    def get_recommendation_feedback_stats(self) -> Dict[str, Any]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN is_accepted = 1 THEN 1 ELSE 0 END) as accepted,
                SUM(CASE WHEN is_accepted = 0 THEN 1 ELSE 0 END) as rejected
            FROM recommendation_feedback
        ''')
        
        result = cursor.fetchone()
        
        stats = {
            'total': result['total'] or 0,
            'accepted': result['accepted'] or 0,
            'rejected': result['rejected'] or 0,
            'acceptance_rate': 0.0
        }
        
        if stats['total'] > 0:
            stats['acceptance_rate'] = stats['accepted'] / stats['total']
        
        conn.close()
        return stats
    
    def save_recommendation_weights(self, weights: Dict[str, float], 
                                      version: str = None) -> bool:
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS recommendation_weights (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    version TEXT,
                    weights_json TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            cursor.execute('''
                INSERT INTO recommendation_weights (version, weights_json)
                VALUES (?, ?)
            ''', (version, json.dumps(weights)))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error saving recommendation weights: {e}")
            return False
    
    def get_latest_recommendation_weights(self) -> Optional[Dict[str, float]]:
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT weights_json, version, created_at
                FROM recommendation_weights
                ORDER BY created_at DESC
                LIMIT 1
            ''')
            
            result = cursor.fetchone()
            
            if result:
                weights = json.loads(result['weights_json'])
                conn.close()
                return weights
            else:
                conn.close()
                return None
        except Exception as e:
            print(f"Error getting recommendation weights: {e}")
            conn.close()
            return None
    
    def record_user_recycling(self, user_id: str, point_id: int, 
                                waste_type: str, weight: float = 1.0,
                                points_earned: int = 0) -> bool:
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO user_recycling_history
                (user_id, recycling_point_id, waste_type, weight, points_earned)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, point_id, waste_type, weight, points_earned))
            
            if points_earned > 0:
                cursor.execute('''
                    UPDATE users
                    SET total_points = total_points + ?, last_active = CURRENT_TIMESTAMP
                    WHERE user_id = ?
                ''', (points_earned, user_id))
                
                if cursor.rowcount == 0:
                    cursor.execute('''
                        INSERT INTO users (user_id, total_points)
                        VALUES (?, ?)
                    ''', (user_id, points_earned))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"Error recording user recycling: {e}")
            return False
