# Neo4j 图数据库实验 - HotpotQA 知识图谱

[![Python](https://img.shields.io/badge/Python-3.11-blue)](https://www.python.org/)
[![Neo4j](https://img.shields.io/badge/Neo4j-5.26-orange)](https://neo4j.com/)
[![Flask](https://img.shields.io/badge/Flask-3.0-green)](https://flask.palletsprojects.com/)

基于 HotpotQA 数据集构建的知识图谱系统，支持多跳查询、Web 可视化和社区检测。

## 项目结构

```
.
├── app.py                 # Flask 后端服务
├── index.html             # Web 可视化界面
├── import_data.py         # 数据导入脚本
├── multihop_query.py      # Python 多跳查询
├── hotpotqa_samples.json  # 数据集样本
└── README.md              # 项目说明
```

## 功能特性

- **数据导入**：从 Hugging Face 下载 HotpotQA 数据集，导入 Neo4j
- **多跳查询**：支持 1-3 跳深度查询，查找实体间的多跳路径
- **Web 可视化**：基于 vis.js 的交互式知识图谱展示
- **社区检测**：实现 Louvain 算法进行图社区聚类
- **REST API**：Flask 提供完整的 API 接口

## 数据规模

| 数据项 | 数量 |
|--------|------|
| 实体节点 | 4,925 |
| 问题节点 | 500 |
| 共现关系 | 740 |
| 引用关系 | 1,000 |
| **总关系数** | **1,500** |

## 快速开始

### 1. 安装依赖

```bash
pip install neo4j flask datasets
```

### 2. 启动 Neo4j

```bash
# 进入 Neo4j 安装目录
./bin/neo4j console
```

默认账号：`neo4j` / `neo4j12345`

### 3. 导入数据

```bash
python import_data.py
```

### 4. 启动 Web 服务

```bash
python app.py
```

访问 http://localhost:5000

## API 接口

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/graph` | GET | 获取图数据（支持 `?limit=N`） |
| `/api/search` | GET | 搜索实体或问题 |
| `/api/multihop` | GET | 多跳查询（支持 `?hops=1/2/3`） |
| `/api/community` | GET | Louvain 社区检测 |

## 技术栈

- **图数据库**：Neo4j 5.26
- **后端**：Flask + Python 3.11
- **前端**：vis.js + 原生 JavaScript
- **算法**：Louvain 社区检测（纯 Python 实现）

## 实验报告

详见 [Neo4j图数据库实验报告.docx](./Neo4j图数据库实验报告.docx)

## 作者

- 姓名：冯达旭
- 班级：数据2302班
- 学号：2023040005
