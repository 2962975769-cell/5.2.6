import os
import json
import threading
import time
from datetime import datetime
from typing import List, Dict, Optional, Any, Tuple
from collections import defaultdict
import numpy as np
from PIL import Image
import tensorflow as tf
from tensorflow.keras.preprocessing import image
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input

class ActiveLearningManager:
    def __init__(self, database=None, image_classifier=None, upload_dir: str = 'uploads'):
        self.database = database
        self.image_classifier = image_classifier
        self.upload_dir = upload_dir
        self.model_dir = 'models'
        self.min_training_samples = 10
        self.update_interval_hours = 24
        self.training_in_progress = False
        self.last_update_time = None
        self.pending_corrections = []
        
        self._init_directories()
        self._load_last_update_time()
        self._start_update_scheduler()
    
    def _init_directories(self):
        os.makedirs(self.model_dir, exist_ok=True)
        os.makedirs(self.upload_dir, exist_ok=True)
    
    def _load_last_update_time(self):
        try:
            if self.database:
                latest_version = self.database.get_latest_model_version()
                if latest_version:
                    self.last_update_time = latest_version.get('created_at')
        except Exception as e:
            print(f"Error loading last update time: {e}")
    
    def _start_update_scheduler(self):
        def scheduler_loop():
            while True:
                time.sleep(3600)
                self._check_and_perform_update()
        
        scheduler_thread = threading.Thread(target=scheduler_loop, daemon=True)
        scheduler_thread.start()
    
    def _check_and_perform_update(self):
        if self.training_in_progress:
            return
        
        if not self.database:
            return
        
        pending_data = self.database.get_pending_training_data()
        
        if len(pending_data) >= self.min_training_samples:
            self._perform_model_update(pending_data)
    
    def _perform_model_update(self, training_data: List[Dict[str, Any]]):
        if not self.image_classifier:
            print("No image classifier available for update")
            return
        
        self.training_in_progress = True
        
        try:
            print(f"Starting model incremental update with {len(training_data)} samples...")
            
            images, labels, data_ids = self._prepare_training_data(training_data)
            
            if len(images) == 0:
                print("No valid training data found")
                self.training_in_progress = False
                return
            
            updated_model = self.image_classifier.fine_tune(images, labels, epochs=5)
            
            version = self._generate_version()
            model_path = os.path.join(self.model_dir, f'model_{version}.h5')
            updated_model.save(model_path)
            
            if self.database:
                self.database.save_model_version(
                    version=version,
                    training_samples=len(images),
                    accuracy=None,
                    description=f"Incremental update with {len(images)} new samples"
                )
                
                self.database.mark_data_as_used(data_ids)
            
            self.image_classifier.model = updated_model
            self.image_classifier.model_path = model_path
            
            self.last_update_time = datetime.now()
            
            print(f"Model update completed. New version: {version}")
            
        except Exception as e:
            print(f"Error during model update: {e}")
        finally:
            self.training_in_progress = False
    
    def _prepare_training_data(self, training_data: List[Dict[str, Any]]) -> Tuple[np.ndarray, np.ndarray, List[int]]:
        images = []
        labels = []
        valid_data_ids = []
        
        category_to_idx = {
            'recyclable': 0,
            'hazardous': 1,
            'kitchen': 2,
            'other': 3
        }
        
        num_categories = len(category_to_idx)
        
        for data in training_data:
            image_id = data['image_id']
            correct_label = data['correct_label']
            data_id = data['id']
            
            image_path = os.path.join(self.upload_dir, image_id)
            
            if not os.path.exists(image_path):
                print(f"Image not found: {image_path}")
                continue
            
            try:
                img = Image.open(image_path).convert('RGB')
                img = img.resize((224, 224))
                
                img_array = image.img_to_array(img)
                img_array = preprocess_input(np.expand_dims(img_array, axis=0))
                
                category = self._map_label_to_category(correct_label)
                label_idx = category_to_idx.get(category, 3)
                
                one_hot_label = tf.keras.utils.to_categorical(label_idx, num_categories)
                
                images.append(img_array[0])
                labels.append(one_hot_label)
                valid_data_ids.append(data_id)
                
            except Exception as e:
                print(f"Error processing image {image_id}: {e}")
                continue
        
        if len(images) > 0:
            images = np.array(images)
            labels = np.array(labels)
        
        return images, labels, valid_data_ids
    
    def _map_label_to_category(self, label: str) -> str:
        label_lower = label.lower().replace(' ', '_')
        
        recyclable_keywords = [
            'bottle', 'can', 'paper', 'cardboard', 'glass', 'plastic',
            'metal', '铝', '塑料', '纸', '玻璃', '金属', '可回收'
        ]
        
        hazardous_keywords = [
            'battery', 'medicine', 'chemical', 'paint', 'bulb', 'fluorescent',
            '电池', '药品', '化学品', '油漆', '灯泡', '有害'
        ]
        
        kitchen_keywords = [
            'fruit', 'vegetable', 'food', 'bone', 'egg', 'tea', 'peel',
            '水果', '蔬菜', '食物', '骨头', '鸡蛋', '茶叶', '果皮', '厨余'
        ]
        
        other_keywords = [
            'cigarette', 'diaper', 'tissue', 'ceramic', 'dust', 'styrofoam',
            '烟头', '尿布', '纸巾', '陶瓷', '灰尘', '泡沫', '其他'
        ]
        
        for keyword in recyclable_keywords:
            if keyword in label_lower:
                return 'recyclable'
        
        for keyword in hazardous_keywords:
            if keyword in label_lower:
                return 'hazardous'
        
        for keyword in kitchen_keywords:
            if keyword in label_lower:
                return 'kitchen'
        
        for keyword in other_keywords:
            if keyword in label_lower:
                return 'other'
        
        return 'other'
    
    def _generate_version(self) -> str:
        now = datetime.now()
        timestamp = now.strftime('%Y%m%d_%H%M%S')
        return f'v_{timestamp}'
    
    def add_correction(self, image_id: str, user_id: str, correct_label: str,
                       location: str = None, original_prediction: str = None) -> bool:
        try:
            if self.database:
                success = self.database.save_active_learning_data(
                    image_id=image_id,
                    original_prediction=original_prediction,
                    correct_label=correct_label,
                    user_id=user_id,
                    location=location
                )
                
                if success:
                    self.pending_corrections.append({
                        'image_id': image_id,
                        'user_id': user_id,
                        'correct_label': correct_label,
                        'location': location,
                        'original_prediction': original_prediction,
                        'timestamp': datetime.now()
                    })
                    
                    pending_data = self.database.get_pending_training_data()
                    if len(pending_data) >= self.min_training_samples and not self.training_in_progress:
                        self._perform_model_update(pending_data)
                    
                    return True
                else:
                    return False
            else:
                self.pending_corrections.append({
                    'image_id': image_id,
                    'user_id': user_id,
                    'correct_label': correct_label,
                    'location': location,
                    'original_prediction': original_prediction,
                    'timestamp': datetime.now()
                })
                return True
                
        except Exception as e:
            print(f"Error adding correction: {e}")
            return False
    
    def get_update_status(self) -> Dict[str, Any]:
        pending_count = 0
        if self.database:
            pending_data = self.database.get_pending_training_data()
            pending_count = len(pending_data)
        else:
            pending_count = len(self.pending_corrections)
        
        latest_version = None
        if self.database:
            latest_version = self.database.get_latest_model_version()
        
        status = {
            'training_in_progress': self.training_in_progress,
            'pending_training_samples': pending_count,
            'min_samples_required': self.min_training_samples,
            'last_update_time': self.last_update_time.isoformat() if self.last_update_time else None,
            'update_interval_hours': self.update_interval_hours,
            'latest_model_version': latest_version.get('version') if latest_version else None,
            'model_directory': self.model_dir
        }
        
        return status
    
    def trigger_manual_update(self) -> Dict[str, Any]:
        if self.training_in_progress:
            return {
                'success': False,
                'message': 'Training is already in progress. Please wait.'
            }
        
        if not self.database:
            return {
                'success': False,
                'message': 'Database not available for manual update.'
            }
        
        pending_data = self.database.get_pending_training_data()
        
        if len(pending_data) == 0:
            return {
                'success': False,
                'message': 'No pending training data available for update.'
            }
        
        if len(pending_data) < self.min_training_samples:
            return {
                'success': False,
                'message': f'Not enough training data. Have {len(pending_data)} samples, need at least {self.min_training_samples}.',
                'current_samples': len(pending_data),
                'required_samples': self.min_training_samples
            }
        
        update_thread = threading.Thread(
            target=self._perform_model_update,
            args=(pending_data,),
            daemon=True
        )
        update_thread.start()
        
        return {
            'success': True,
            'message': f'Manual update started with {len(pending_data)} training samples.',
            'samples_count': len(pending_data)
        }
    
    def get_learning_statistics(self) -> Dict[str, Any]:
        stats = {
            'total_corrections': 0,
            'used_for_training': 0,
            'pending_for_training': 0,
            'category_distribution': defaultdict(int),
            'location_distribution': defaultdict(int),
            'model_versions': []
        }
        
        if self.database:
            pending_data = self.database.get_pending_training_data(limit=1000)
            
            for data in pending_data:
                category = self._map_label_to_category(data['correct_label'])
                stats['category_distribution'][category] += 1
                
                if data['location']:
                    stats['location_distribution'][data['location']] += 1
            
            stats['pending_for_training'] = len(pending_data)
            
            latest_version = self.database.get_latest_model_version()
            if latest_version:
                stats['model_versions'].append({
                    'version': latest_version['version'],
                    'training_samples': latest_version['training_samples'],
                    'accuracy': latest_version['accuracy'],
                    'created_at': latest_version['created_at'],
                    'description': latest_version['description']
                })
        
        for correction in self.pending_corrections:
            category = self._map_label_to_category(correction['correct_label'])
            stats['category_distribution'][category] += 1
            
            if correction['location']:
                stats['location_distribution'][correction['location']] += 1
        
        stats['total_corrections'] = sum(stats['category_distribution'].values())
        stats['category_distribution'] = dict(stats['category_distribution'])
        stats['location_distribution'] = dict(stats['location_distribution'])
        
        return stats
