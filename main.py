# -*- coding: utf-8 -*-
import json
import requests
import re
import pandas as pd
from typing import Optional, Dict, List, Any
from sentence_transformers import SentenceTransformer
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

class JSONTableText2SQLProcessor:
    def __init__(self, json_table_path: str, excel_structure_path: str = None, api_config: Dict[str, Any] = None):
        """
        初始化JSON表格的text2SQL处理器
        :param json_table_path: JSON表格文件路径
        :param excel_structure_path: Excel表结构文件路径
        :param api_config: API配置字典，包含url、headers、model等参数
        """
        self.table_data = self._load_json_table(json_table_path)
        self.table_columns = self._get_table_columns()
        
        # 加载Excel表结构信息
        self.table_structure_df = self._load_excel_structure(excel_structure_path) if excel_structure_path else None
        self.field_mappings = self._build_field_mappings()
        
        # 设置默认API配置
        self.api_config = api_config or {
            "url": "http://10.144.48.55:8080/09t2ly/v1/chat/completions",
            "headers": {
                "Host": "msmp-llm.spdbbiz.com",
                "Authorization": "0ym8vlwlncm0dulx5pqptf6zy3tyddwg",
                "Content-Type": "application/json"
            },
            "model": "qwen",
            "temperature": 0.2,
            "top_p": 1.0,
            "stream": False,
            "timeout": 120
        }
        
        # 提取表格中的所有关键词，用于快速匹配
        self.table_keywords = self._extract_table_keywords()
        
        # 初始化相似度模型和问题数据库
        self.similarity_model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        self.question_database = self._build_question_database()
    
    def _load_excel_structure(self, excel_path: str) -> pd.DataFrame:
        """
        从Excel文件加载表结构信息
        :param excel_path: Excel文件路径
        :return: 表结构DataFrame
        """
        try:
            # 读取Excel文件
            df = pd.read_excel(excel_path)
            print(f"成功加载表结构Excel，共{len(df)}行，{len(df.columns)}列")
            print(f"列名: {list(df.columns)}")
            return df
        except Exception as e:
            print(f"加载Excel表结构失败: {str(e)}")
            return None
    
    def _build_field_mappings(self) -> Dict[str, Dict[str, str]]:
        """
        构建字段映射关系：中文名 -> 字段名 -> 数据类型
        :return: 字段映射字典
        """
        if self.table_structure_df is None:
            return {}
        
        mappings = {}
        try:
            # 假设Excel结构为：类型信息 | 运行级别(TECME) | 设计任务及行级别(TECME)、近3年引入方案数 | FPT_RJ_ZH_FUN_KL | NUMBER(4,1)
            for _, row in self.table_structure_df.iterrows():
                if len(row) >= 5:
                    field_name = str(row[3]).strip()  # 字段名，如 FPT_RJ_ZH_FUN_KL
                    chinese_meaning = str(row[1]).strip()  # 中文含义，如 "运行级别(TECME)"
                    data_type = str(row[4]).strip()  # 数据类型，如 NUMBER(4,1)
                    
                    if field_name and field_name != 'nan':
                        # 从中文含义中提取更简洁的描述
                        chinese_desc = self._extract_chinese_description(chinese_meaning)
                        
                        mappings[field_name] = {
                            'chinese': chinese_desc,
                            'data_type': data_type,
                            'full_chinese': chinese_meaning
                        }
            
            print(f"构建了 {len(mappings)} 个字段映射")
            return mappings
            
        except Exception as e:
            print(f"构建字段映射失败: {str(e)}")
            return {}
    
    def _extract_chinese_description(self, chinese_meaning: str) -> str:
        """
        从中文含义中提取简洁描述
        :param chinese_meaning: 原始中文含义
        :return: 简洁描述
        """
        # 移除括号内容，提取主要描述
        cleaned = re.sub(r'\([^)]*\)', '', chinese_meaning)
        cleaned = re.sub(r'（[^）]*）', '', cleaned)
        cleaned = cleaned.strip()
        
        # 如果包含"如"字，取"如"之前的内容
        if '如' in cleaned:
            cleaned = cleaned.split('如')[0].strip()
        
        return cleaned if cleaned else chinese_meaning
    
    def _load_json_table(self, json_path: str) -> List[Dict[str, Any]]:
        """加载JSON格式的表格数据"""
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # 确保数据是列表形式的记录
            if not isinstance(data, list):
                raise ValueError("JSON表格必须是包含记录的列表")
                
            # 确保列表中的元素是字典
            if not all(isinstance(item, dict) for item in data):
                raise ValueError("JSON表格中的每个元素必须是字典")
                
            return data
        except Exception as e:
            raise RuntimeError(f"加载JSON表格失败: {str(e)}")
    
    def _get_table_columns(self) -> List[str]:
        """获取表格的所有列名"""
        if not self.table_data:
            return []
            
        # 获取第一行记录的所有键作为列名
        columns = set(self.table_data[0].keys())
        
        # 检查其他记录是否有额外的列
        for record in self.table_data[1:]:
            columns.update(record.keys())
            
        return sorted(columns)
    
    def _extract_table_keywords(self) -> set:
        """提取表格中的所有关键词，用于快速匹配"""
        keywords = set()
        
        # 添加列名作为关键词
        for col in self.table_columns:
            keywords.update(re.split(r'\W+', col.lower()))
        
        # 添加表格内容作为关键词
        for record in self.table_data:
            for value in record.values():
                # 处理字符串类型的值
                if isinstance(value, str):
                    keywords.update(re.split(r'\W+', value.lower()))
                # 处理数字类型的值
                elif isinstance(value, (int, float)):
                    keywords.add(str(value).lower())
        
        # 过滤空字符串
        return {kw for kw in keywords if kw}
    
    def _build_question_database(self) -> List[Dict[str, Any]]:
        """构建问题数据库，包含常见问题和对应的SQL"""
        common_questions = [
            {
                "question": "已婚员工",
                "sql": "SELECT name FROM table_data WHERE mar_status = '已婚'",
                "source": "常见问题库"
            },
            {
                "question": "中国香港国籍的员工",
                "sql": "SELECT name FROM table_data WHERE country = '中国香港'",
                "source": "常见问题库"
            },
            {
                "question": "计算平均工资",
                "sql": "SELECT AVG(salary) as avg_salary FROM table_data",
                "source": "常见问题库"
            }
        ]
        
        # 基于表结构动态生成问题
        if self.field_mappings:
            for field_name, mapping in self.field_mappings.items():
                chinese_desc = mapping['chinese']
                data_type = mapping['data_type']
                
                # 根据数据类型生成示例问题
                if 'VARCHAR' in data_type.upper():
                    common_questions.append({
                        "question": f"{chinese_desc}为A的员工",
                        "sql": f"SELECT * FROM table_data WHERE {field_name} = 'A'",
                        "source": "表结构驱动"
                    })
                elif 'NUMBER' in data_type.upper():
                    common_questions.append({
                        "question": f"{chinese_desc}大于10的员工",
                        "sql": f"SELECT * FROM table_data WHERE {field_name} > 10",
                        "source": "表结构驱动"
                    })
        
        # 为每个问题生成嵌入向量
        questions = [q["question"] for q in common_questions]
        if questions:
            embeddings = self.similarity_model.encode(questions)
            for i, q in enumerate(common_questions):
                q["embedding"] = embeddings[i]
            
        return common_questions
    
    def _find_exact_question(self, query: str) -> Optional[Dict[str, Any]]:
        """
        精确查找问题（完全匹配）
        :param query: 用户查询
        :return: 匹配的问题或None
        """
        query_lower = query.lower().strip()
        for q in self.question_database:
            if q["question"].lower().strip() == query_lower:
                return q
        return None
    
    def _find_similar_questions(self, query: str, threshold: float = 0.7) -> List[Dict[str, Any]]:
        """查找相似的问题"""
        if not self.question_database or not hasattr(self.question_database[0], 'get') or 'embedding' not in self.question_database[0]:
            return []
            
        query_embedding = self.similarity_model.encode([query])
        results = []
        
        for q in self.question_database:
            similarity = cosine_similarity(query_embedding, [q["embedding"]])[0][0]
            if similarity > threshold:
                results.append({
                    "question": q["question"],
                    "sql": q["sql"],
                    "source": q["source"],
                    "score": similarity
                })
        
        # 按相似度排序
        results.sort(key=lambda x: x["score"], reverse=True)
        return results
    
    def _search_table_directly(self, query: str) -> Optional[Dict[str, Any]]:
        """
        直接从JSON表格中查找答案
        :param query: 用户查询
        :return: 匹配结果或None
        """
        # 预处理查询，提取关键词
        query_words = set(re.split(r'\W+', query.lower()))
        query_words.discard('')  # 移除空字符串
        
        # 检查查询词是否在表格关键词中
        matching_words = query_words.intersection(self.table_keywords)
        if not matching_words:
            return None
        
        # 尝试在表格中查找匹配的记录
        results = []
        for record in self.table_data:
            record_match = False
            # 检查记录的每个字段
            for key, value in record.items():
                # 处理字符串值
                if isinstance(value, str) and any(word in value.lower() for word in query_words):
                    record_match = True
                    break
                # 处理数字值
                elif isinstance(value, (int, float)) and str(value).lower() in query_words:
                    record_match = True
                    break
            
            if record_match:
                results.append(record)
        
        if results:
            return {
                'source': 'table',
                'query': query,
                'results': results[:5],  # 返回前5条结果
                'count': len(results)
            }
        
        return None
    
    def _call_api_for_sql(self, query: str) -> Optional[Dict[str, Any]]:
        """
        调用大模型API生成SQL查询
        :param query: 用户查询
        :return: API返回结果或None
        """
        try:
            # 准备发送给API的提示词，包含详细的表结构信息
            table_schema = self._get_table_schema()
            structure_section = self._get_structure_section()
            
            prompt = f"""
请基于以下表结构信息，将自然语言查询转换为精确的SQL语句。

{structure_section}

当前表格的实际结构:
{table_schema}

查询内容: {query}

重要要求:
1. 请生成效率最高的、逻辑最精确的唯一SQL查询语句
2. 不需要任何分析过程，只返回SQL语句
3. 涉及条件判断时，优先选用表中已有字段
4. 需考虑所有可以判断出的情况，确保查询逻辑完整
5. 最终查询结果仅显示具体所需的相关字段，不要使用SELECT *
6. 使用正确的表名和列名，表名为'table_data'
7. 确保SQL语句语法正确
8. 字符串值使用单引号，数值直接使用
9. 特别注意字段的数据类型（VARCHAR2需要引号，NUMBER不需要）

请直接返回SQL语句:
"""
            
            # 调用API
            response = self._call_llm_api(prompt)
            
            if response:
                return {
                    'source': 'api',
                    'query': query,
                    'sql': response.strip()
                }
            
            return None
                
        except Exception as e:
            print(f"API调用出错: {str(e)}")
            return None
    
    def _get_structure_section(self) -> str:
        """
        生成表结构信息部分
        :return: 表结构部分的字符串
        """
        if not self.field_mappings:
            return "表结构信息: 无"
        
        structure_section = "详细的表结构信息（来自Excel文档）:\n"
        structure_section += "| 字段名 | 中文含义 | 数据类型 |\n"
        structure_section += "|--------|----------|----------|\n"
        
        for field_name, mapping in self.field_mappings.items():
            structure_section += f"| {field_name} | {mapping['chinese']} | {mapping['data_type']} |\n"
        
        return structure_section
    
    def _call_llm_api(self, prompt: str) -> Optional[str]:
        """
        调用LLM API并返回响应内容
        :param prompt: 提示词
        :return: API返回的内容或None
        """
        try:
            # 使用系统提示词 + 用户提示词的结构
            system_prompt = """你是一个专业的SQL转换助手。请将自然语言查询转换为准确的SQL语句。
注意事项:
1. 只返回SQL语句，不要包含任何解释
2. 使用正确的表名和列名
3. 确保SQL语法正确
4. 表名为: table_data
5. 参考表结构信息中的字段映射关系
6. 特别注意字段的数据类型（字符串类型需要单引号，数字类型不需要）
7. 优先使用表中已有的字段进行条件过滤"""
            
            msg_dicts = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ]
            
            data = {
                "model": self.api_config["model"],
                "messages": msg_dicts,
                "stream": self.api_config["stream"],
                "top_p": self.api_config["top_p"],
                "temperature": self.api_config["temperature"]
            }
            
            resp = requests.post(
                self.api_config["url"],
                headers=self.api_config["headers"],
                json=data,
                timeout=self.api_config["timeout"]
            )
            
            result = resp.json()
            
            # 适配 OpenAI 风格返回
            if "choices" in result and result["choices"]:
                return result["choices"][0]["message"]["content"]
            else:
                print(f"API返回格式异常: {result}")
                return None
                
        except requests.exceptions.Timeout:
            print("API调用超时")
            return None
        except requests.exceptions.RequestException as e:
            print(f"API请求错误: {str(e)}")
            return None
        except json.JSONDecodeError as e:
            print(f"API响应JSON解析错误: {str(e)}")
            return None
    
    def _get_table_schema(self) -> str:
        """获取表格结构描述，用于生成SQL"""
        schema = "表名: table_data\n"
        schema += "列名及示例值:\n"
        
        # 收集每列的数据类型和示例值
        column_info = {}
        for col in self.table_columns:
            # 查找有值的记录来确定数据类型
            for record in self.table_data:
                if col in record and record[col] is not None:
                    value = record[col]
                    data_type = type(value).__name__
                    column_info[col] = (data_type, str(value)[:50])  # 限制示例值长度
                    break
        
        for col, (data_type, example) in column_info.items():
            schema += f"- {col}: {data_type} (示例: {example})\n"
            
        return schema
    
    def process_query(self, query: str) -> Dict[str, Any]:
        """
        处理用户查询，按照新的查找顺序
        :param query: 用户查询
        :return: 处理结果
        """
        # 1. 首先精确查找问题（完全匹配）
        exact_question = self._find_exact_question(query)
        if exact_question:
            return {
                'source': 'exact_question',
                'query': query,
                'sql': exact_question["sql"],
                'matched_question': exact_question["question"]
            }
        
        # 2. 查找相似问题
        similar_questions = self._find_similar_questions(query, threshold=0.7)
        if similar_questions:
            # 返回相似度最高的问题
            best_match = similar_questions[0]
            return {
                'source': 'similar_question',
                'query': query,
                'sql': best_match["sql"],
                'similar_questions': similar_questions,
                'best_match_score': best_match["score"],
                'matched_question': best_match["question"]
            }
        
        # 3. 如果问题库中没有匹配，调用API生成SQL（结合表结构信息）
        api_result = self._call_api_for_sql(query)
        if api_result:
            return api_result
        
        # 4. 如果API也失败，尝试直接从表格查找
        table_result = self._search_table_directly(query)
        if table_result:
            return table_result
        
        # 5. 如果都失败，返回错误信息
        return {
            'source': 'none',
            'query': query,
            'error': '无法处理该查询',
            'similar_questions': similar_questions
        }

def main():
    """主函数，实现交互式查询"""
    # 自定义API配置
    custom_api_config = {
        "url": "http://10.144.48.55:8080/09t2ly/v1/chat/completions",
        "headers": {
            "Host": "msmp-llm.spdbbiz.com",
            "Authorization": "0ym8vlwlncm0dulx5pqptf6zy3tyddwg",
            "Content-Type": "application/json"
        },
        "model": "qwen",
        "temperature": 0.2,
        "top_p": 1.0,
        "stream": False,
        "timeout": 120
    }
    
    # 初始化处理器（使用Excel表结构文件）
    processor = JSONTableText2SQLProcessor(
        json_table_path='/home/psoft/rec_ai/text2sqlv2/output.json',
        excel_structure_path='/path/to/your/structure.xlsx',  # 替换为您的Excel表结构文件路径
        api_config=custom_api_config
    )

    print("=== 文本转SQL查询系统 ===")
    print("输入 'q' 退出程序")
    print("=" * 30)

    while True:
        question = input("\n请输入你的问题（输入q退出）: ")
        if question.lower() == 'q':
            break

        # 处理查询
        response = processor.process_query(question)

        # 显示结果
        print(f"\n查询: {question}")
        print(f"处理方式: {response['source']}")
        
        if response['source'] == 'exact_question':
            print(f"\n找到完全匹配的问题:")
            print(f"匹配问题: {response['matched_question']}")
            print(f"SQL: {response['sql']}")
            
        elif response['source'] == 'similar_question':
            print(f"\n找到相似问题:")
            print(f"匹配问题: {response['matched_question']}")
            print(f"SQL: {response['sql']}")
            print(f"相似度得分: {response['best_match_score']:.4f}")
            
        elif response['source'] == 'api':
            print(f"\n通过API生成SQL:")
            print(f"SQL: {response['sql']}")
            
        elif response['source'] == 'table':
            print(f"\n直接从表格中找到 {response['count']} 条匹配结果:")
            for i, item in enumerate(response['results'], 1):
                print(f"  结果 {i}: {item}")
                
        else:
            print(f"\n错误: {response['error']}")

if __name__ == "__main__":
    main()