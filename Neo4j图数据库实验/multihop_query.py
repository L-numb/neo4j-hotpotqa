"""
Neo4j 多跳查询演示 - HotpotQA 真实数据
演示 1-hop / 2-hop / 多跳路径 / 搜索 / 聚类 / 最短路径
"""
from neo4j import GraphDatabase

driver = GraphDatabase.driver("bolt://localhost:7687", auth=("neo4j", "neo4j12345"))

with driver.session() as s:
    print("=== 1. Database Overview ===")
    r = s.run("MATCH (n:Entity) RETURN count(n) AS cnt")
    print("  Entity nodes: " + str(r.single()["cnt"]))
    r = s.run("MATCH (n:Question) RETURN count(n) AS cnt")
    print("  Question nodes: " + str(r.single()["cnt"]))
    r = s.run("MATCH ()-[r]->() RETURN count(r) AS cnt")
    print("  Relationships: " + str(r.single()["cnt"]))

    print("\n=== 2. Sample Questions with Entities ===")
    r = s.run("MATCH (q:Question)-[r:ASKS_ABOUT]->(e:Entity) RETURN q.question, q.answer, q.type, collect(e.title) AS entities LIMIT 5")
    for row in r:
        print("  Q: " + row["q.question"][:80] + "...")
        print("  A: " + row["q.answer"] + " (type: " + row["q.type"] + ")")
        print("  Entities: " + ", ".join(row["entities"][:5]))
        print()

    print("=== 3. 1-hop: Co-occurring entities ===")
    r = s.run("MATCH (a:Entity)-[r:RELATION]->(b:Entity) RETURN a.title AS src, b.title AS tgt, r.type AS rel LIMIT 10")
    for row in r:
        print("  " + row["src"] + " --[" + row["rel"] + "]--> " + row["tgt"])

    print("\n=== 4. 2-hop Multi-hop Query ===")
    r = s.run("""
        MATCH (a:Entity)-[r1:RELATION]->(b:Entity)-[r2:RELATION]->(c:Entity)
        WHERE a.title <> c.title
        RETURN a.title AS src, b.title AS mid, c.title AS tgt
        LIMIT 10
    """)
    for row in r:
        print("  " + row["src"] + " -> " + row["mid"] + " -> " + row["tgt"])

    print("\n=== 5. Question -> Entity -> Entity (Multi-hop Reasoning) ===")
    r = s.run("""
        MATCH (q:Question)-[:ASKS_ABOUT]->(e1:Entity)-[r:RELATION]->(e2:Entity)
        RETURN q.question AS question, q.answer AS answer, e1.title AS entity1, e2.title AS entity2
        LIMIT 5
    """)
    for row in r:
        print("  Q: " + row["question"][:60] + "...")
        print("  A: " + row["answer"])
        print("  Path: Question -> " + row["entity1"] + " -> " + row["entity2"])
        print()

    print("=== 6. Search: Find entity by keyword ===")
    r = s.run("MATCH (e:Entity) WHERE e.title CONTAINS $kw OR e.first_sentence CONTAINS $kw RETURN e.title, e.first_sentence LIMIT 5", kw="magazine")
    for row in r:
        print("  " + row["e.title"])
        print("    " + row["e.first_sentence"][:100] + "...")

    print("\n=== 7. Clustering: Relationship type distribution ===")
    r = s.run("MATCH ()-[r]->() RETURN r.type AS type, count(*) AS cnt ORDER BY cnt DESC")
    for row in r:
        t = row["type"] or "ASKS_ABOUT"
        print("  " + t + ": " + str(row["cnt"]))

    print("\n=== 8. Question type distribution ===")
    r = s.run("MATCH (q:Question) RETURN q.type AS type, count(*) AS cnt ORDER BY cnt DESC")
    for row in r:
        print("  " + row["type"] + ": " + str(row["cnt"]))

    print("\n=== 9. Difficulty distribution ===")
    r = s.run("MATCH (q:Question) RETURN q.level AS level, count(*) AS cnt ORDER BY cnt DESC")
    for row in r:
        print("  " + row["level"] + ": " + str(row["cnt"]))

driver.close()
print("\nDone!")
