from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import sys
from werkzeug.utils import secure_filename
import uuid

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from image_classifier import ImageClassifier
from database import Database
from recommendation import RecommendationEngine
from active_learning import ActiveLearningManager

app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

classifier = ImageClassifier()
database = Database()
recommendation_engine = RecommendationEngine()
active_learning_manager = ActiveLearningManager()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/api/classify', methods=['POST'])
def classify_waste():
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided'}), 400
    
    file = request.files['image']
    
    if file.filename == '':
        return jsonify({'error': 'No image selected'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4()}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(filepath)
        
        try:
            classification_result = classifier.classify_image(filepath)
            waste_type = classification_result['class']
            confidence = classification_result['confidence']
            
            disposal_advice = database.get_disposal_advice(waste_type)
            
            response = {
                'success': True,
                'classification': {
                    'waste_type': waste_type,
                    'waste_category': classification_result['category'],
                    'confidence': confidence,
                    'disposal_advice': disposal_advice
                },
                'image_id': unique_filename
            }
            
            return jsonify(response), 200
            
        except Exception as e:
            return jsonify({'error': f'Classification failed: {str(e)}'}), 500
    else:
        return jsonify({'error': 'Invalid file type'}), 400

@app.route('/api/recommendations', methods=['POST'])
def get_recommendations():
    try:
        data = request.json
        
        user_id = data.get('user_id')
        latitude = data.get('latitude')
        longitude = data.get('longitude')
        waste_type = data.get('waste_type')
        
        if not all([user_id, latitude, longitude, waste_type]):
            return jsonify({'error': 'Missing required parameters'}), 400
        
        recommendations = recommendation_engine.get_recommendations(
            user_id=user_id,
            latitude=latitude,
            longitude=longitude,
            waste_type=waste_type
        )
        
        return jsonify({
            'success': True,
            'recommendations': recommendations
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Recommendation failed: {str(e)}'}), 500

@app.route('/api/correct-classification', methods=['POST'])
def correct_classification():
    try:
        data = request.json
        
        image_id = data.get('image_id')
        user_id = data.get('user_id')
        correct_waste_type = data.get('correct_waste_type')
        user_location = data.get('location')
        
        if not all([image_id, user_id, correct_waste_type]):
            return jsonify({'error': 'Missing required parameters'}), 400
        
        success = active_learning_manager.add_correction(
            image_id=image_id,
            user_id=user_id,
            correct_label=correct_waste_type,
            location=user_location
        )
        
        if success:
            return jsonify({
                'success': True,
                'message': 'Correction saved successfully for active learning'
            }), 200
        else:
            return jsonify({'error': 'Failed to save correction'}), 500
            
    except Exception as e:
        return jsonify({'error': f'Correction failed: {str(e)}'}), 500

@app.route('/api/model-update-status', methods=['GET'])
def get_model_update_status():
    try:
        status = active_learning_manager.get_update_status()
        return jsonify({
            'success': True,
            'status': status
        }), 200
    except Exception as e:
        return jsonify({'error': f'Failed to get status: {str(e)}'}), 500

@app.route('/api/waste-types', methods=['GET'])
def get_waste_types():
    try:
        waste_types = database.get_all_waste_types()
        return jsonify({
            'success': True,
            'waste_types': waste_types
        }), 200
    except Exception as e:
        return jsonify({'error': f'Failed to get waste types: {str(e)}'}), 500

@app.route('/api/user-history', methods=['POST'])
def get_user_history():
    try:
        data = request.json
        user_id = data.get('user_id')
        
        if not user_id:
            return jsonify({'error': 'Missing user_id parameter'}), 400
        
        history = database.get_user_history(user_id)
        return jsonify({
            'success': True,
            'history': history
        }), 200
    except Exception as e:
        return jsonify({'error': f'Failed to get user history: {str(e)}'}), 500

@app.route('/api/save-classification', methods=['POST'])
def save_classification():
    try:
        data = request.json
        
        user_id = data.get('user_id')
        image_id = data.get('image_id')
        waste_type = data.get('waste_type')
        waste_category = data.get('waste_category')
        confidence = data.get('confidence')
        location = data.get('location')
        
        if not all([user_id, image_id, waste_type, waste_category]):
            return jsonify({'error': 'Missing required parameters'}), 400
        
        success = database.save_classification(
            user_id=user_id,
            image_id=image_id,
            waste_type=waste_type,
            waste_category=waste_category,
            confidence=confidence,
            location=location
        )
        
        if success:
            return jsonify({
                'success': True,
                'message': 'Classification saved successfully'
            }), 200
        else:
            return jsonify({'error': 'Failed to save classification'}), 500
            
    except Exception as e:
        return jsonify({'error': f'Save failed: {str(e)}'}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
