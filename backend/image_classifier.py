import os
import numpy as np
from PIL import Image
import tensorflow as tf
from tensorflow.keras.applications.mobilenet_v2 import MobileNetV2, preprocess_input, decode_predictions
from tensorflow.keras.preprocessing import image

class ImageClassifier:
    def __init__(self, model_path=None):
        self.model_path = model_path
        self.category_mapping = self._init_category_mapping()
        self.model = self._load_model()
        self.img_size = (224, 224)
        
    def _init_category_mapping(self):
        return {
            'recyclable': [
                'bottle', 'water_bottle', 'plastic_bottle', 'glass_bottle',
                'can', 'tin_can', 'aluminum_can',
                'paper', 'newspaper', 'notebook', 'book', 'cardboard',
                'carton', 'milk_carton', 'juice_carton',
                'plastic_bag', 'plastic_container', 'plastic_box',
                'metal', 'metal_container', 'tin', 'aluminum',
                'glass', 'glass_container', 'jar', 'wine_bottle'
            ],
            'hazardous': [
                'battery', 'car_battery', 'lithium_battery', 'button_cell',
                'medicine', 'pill', 'drug', 'medical_supply',
                'chemical', 'cleaner', 'detergent', 'bleach',
                'paint', 'paint_can', 'spray_can', 'aerosol',
                'bulb', 'fluorescent_lamp', 'mercury_lamp',
                'thermometer', 'mercury_thermometer',
                'nail_polish', 'nail_remover', 'solvent'
            ],
            'kitchen': [
                'apple', 'banana', 'orange', 'fruit',
                'vegetable', 'carrot', 'potato', 'tomato',
                'food', 'bread', 'cake', 'cooked_food',
                'bone', 'fish_bone', 'meat_bone',
                'egg', 'egg_shell',
                'tea', 'tea_bag', 'coffee_grounds',
                'peel', 'fruit_peel', 'banana_peel'
            ],
            'other': [
                'cigarette', 'cigarette_butt',
                'diaper', 'baby_diaper',
                'tissue', 'toilet_tissue', 'paper_towel',
                'ceramic', 'ceramic_bowl', 'ceramic_plate',
                'dust', 'dirt', 'ash',
                'styrofoam', 'foam', 'polystyrene'
            ]
        }
    
    def _load_model(self):
        if self.model_path and os.path.exists(self.model_path):
            return tf.keras.models.load_model(self.model_path)
        else:
            return MobileNetV2(weights='imagenet', include_top=True)
    
    def _classify_category(self, predictions):
        best_match = None
        best_score = 0.0
        
        for pred in predictions:
            label = pred[1].lower().replace(' ', '_')
            score = float(pred[2])
            
            for category, keywords in self.category_mapping.items():
                if label in keywords:
                    if score > best_score:
                        best_score = score
                        best_match = (category, pred[1], score)
        
        if best_match:
            return best_match[0], best_match[1], best_match[2]
        else:
            return 'other', predictions[0][1], float(predictions[0][2])
    
    def classify_image(self, image_path):
        try:
            img = Image.open(image_path).convert('RGB')
            img = img.resize(self.img_size)
            
            img_array = image.img_to_array(img)
            img_array = np.expand_dims(img_array, axis=0)
            img_array = preprocess_input(img_array)
            
            predictions = self.model.predict(img_array)
            decoded_predictions = decode_predictions(predictions, top=5)[0]
            
            category, class_label, confidence = self._classify_category(decoded_predictions)
            
            category_names = {
                'recyclable': '可回收物',
                'hazardous': '有害垃圾',
                'kitchen': '厨余垃圾',
                'other': '其他垃圾'
            }
            
            return {
                'class': class_label,
                'category': category,
                'category_name': category_names.get(category, '其他垃圾'),
                'confidence': round(confidence * 100, 2),
                'top_predictions': [
                    {
                        'class': pred[1],
                        'confidence': round(float(pred[2]) * 100, 2)
                    } for pred in decoded_predictions[:3]
                ]
            }
            
        except Exception as e:
            raise Exception(f"Image classification failed: {str(e)}")
    
    def fine_tune(self, images, labels, epochs=5):
        base_model = self.model
        base_model.trainable = True
        
        fine_tune_at = 100
        
        for layer in base_model.layers[:fine_tune_at]:
            layer.trainable = False
        
        base_model.compile(
            optimizer=tf.keras.optimizers.Adam(learning_rate=1e-5),
            loss='categorical_crossentropy',
            metrics=['accuracy']
        )
        
        base_model.fit(images, labels, epochs=epochs, batch_size=16)
        
        return base_model
    
    def save_model(self, save_path):
        self.model.save(save_path)
        print(f"Model saved to: {save_path}")
