# 创建一个下载脚本 download_model.py
from sentence_transformers import SentenceTransformer
import os
os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'
# 下载模型
print("正在下载模型...")
model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

# 保存到本地
model_path = r"C:\Users\HP\Desktop\fsdownload\models\paraphrase-multilingual-MiniLM-L12-v2"
os.makedirs(os.path.dirname(model_path), exist_ok=True)
model.save(model_path)
print(f"模型已保存到: {model_path}")
