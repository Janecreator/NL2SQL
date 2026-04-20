# Text2SQL - Natural Language to SQL Query System

## Introduction

Text2SQL is a natural language to SQL query system powered by Large Language Models (LLM) and semantic similarity matching. By reading JSON-formatted table data and Excel-formatted table structure files, the system automatically converts user's natural language questions into accurate SQL queries. It supports three processing methods: exact matching, similarity matching, and API-based intelligent generation.

## Features

- **Multiple Query Processing Methods**:
  - Exact Matching: Perfect match with existing questions
  - Similarity Matching: Find similar questions based on semantic similarity
  - API Generation: Dynamically generate SQL using LLM
  - Direct Table Search: Retrieve directly from JSON data
- **Excel Table Structure Driven**: Read field mapping relationships from Excel files (field name → Chinese meaning → data type)
- **Intelligent Prompt Construction**: Automatically generate prompts with detailed table structure information
- **Dynamic Question Database**: Automatically generate example questions based on table structure
- **Multi-level Fallback Mechanism**: Ensures queries receive effective responses whenever possible

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                   Text2SQL Query System                      │
├─────────────────────────────────────────────────────────────┤
│  Input Layer                                                 │
│  ├── JSON Table Data (output.json)                          │
│  └── Excel Structure File (structure.xlsx)                  │
├─────────────────────────────────────────────────────────────┤
│  Processing Layer                                            │
│  ├── Exact Matching (Perfect Match)                         │
│  ├── Similarity Matching (Sentence-BERT + Cosine)           │
│  ├── API Generation (LLM)                                   │
│  └── Direct Table Search                                     │
├─────────────────────────────────────────────────────────────┤
│  Output Layer                                                │
│  └── SQL Statement / Table Query Results                    │
└─────────────────────────────────────────────────────────────┘
```

## Query Processing Flow

```
User Input Query
     ↓
┌────────────────────────┐
│  1. Exact Matching     │ ← Perfect match in question database
└────────────────────────┘
     ↓ (no match)
┌────────────────────────┐
│  2. Similarity Matching│ ← Semantic similarity > 0.7
└────────────────────────┘
     ↓ (no match)
┌────────────────────────┐
│  3. API Generation     │ ← Combined with table structure
└────────────────────────┘
     ↓ (failure)
┌────────────────────────┐
│  4. Direct Table Search│ ← Keyword matching
└────────────────────────┘
     ↓ (failure)
┌────────────────────────┐
│  5. Return Error       │
└────────────────────────┘
```

## Requirements

- Python 3.7+
- Dependencies:
  ```
  numpy
  pandas
  requests
  sentence-transformers
  scikit-learn
  openpyxl
  ```

## Installation

```bash
# Install dependencies
pip install numpy pandas requests sentence-transformers scikit-learn openpyxl
```

## File Structure

```
├── text2sqlv3.py       # Main program file
├── output.json         # JSON table data file (to be prepared)
├── structure.xlsx      # Excel structure file (to be prepared)
└── README.md           # This file
```

## Input Data Format

### JSON Table File (output.json)

```json
[
    {
        "name": "Zhang San",
        "age": 28,
        "mar_status": "Married",
        "country": "China",
        "salary": 15000
    },
    {
        "name": "Li Si",
        "age": 32,
        "mar_status": "Single",
        "country": "Hong Kong",
        "salary": 20000
    },
    {
        "name": "Wang Wu",
        "age": 25,
        "mar_status": "Married",
        "country": "China",
        "salary": 12000
    }
]
```

### Excel Structure File (structure.xlsx)

The Excel file should contain the following column structure (by position index):

| Column Index | Content Description | Example |
|--------------|---------------------|---------|
| Column 1 | Type Information | "Employee Information" |
| Column 2 | Chinese Meaning | "Job Level (TECME)" |
| Column 3 | Design Task Description | "Solutions Introduced in Recent 3 Years" |
| Column 4 | **Field Name** | "FPT_RJ_ZH_FUN_KL" |
| Column 5 | **Data Type** | "NUMBER(4,1)" |

**Example Excel Content:**

| A | B | C | D | E |
|---|---|---|---|---|
| Type Info | Chinese Meaning | Task Description | Field Name | Data Type |
| Employee | Job Level(TECME) | Level | FPT_RJ_ZH_FUN_KL | NUMBER(4,1) |
| Employee | Employee Name | Name | EMP_NAME | VARCHAR2(50) |
| Employee | Marital Status | Status | MAR_STATUS | VARCHAR2(10) |

## Usage

### 1. Configure API

Modify the API configuration in the `main()` function:

```python
custom_api_config = {
    "url": "your_api_url/v1/chat/completions",
    "headers": {
        "Host": "your_host",
        "Authorization": "your_token",
        "Content-Type": "application/json"
    },
    "model": "your_model_name",
    "temperature": 0.2,
    "top_p": 1.0,
    "stream": False,
    "timeout": 120
}
```

### 2. Set File Paths

```python
processor = JSONTableText2SQLProcessor(
    json_table_path='/path/to/your/output.json',
    excel_structure_path='/path/to/your/structure.xlsx',
    api_config=custom_api_config
)
```

### 3. Run the Program

```bash
python text2sqlv3.py
```

### 4. Interactive Querying

After starting the program, enter interactive mode:

```
=== Text to SQL Query System ===
Enter 'q' to exit
==============================

Please enter your question (enter q to exit): Married employees

Query: Married employees
Processing method: similar_question

Similar question found:
Matched question: Married employees
SQL: SELECT name FROM table_data WHERE mar_status = 'Married'
Similarity score: 0.9523
```

## Processing Methods

| Method | Description | Return Content |
|--------|-------------|----------------|
| `exact_question` | Perfect match with question database | SQL statement |
| `similar_question` | Semantically similar question found | SQL statement + similarity score |
| `api` | Dynamically generated by LLM | SQL statement |
| `table` | Direct retrieval from JSON table | Matching data records |
| `none` | Unable to process | Error message |

## Similarity Threshold

The system uses the `paraphrase-multilingual-MiniLM-L12-v2` model for semantic similarity calculation:

- Similarity Threshold: **0.7**
- Questions with similarity above the threshold are considered similar

## Dynamic Question Database Generation

The system automatically generates example questions based on Excel table structure:

- **VARCHAR2 Type Fields**: Generates `Employees with {Chinese description} = 'A'`
- **NUMBER Type Fields**: Generates `Employees with {Chinese description} > 10`

## Important Notes

1. **API Configuration**: Requires a working LLM API endpoint
2. **Excel Format**: The structure Excel must have field names and data types in the specified column positions
3. **JSON Format**: The JSON file must be a list containing dictionary objects
4. **Encoding**: Files must use UTF-8 encoding
5. **Network Requirements**: Must be able to access the configured API address

## Frequently Asked Questions

### Q: Error: Excel file not found?

A: Check if the `excel_structure_path` is correct. You can pass `None` if no structure file is needed.

### Q: API call timeout?

A: Increase the `timeout` parameter in `api_config`, or check your network connection.

### Q: Similarity matching is inaccurate?

A: You can:
- Adjust the `threshold` parameter (default is 0.7)
- Add more example questions in `_build_question_database()`
- Enrich the Chinese meaning descriptions in the Excel structure file

### Q: How to improve SQL generation accuracy?

A:
- Ensure the Excel structure file contains complete and accurate field mappings
- Use a more powerful LLM model
- Add more table structure descriptions in `_get_structure_section()`

## Version Information

- Project Name: Text2SQL - Natural Language to SQL
- Version: v3.0
- Last Updated: 2024


```
