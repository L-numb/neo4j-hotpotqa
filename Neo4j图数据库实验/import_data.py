"""
HotpotQA 真实数据 -> Neo4j 知识图谱导入
数据来源: https://huggingface.co/datasets/hotpotqa/hotpot_qa
"""
import json
import os
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

from datasets import load_dataset
from neo4j import GraphDatabase

NEO4J_URI = "bolt://localhost:7687"
NEO4J_USER = "neo4j"
NEO4J_PASS = "neo4j12345"

print("=" * 60)
print("HotpotQA Real Data -> Neo4j Knowledge Graph Import")
print("=" * 60)

# Step 1: Download from Hugging Face
print("\n[1/4] Downloading HotpotQA from Hugging Face...")
print("  Source: https://huggingface.co/datasets/hotpotqa/hotpot_qa")
print("  Config: fullwiki, Split: train, Samples: 500")

ds = load_dataset("hotpotqa/hotpot_qa", "fullwiki", split="train", streaming=True)
samples = []
for i, item in enumerate(ds):
    if i >= 500:
        break
    samples.append(item)
print(f"  Downloaded {len(samples)} QA samples")

# Step 2: Extract entities and relationships
print("\n[2/4] Extracting entities and relationships...")
entities = {}
relations = []
questions = []

for item in samples:
    qid = item["id"]
    question = item["question"]
    answer = item["answer"]
    q_type = item["type"]
    level = item["level"]

    context_titles = item["context"]["title"]
    context_sentences = item["context"]["sentences"]
    supporting_titles = item["supporting_facts"]["title"]
    supporting_sent_ids = item["supporting_facts"]["sent_id"]

    # Register all context entities
    for title, sentences in zip(context_titles, context_sentences):
        if title not in entities:
            first_sent = sentences[0] if sentences else ""
            entities[title] = {
                "title": title,
                "type": "WikipediaArticle",
                "first_sentence": first_sent[:200]
            }

    # Create co-occurrence relationships between supporting entities
    for i in range(len(supporting_titles)):
        for j in range(i + 1, len(supporting_titles)):
            src = supporting_titles[i]
            tgt = supporting_titles[j]
            if src != tgt:
                relations.append({
                    "source": src,
                    "target": tgt,
                    "type": "co_occurs_in_answer",
                    "question_id": qid
                })

    # Save question info
    questions.append({
        "id": qid,
        "question": question,
        "answer": answer,
        "type": q_type,
        "level": level,
        "entities": list(set(supporting_titles))
    })

print(f"  Extracted {len(entities)} unique entities (Wikipedia articles)")
print(f"  Extracted {len(relations)} co-occurrence relationships")
print(f"  Extracted {len(questions)} questions")

# Step 3: Import to Neo4j
print("\n[3/4] Importing to Neo4j...")
driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASS))

def clear_db(tx):
    tx.run("MATCH (n) DETACH DELETE n")

def create_entities(tx, entity_list):
    for title, info in entity_list.items():
        tx.run("""
            MERGE (n:Entity {title: $title})
            SET n.type = $type, n.first_sentence = $sentence
        """, title=info["title"], type=info["type"], sentence=info["first_sentence"])

def create_relations(tx, rel_list):
    for rel in rel_list:
        tx.run("""
            MATCH (a:Entity {title: $src})
            MATCH (b:Entity {title: $tgt})
            MERGE (a)-[r:RELATION {type: $rel_type, question_id: $qid}]->(b)
        """, src=rel["source"], tgt=rel["target"], rel_type=rel["type"], qid=rel["question_id"])

def create_questions(tx, q_list):
    for q in q_list:
        tx.run("""
            MERGE (n:Question {id: $id})
            SET n.question = $question, n.answer = $answer, n.type = $type, n.level = $level
        """, id=q["id"], question=q["question"], answer=q["answer"], type=q["type"], level=q["level"])
        for title in q["entities"]:
            tx.run("""
                MATCH (q:Question {id: $qid})
                MATCH (e:Entity {title: $title})
                MERGE (q)-[r:ASKS_ABOUT]->(e)
            """, qid=q["id"], title=title)

with driver.session() as session:
    session.execute_write(clear_db)
    print("  Database cleared")
    session.execute_write(create_entities, entities)
    print(f"  Created {len(entities)} entity nodes")
    session.execute_write(create_relations, relations)
    print(f"  Created {len(relations)} relationship edges")
    session.execute_write(create_questions, questions)
    print(f"  Created {len(questions)} question nodes")

    result = session.run("MATCH (n) RETURN count(n) AS cnt")
    total_nodes = result.single()["cnt"]
    result = session.run("MATCH ()-[r]->() RETURN count(r) AS cnt")
    total_rels = result.single()["cnt"]

driver.close()

print(f"\n[4/4] Import complete!")
print(f"  Total nodes: {total_nodes}")
print(f"  Total relationships: {total_rels}")
print("=" * 60)
