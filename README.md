# 智能废弃物分类与回收助手

一个基于深度学习的智能垃圾分类系统，使用MobileNet进行图像分类，结合协同过滤推荐算法和主动学习机制，实现废弃物的智能识别与回收推荐。

## 功能特性

### 📷 图像分类识别
- 使用 **MobileNetV2** 轻量级卷积神经网络进行实时图像分类
- 支持识别多种废弃物类型：可回收物、有害垃圾、厨余垃圾、其他垃圾
- 快速推理，适合移动端和嵌入式设备部署

### 📍 回收点推荐系统
- 基于 **协同过滤算法** 的个性化推荐
- 结合用户地理位置和历史行为数据
- 推荐最近的回收点和兑换积分信息
- 多维度评分：距离、评分、可回收类型、营业时间等

### 🤖 主动学习机制
- 允许用户纠正识别结果
- 模型定期增量更新，适配本地常见垃圾类型
- 自动收集用户反馈数据用于模型优化
- 支持手动触发模型训练

### 📊 完整的数据库系统
- SQLite 轻量级数据库
- 存储用户历史分类记录
- 管理回收点信息和垃圾类别
- 追踪模型版本和训练数据

## 项目架构

```
5.2.6/
├── backend/                    # 后端代码
│   ├── app.py                 # Flask API 主入口
│   ├── image_classifier.py    # 图像分类模块 (MobileNet)
│   ├── database.py            # 数据库操作模块
│   ├── recommendation.py      # 推荐系统模块 (协同过滤)
│   ├── active_learning.py     # 主动学习机制
│   ├── requirements.txt       # Python 依赖包
│   ├── uploads/              # 上传图片存储目录
│   ├── models/               # 模型存储目录
│   └── waste_assistant.db    # SQLite 数据库 (运行时生成)
├── frontend/                  # 前端代码
│   ├── index.html            # 主页面
│   ├── styles.css            # 样式文件
│   └── app.js                # 前端逻辑
├── start_backend.bat         # Windows 启动脚本
├── README.md                 # 项目说明文档
├── LICENSE                   # 许可证文件
└── .gitignore               # Git 忽略配置
```

## 技术栈

### 后端
- **框架**: Flask 2.3.3
- **深度学习**: TensorFlow 2.13.0 + Keras
- **模型**: MobileNetV2 (预训练于 ImageNet)
- **数据库**: SQLite
- **跨域**: Flask-CORS

### 前端
- **HTML5**: 响应式布局
- **CSS3**: 现代样式设计
- **JavaScript**: ES6+ 原生实现
- **Geolocation API**: 定位服务

## 安装与运行

### 环境要求
- Python 3.8+
- pip 包管理器
- 现代浏览器 (Chrome, Firefox, Edge, Safari)

### 快速启动 (Windows)

1. **克隆或下载项目**
   ```bash
   cd 5.2.6
   ```

2. **启动后端服务**
   
   双击运行 `start_backend.bat`，或在命令行中执行：
   ```bash
   start_backend.bat
   ```
   
   该脚本会自动：
   - 创建 Python 虚拟环境
   - 安装所有依赖包
   - 启动 Flask 服务器 (端口 5000)

3. **访问前端页面**
   
   用浏览器打开 `frontend/index.html` 文件：
   ```
   双击 frontend/index.html
   ```

### 手动安装

1. **创建虚拟环境**
   ```bash
   cd backend
   python -m venv venv
   ```

2. **激活虚拟环境**
   ```bash
   # Windows
   venv\Scripts\activate
   
   # macOS/Linux
   source venv/bin/activate
   ```

3. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

4. **启动后端**
   ```bash
   python app.py
   ```

5. **访问前端**
   - 直接在浏览器中打开 `frontend/index.html`
   - 或使用本地 HTTP 服务器：
     ```bash
     cd frontend
     python -m http.server 8080
     ```
     然后访问 `http://localhost:8080`

## API 接口

### 图像分类

**POST** `/api/classify`

上传图片进行垃圾分类识别。

**请求参数**：
- `image`: 图片文件 (multipart/form-data)

**响应示例**：
```json
{
  "success": true,
  "classification": {
    "waste_type": "plastic_bottle",
    "waste_category": "recyclable",
    "confidence": 95.42,
    "disposal_advice": {
      "waste_type": "plastic_bottle",
      "category": "recyclable",
      "advice": "塑料瓶→清洗后投入可回收箱",
      "description": "PET塑料瓶，如矿泉水瓶、饮料瓶等"
    }
  },
  "image_id": "uuid_filename.jpg"
}
```

### 获取推荐

**POST** `/api/recommendations`

根据用户位置和垃圾类型推荐回收点。

**请求参数**：
```json
{
  "user_id": "user_xxxxx",
  "latitude": 39.9042,
  "longitude": 116.4074,
  "waste_type": "recyclable"
}
```

**响应示例**：
```json
{
  "success": true,
  "recommendations": [
    {
      "id": 1,
      "name": "市中心环保回收站",
      "address": "北京市朝阳区建国路88号",
      "distance_km": 2.3,
      "recommendation_score": 92.5,
      "rating": 4.5,
      "points_per_kg": 2.0
    }
  ]
}
```

### 提交纠正

**POST** `/api/correct-classification`

提交识别结果纠正，用于主动学习。

**请求参数**：
```json
{
  "image_id": "uuid_filename.jpg",
  "user_id": "user_xxxxx",
  "correct_waste_type": "recyclable",
  "location": "北京市朝阳区"
}
```

### 模型状态

**GET** `/api/model-update-status`

获取模型更新状态。

**响应示例**：
```json
{
  "success": true,
  "status": {
    "training_in_progress": false,
    "pending_training_samples": 5,
    "min_samples_required": 10,
    "latest_model_version": "v_20260503_103000"
  }
}
```

## 垃圾分类体系

| 类别 | 图标 | 包含物品 | 处理建议 |
|------|------|----------|----------|
| 可回收物 | ♻️ | 塑料瓶、玻璃瓶、易拉罐、纸张、纸箱等 | 清洗后投入可回收箱 |
| 有害垃圾 | ⚠️ | 电池、药品、油漆、荧光灯、温度计等 | 投入有害垃圾专用回收箱 |
| 厨余垃圾 | 🍎 | 果皮、菜叶、剩饭剩菜、蛋壳、茶叶等 | 沥干水分后投入厨余垃圾桶 |
| 其他垃圾 | 🗑️ | 烟头、陶瓷、纸巾、泡沫塑料等 | 投入其他垃圾桶 |

## 主动学习机制

### 工作原理

1. **数据收集**：用户上传图片并分类，如识别错误可提交纠正
2. **数据积累**：系统积累足够数量的带标签数据（默认10条）
3. **模型更新**：自动或手动触发模型增量训练
4. **模型部署**：训练完成后自动加载新模型

### 触发条件

- **自动更新**：每24小时检查一次，如有足够数据则自动训练
- **手动触发**：积累足够数据后，系统自动开始训练
- **最小样本数**：默认10条带标签数据

## 协同过滤推荐

### 推荐算法

系统采用**混合推荐算法**，综合考虑：

1. **基于位置的推荐** (40%)
   - 使用 Haversine 公式计算距离
   - 距离越近评分越高

2. **类型匹配** (25%)
   - 回收点是否支持该类垃圾回收

3. **用户评分** (15%)
   - 其他用户的评分和评价数量

4. **积分奖励** (10%)
   - 每公斤可获得的积分

5. **营业时间** (5%)
   - 24小时营业评分最高

6. **协同过滤** (5%)
   - 基于用户历史行为的个性化推荐
   - 计算用户相似度和物品相似度

## 开发与扩展

### 添加新的垃圾类型

编辑 `backend/database.py` 中的 `_init_default_waste_types` 方法，添加新的垃圾类型和处理建议。

### 自定义回收点数据

在 `_init_default_recycling_points` 方法中添加或修改回收点信息。

### 调整模型参数

在 `backend/image_classifier.py` 中调整：
- `img_size`: 输入图像尺寸
- 微调时的 `epochs` 和 `batch_size`
- 学习率等超参数

### 调整推荐权重

在 `backend/recommendation.py` 中的 `_calculate_distance` 方法附近修改各因素的权重值。

## 注意事项

### 首次运行
- 首次运行时会自动下载 MobileNetV2 预训练模型 (~14MB)
- 首次启动会创建数据库并初始化默认数据

### 性能优化
- MobileNetV2 在 CPU 上也能快速推理
- 图片大小建议控制在 5MB 以内
- 支持的图片格式：JPG、PNG、GIF

### 安全考虑
- 上传的图片会存储在 `uploads` 目录
- 建议定期清理旧图片或设置自动清理机制
- 生产环境建议使用 HTTPS

## 许可证

MIT License - 详见 LICENSE 文件

## 贡献

欢迎提交 Issue 和 Pull Request 来改进这个项目。

## 联系方式

如有问题或建议，请通过以下方式联系：
- 提交 GitHub Issue
- 发送邮件至项目维护者
