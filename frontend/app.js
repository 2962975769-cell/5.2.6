const API_BASE_URL = 'http://localhost:5000/api';

const AppState = {
    currentUser: 'user_' + Math.random().toString(36).substr(2, 9),
    currentImageId: null,
    currentClassification: null,
    userLocation: null,
    selectedCategory: null,
    history: []
};

const DOM = {
    uploadSection: document.getElementById('uploadSection'),
    loadingSection: document.getElementById('loadingSection'),
    resultSection: document.getElementById('resultSection'),
    historySection: document.getElementById('historySection'),
    
    uploadContainer: document.getElementById('uploadContainer'),
    previewContainer: document.getElementById('previewContainer'),
    uploadArea: document.getElementById('uploadArea'),
    fileInput: document.getElementById('fileInput'),
    cameraBtn: document.getElementById('cameraBtn'),
    previewImage: document.getElementById('previewImage'),
    retryBtn: document.getElementById('retryBtn'),
    classifyBtn: document.getElementById('classifyBtn'),
    
    progressBar: document.getElementById('progressBar'),
    
    confidenceValue: document.getElementById('confidenceValue'),
    confidenceBadge: document.getElementById('confidenceBadge'),
    categoryIcon: document.getElementById('categoryIcon'),
    categoryName: document.getElementById('categoryName'),
    wasteType: document.getElementById('wasteType'),
    wasteCategory: document.getElementById('wasteCategory'),
    adviceText: document.getElementById('adviceText'),
    topPredictions: document.getElementById('topPredictions'),
    predictionsList: document.getElementById('predictionsList'),
    
    categoryOptions: document.getElementById('categoryOptions'),
    correctionSubmit: document.getElementById('correctionSubmit'),
    cancelCorrectionBtn: document.getElementById('cancelCorrectionBtn'),
    submitCorrectionBtn: document.getElementById('submitCorrectionBtn'),
    
    recommendationsSection: document.getElementById('recommendationsSection'),
    getRecommendationsBtn: document.getElementById('getRecommendationsBtn'),
    recommendationsList: document.getElementById('recommendationsList'),
    noRecommendations: document.getElementById('noRecommendations'),
    
    newUploadBtn: document.getElementById('newUploadBtn'),
    viewHistoryBtn: document.getElementById('viewHistoryBtn'),
    
    backFromHistoryBtn: document.getElementById('backFromHistoryBtn'),
    historyList: document.getElementById('historyList'),
    noHistory: document.getElementById('noHistory'),
    
    modelStatus: document.getElementById('modelStatus'),
    toast: document.getElementById('toast')
};

const categoryConfig = {
    recyclable: {
        icon: '♻️',
        name: '可回收物',
        color: '#009688'
    },
    hazardous: {
        icon: '⚠️',
        name: '有害垃圾',
        color: '#f44336'
    },
    kitchen: {
        icon: '🍎',
        name: '厨余垃圾',
        color: '#8bc34a'
    },
    other: {
        icon: '🗑️',
        name: '其他垃圾',
        color: '#9e9e9e'
    }
};

function showToast(message, type = 'info') {
    const toast = DOM.toast;
    toast.textContent = message;
    toast.className = 'toast ' + type;
    
    setTimeout(() => {
        toast.classList.add('show');
    }, 10);
    
    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

function showSection(sectionName) {
    const sections = ['uploadSection', 'loadingSection', 'resultSection', 'historySection'];
    sections.forEach(section => {
        if (DOM[section]) {
            DOM[section].style.display = section === sectionName ? 'block' : 'none';
        }
    });
}

function simulateProgress() {
    let progress = 0;
    const interval = setInterval(() => {
        progress += Math.random() * 15;
        if (progress > 90) {
            clearInterval(interval);
            progress = 90;
        }
        DOM.progressBar.style.width = progress + '%';
    }, 200);
    
    return interval;
}

function initUploadArea() {
    const uploadArea = DOM.uploadArea;
    const fileInput = DOM.fileInput;
    
    uploadArea.addEventListener('click', () => {
        fileInput.click();
    });
    
    fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            handleFileSelect(file);
        }
    });
    
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('dragover');
    });
    
    uploadArea.addEventListener('dragleave', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
    });
    
    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            const file = files[0];
            if (file.type.startsWith('image/')) {
                handleFileSelect(file);
            } else {
                showToast('请选择有效的图片文件', 'error');
            }
        }
    });
}

function handleFileSelect(file) {
    if (!file.type.startsWith('image/')) {
        showToast('请选择有效的图片文件', 'error');
        return;
    }
    
    const maxSize = 16 * 1024 * 1024;
    if (file.size > maxSize) {
        showToast('图片文件过大，请选择小于16MB的图片', 'error');
        return;
    }
    
    const reader = new FileReader();
    reader.onload = (e) => {
        DOM.previewImage.src = e.target.result;
        showPreview();
    };
    reader.onerror = () => {
        showToast('图片读取失败，请重试', 'error');
    };
    reader.readAsDataURL(file);
}

function showPreview() {
    DOM.uploadContainer.style.display = 'none';
    DOM.previewContainer.style.display = 'block';
}

function hidePreview() {
    DOM.uploadContainer.style.display = 'flex';
    DOM.previewContainer.style.display = 'none';
    DOM.fileInput.value = '';
}

async function classifyImage() {
    const file = DOM.fileInput.files[0];
    if (!file) {
        showToast('请先选择图片', 'error');
        return;
    }
    
    showSection('loadingSection');
    const progressInterval = simulateProgress();
    
    try {
        const formData = new FormData();
        formData.append('image', file);
        
        const response = await fetch(`${API_BASE_URL}/classify`, {
            method: 'POST',
            body: formData
        });
        
        clearInterval(progressInterval);
        DOM.progressBar.style.width = '100%';
        
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.error || '分类识别失败');
        }
        
        const data = await response.json();
        
        if (data.success) {
            AppState.currentImageId = data.image_id;
            AppState.currentClassification = data.classification;
            
            await saveClassification(data);
            
            setTimeout(() => {
                displayClassificationResult(data);
                showSection('resultSection');
            }, 500);
        } else {
            throw new Error(data.error || '分类识别失败');
        }
        
    } catch (error) {
        clearInterval(progressInterval);
        console.error('Classification error:', error);
        showToast(error.message || '分类识别失败，请重试', 'error');
        showSection('uploadSection');
        hidePreview();
    }
}

async function saveClassification(data) {
    try {
        const classification = data.classification;
        
        let location = null;
        if (AppState.userLocation) {
            location = JSON.stringify({
                latitude: AppState.userLocation.latitude,
                longitude: AppState.userLocation.longitude
            });
        }
        
        const response = await fetch(`${API_BASE_URL}/save-classification`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                user_id: AppState.currentUser,
                image_id: data.image_id,
                waste_type: classification.waste_type,
                waste_category: classification.waste_category,
                confidence: classification.confidence,
                location: location
            })
        });
        
        const result = await response.json();
        if (result.success) {
            AppState.history.unshift({
                image_id: data.image_id,
                waste_type: classification.waste_type,
                waste_category: classification.waste_category,
                confidence: classification.confidence,
                created_at: new Date().toISOString()
            });
        }
        
    } catch (error) {
        console.error('Error saving classification:', error);
    }
}

function displayClassificationResult(data) {
    const classification = data.classification;
    const category = classification.waste_category;
    const config = categoryConfig[category] || categoryConfig.other;
    
    DOM.confidenceValue.textContent = classification.confidence + '%';
    
    DOM.categoryIcon.textContent = config.icon;
    DOM.categoryName.textContent = config.name;
    DOM.wasteType.textContent = classification.waste_type.replace(/_/g, ' ');
    
    DOM.wasteCategory.className = 'waste-category ' + category;
    
    if (classification.disposal_advice && classification.disposal_advice.advice) {
        DOM.adviceText.textContent = classification.disposal_advice.advice;
    } else {
        DOM.adviceText.textContent = '请根据垃圾分类标准进行正确投放';
    }
    
    if (classification.top_predictions && classification.top_predictions.length > 0) {
        DOM.predictionsList.innerHTML = '';
        
        classification.top_predictions.forEach(pred => {
            if (pred.class !== classification.waste_type) {
                const item = document.createElement('div');
                item.className = 'prediction-item';
                item.innerHTML = `
                    <span class="prediction-label">${pred.class.replace(/_/g, ' ')}</span>
                    <span class="prediction-conf">${pred.confidence}%</span>
                `;
                DOM.predictionsList.appendChild(item);
            }
        });
        
        DOM.topPredictions.style.display = DOM.predictionsList.children.length > 0 ? 'block' : 'none';
    }
    
    DOM.recommendationsSection.style.display = 'block';
    DOM.noRecommendations.style.display = 'block';
    DOM.recommendationsList.innerHTML = '<div class="no-recommendations" id="noRecommendations"><p>点击"获取推荐"按钮查看附近的回收点</p></div>';
}

function initCategoryCorrection() {
    const options = DOM.categoryOptions.querySelectorAll('.category-option');
    
    options.forEach(option => {
        option.addEventListener('click', () => {
            options.forEach(opt => opt.classList.remove('selected'));
            option.classList.add('selected');
            
            AppState.selectedCategory = option.dataset.category;
            DOM.correctionSubmit.style.display = 'flex';
        });
    });
    
    DOM.cancelCorrectionBtn.addEventListener('click', () => {
        options.forEach(opt => opt.classList.remove('selected'));
        AppState.selectedCategory = null;
        DOM.correctionSubmit.style.display = 'none';
    });
    
    DOM.submitCorrectionBtn.addEventListener('click', submitCorrection);
}

async function submitCorrection() {
    if (!AppState.selectedCategory || !AppState.currentImageId) {
        showToast('请选择正确的分类', 'error');
        return;
    }
    
    try {
        const correctLabel = AppState.selectedCategory;
        
        let location = null;
        if (AppState.userLocation) {
            location = JSON.stringify({
                latitude: AppState.userLocation.latitude,
                longitude: AppState.userLocation.longitude
            });
        }
        
        const response = await fetch(`${API_BASE_URL}/correct-classification`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                image_id: AppState.currentImageId,
                user_id: AppState.currentUser,
                correct_waste_type: correctLabel,
                location: location
            })
        });
        
        const result = await response.json();
        
        if (result.success) {
            showToast('感谢您的反馈！这将帮助我们改进模型', 'success');
            
            DOM.categoryOptions.querySelectorAll('.category-option').forEach(opt => {
                opt.classList.remove('selected');
            });
            AppState.selectedCategory = null;
            DOM.correctionSubmit.style.display = 'none';
        } else {
            throw new Error(result.error || '提交失败');
        }
        
    } catch (error) {
        console.error('Correction error:', error);
        showToast(error.message || '提交失败，请重试', 'error');
    }
}

async function getRecommendations() {
    const classification = AppState.currentClassification;
    if (!classification) {
        showToast('请先进行垃圾分类', 'error');
        return;
    }
    
    DOM.getRecommendationsBtn.disabled = true;
    DOM.getRecommendationsBtn.textContent = '正在获取推荐...';
    
    try {
        if (!AppState.userLocation) {
            await getUserLocation();
        }
        
        const response = await fetch(`${API_BASE_URL}/recommendations`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                user_id: AppState.currentUser,
                latitude: AppState.userLocation?.latitude || 39.9042,
                longitude: AppState.userLocation?.longitude || 116.4074,
                waste_type: classification.waste_category
            })
        });
        
        const data = await response.json();
        
        if (data.success && data.recommendations.length > 0) {
            displayRecommendations(data.recommendations);
        } else {
            DOM.recommendationsList.innerHTML = '<div class="no-recommendations"><p>附近暂无合适的回收点推荐</p></div>';
        }
        
    } catch (error) {
        console.error('Recommendation error:', error);
        showToast('获取推荐失败，请重试', 'error');
    } finally {
        DOM.getRecommendationsBtn.disabled = false;
        DOM.getRecommendationsBtn.textContent = '获取推荐';
    }
}

function getUserLocation() {
    return new Promise((resolve, reject) => {
        if ('geolocation' in navigator) {
            navigator.geolocation.getCurrentPosition(
                (position) => {
                    AppState.userLocation = {
                        latitude: position.coords.latitude,
                        longitude: position.coords.longitude
                    };
                    resolve(AppState.userLocation);
                },
                (error) => {
                    console.warn('Geolocation error:', error);
                    AppState.userLocation = {
                        latitude: 39.9042,
                        longitude: 116.4074
                    };
                    showToast('使用默认位置，建议开启定位以获得更准确的推荐', 'info');
                    resolve(AppState.userLocation);
                },
                {
                    enableHighAccuracy: true,
                    timeout: 10000,
                    maximumAge: 300000
                }
            );
        } else {
            AppState.userLocation = {
                latitude: 39.9042,
                longitude: 116.4074
            };
            showToast('您的浏览器不支持定位功能', 'info');
            resolve(AppState.userLocation);
        }
    });
}

function displayRecommendations(recommendations) {
    DOM.recommendationsList.innerHTML = '';
    
    recommendations.forEach((rec, index) => {
        const item = document.createElement('div');
        item.className = 'recommendation-item';
        item.style.animationDelay = (index * 0.1) + 's';
        
        const wasteTypesStr = rec.waste_types
            .map(type => {
                const config = categoryConfig[type] || { name: type };
                return config.name;
            })
            .join('、');
        
        item.innerHTML = `
            <div class="recommendation-icon">📍</div>
            <div class="recommendation-info">
                <h4 class="recommendation-name">${rec.name}</h4>
                <p class="recommendation-address">${rec.address}</p>
                <div class="recommendation-details">
                    <div class="recommendation-detail">
                        <span class="detail-icon">⏰</span>
                        <span>${rec.working_hours || '暂无营业时间信息'}</span>
                    </div>
                    <div class="recommendation-detail">
                        <span class="detail-icon">📞</span>
                        <span>${rec.contact_info || '暂无联系方式'}</span>
                    </div>
                    <div class="recommendation-detail">
                        <span class="detail-icon">⭐</span>
                        <span>${rec.rating || '暂无评分'} (${rec.total_reviews || 0}条评价)</span>
                    </div>
                    <div class="recommendation-detail">
                        <span class="detail-icon">🎯</span>
                        <span>可回收: ${wasteTypesStr}</span>
                    </div>
                    ${rec.points_per_kg > 0 ? `
                    <div class="recommendation-detail">
                        <span class="detail-icon">💰</span>
                        <span>${rec.points_per_kg} 积分/公斤</span>
                    </div>
                    ` : ''}
                </div>
            </div>
            <div class="recommendation-score">
                <div class="score-value">${rec.recommendation_score}%</div>
                <div class="score-label">推荐度</div>
                <div class="score-label">距离: ${rec.distance_km} km</div>
            </div>
        `;
        
        DOM.recommendationsList.appendChild(item);
    });
}

async function loadUserHistory() {
    try {
        const response = await fetch(`${API_BASE_URL}/user-history`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                user_id: AppState.currentUser
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            AppState.history = data.history || [];
            displayHistory();
        }
    } catch (error) {
        console.error('Error loading history:', error);
        displayHistory();
    }
}

function displayHistory() {
    DOM.historyList.innerHTML = '';
    
    if (AppState.history.length === 0) {
        DOM.noHistory.style.display = 'block';
        return;
    }
    
    DOM.noHistory.style.display = 'none';
    
    AppState.history.forEach((item, index) => {
        const category = item.waste_category;
        const config = categoryConfig[category] || categoryConfig.other;
        
        const historyItem = document.createElement('div');
        historyItem.className = 'history-item';
        
        const date = item.created_at ? new Date(item.created_at) : new Date();
        const formattedDate = date.toLocaleString('zh-CN', {
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit'
        });
        
        historyItem.innerHTML = `
            <div class="history-icon">${config.icon}</div>
            <div class="history-info">
                <h4 class="history-type">${item.waste_type.replace(/_/g, ' ')}</h4>
                <p class="history-category">${config.name}</p>
                <p class="history-time">${formattedDate}</p>
            </div>
            <div class="history-confidence">
                <div class="score-value">${item.confidence || 'N/A'}%</div>
                <div class="score-label">置信度</div>
            </div>
        `;
        
        DOM.historyList.appendChild(historyItem);
    });
}

async function checkModelStatus() {
    try {
        const response = await fetch(`${API_BASE_URL}/model-update-status`);
        const data = await response.json();
        
        if (data.success) {
            const status = data.status;
            let statusText = '模型状态: 正常';
            
            if (status.training_in_progress) {
                statusText = '模型状态: 正在训练中...';
            } else if (status.pending_training_samples > 0) {
                statusText = `待训练样本: ${status.pending_training_samples}`;
            }
            
            if (status.latest_model_version) {
                statusText += ` | 版本: ${status.latest_model_version}`;
            }
            
            DOM.modelStatus.textContent = statusText;
        }
    } catch (error) {
        console.error('Error checking model status:', error);
    }
}

function initEventListeners() {
    DOM.retryBtn.addEventListener('click', hidePreview);
    DOM.classifyBtn.addEventListener('click', classifyImage);
    DOM.newUploadBtn.addEventListener('click', () => {
        hidePreview();
        showSection('uploadSection');
    });
    
    DOM.getRecommendationsBtn.addEventListener('click', getRecommendations);
    
    DOM.viewHistoryBtn.addEventListener('click', async () => {
        await loadUserHistory();
        showSection('historySection');
    });
    
    DOM.backFromHistoryBtn.addEventListener('click', () => {
        showSection('resultSection');
    });
}

function init() {
    console.log('智能废弃物分类与回收助手启动');
    console.log('当前用户ID:', AppState.currentUser);
    
    initUploadArea();
    initCategoryCorrection();
    initEventListeners();
    
    checkModelStatus();
    
    setInterval(checkModelStatus, 60000);
    
    getUserLocation().then(() => {
        console.log('位置信息已获取:', AppState.userLocation);
    });
}

document.addEventListener('DOMContentLoaded', init);
