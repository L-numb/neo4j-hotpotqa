"""
Flask Backend for Neo4j Multi-hop Query Explorer
Connects to Neo4j and provides REST API for the Web frontend
"""
from flask import Flask, jsonify, request, send_file
from neo4j import GraphDatabase
import os

app = Flask(__name__)

NEO4J_URI = "bolt://localhost:7687"
NEO4J_USER = "neo4j"
NEO4J_PASS = "neo4j12345"

driver = None

def get_driver():
    global driver
    if driver is None:
        driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASS))
    return driver

def neo4j_query(cypher, params=None):
    d = get_driver()
    with d.session() as session:
        result = session.run(cypher, params or {})
        return [dict(record.items()) for record in result]


@app.route("/")
def index():
    return send_file("index.html")


@app.route("/api/stats")
def stats():
    """Database overview: node and relationship counts"""
    d = get_driver()
    with d.session() as s:
        entities = s.run("MATCH (n:Entity) RETURN count(n) AS cnt").single()["cnt"]
        questions = s.run("MATCH (n:Question) RETURN count(n) AS cnt").single()["cnt"]
        rels = s.run("MATCH ()-[r]->() RETURN count(r) AS cnt").single()["cnt"]
        type_dist = {}
        for row in s.run("MATCH (q:Question) RETURN q.type AS type, count(*) AS cnt"):
            type_dist[row["type"]] = row["cnt"]
        level_dist = {}
        for row in s.run("MATCH (q:Question) RETURN q.level AS level, count(*) AS cnt"):
            level_dist[row["level"]] = row["cnt"]
    return jsonify({
        "entities": entities,
        "questions": questions,
        "relationships": rels,
        "type_distribution": type_dist,
        "level_distribution": level_dist
    })


@app.route("/api/search")
def search():
    """Search entities and questions by keyword"""
    keyword = request.args.get("q", "")
    d = get_driver()
    with d.session() as s:
        entities = []
        for row in s.run(
            "MATCH (e:Entity) WHERE e.title CONTAINS $kw RETURN e.title AS title, e.first_sentence AS desc, e.type AS type LIMIT 50",
            kw=keyword
        ):
            entities.append(dict(row.items()))
        questions = []
        for row in s.run(
            "MATCH (q:Question) WHERE q.question CONTAINS $kw OR q.answer CONTAINS $kw RETURN q.id AS id, q.question AS question, q.answer AS answer, q.type AS type, q.level AS level LIMIT 20",
            kw=keyword
        ):
            questions.append(dict(row.items()))
    return jsonify({"entities": entities, "questions": questions})


@app.route("/api/entity/<path:title>")
def entity_detail(title):
    """Get entity details and its relationships"""
    d = get_driver()
    with d.session() as s:
        node = s.run(
            "MATCH (e:Entity {title: $title}) RETURN e.title AS title, e.first_sentence AS desc, e.type AS type",
            title=title
        ).single()
        if node:
            node = dict(node.items())

        rels = []
        for row in s.run(
            "MATCH (e:Entity {title: $title})-[r]-(other) RETURN other.title AS other_title, other.type AS other_type, type(r) AS rel_type LIMIT 30",
            title=title
        ):
            rels.append(dict(row.items()))

        questions = []
        for row in s.run(
            "MATCH (q:Question)-[:ASKS_ABOUT]->(e:Entity {title: $title}) RETURN q.id AS id, q.question AS question, q.answer AS answer, q.type AS type LIMIT 10",
            title=title
        ):
            questions.append(dict(row.items()))

    return jsonify({"node": node, "relationships": rels, "questions": questions})


@app.route("/api/multihop")
def multihop():
    """Multi-hop query from a keyword with variable depth"""
    keyword = request.args.get("q", "")
    hops = int(request.args.get("hops", "2"))
    hops = min(max(hops, 1), 3)  # Limit to 1-3 hops
    d = get_driver()
    with d.session() as s:
        paths = []
        # Use variable length path query
        for row in s.run("""
            MATCH path = (a:Entity)-[:RELATION*1..""" + str(hops) + """]->(b:Entity)
            WHERE a.title CONTAINS $kw AND a <> b
            WITH path, nodes(path) AS ns, relationships(path) AS rs
            RETURN [n IN ns | n.title] AS node_titles,
                   [r IN rs | type(r)] AS rel_types
            LIMIT 20
        """, kw=keyword):
            paths.append({
                "nodes": row["node_titles"],
                "relationships": row["rel_types"]
            })

        start_entities = []
        for row in s.run(
            "MATCH (e:Entity) WHERE e.title CONTAINS $kw RETURN e.title AS title LIMIT 10",
            kw=keyword
        ):
            start_entities.append(row["title"])

    return jsonify({"paths": paths, "start_entities": start_entities, "hops": hops})


@app.route("/api/questions")
def questions():
    """Get questions with optional type filter"""
    q_type = request.args.get("type", "")
    limit = int(request.args.get("limit", 30))
    d = get_driver()
    with d.session() as s:
        if q_type:
            result = s.run(
                "MATCH (q:Question {type: $type}) RETURN q.id AS id, q.question AS question, q.answer AS answer, q.type AS type, q.level AS level LIMIT $limit",
                type=q_type, limit=limit
            )
        else:
            result = s.run(
                "MATCH (q:Question) RETURN q.id AS id, q.question AS question, q.answer AS answer, q.type AS type, q.level AS level ORDER BY rand() LIMIT $limit",
                limit=limit
            )
        questions = [dict(row.items()) for row in result]
    return jsonify({"questions": questions})


@app.route("/api/graph")
def graph_data():
    """Get graph data for visualization (nodes and edges)"""
    limit = int(request.args.get("limit", 100))
    d = get_driver()
    with d.session() as s:
        entities = []
        for row in s.run(
            "MATCH (e:Entity) RETURN e.title AS title, e.type AS type LIMIT $limit",
            limit=limit
        ):
            entities.append({"id": "e_" + row["title"], "label": row["title"], "type": "entity"})

        questions = []
        for row in s.run(
            "MATCH (q:Question) RETURN q.id AS id, q.question AS question, q.type AS type LIMIT 50"
        ):
            questions.append({"id": "q_" + row["id"], "label": row["question"][:40] + "...", "type": "question"})

        edges = []
        for row in s.run(
            "MATCH (a:Entity)-[r:RELATION]->(b:Entity) RETURN a.title AS from, b.title AS to, r.type AS rel LIMIT 80"
        ):
            edges.append({"from": "e_" + row["from"], "to": "e_" + row["to"], "label": row["rel"]})

        ask_edges = []
        for row in s.run(
            "MATCH (q:Question)-[r:ASKS_ABOUT]->(e:Entity) RETURN q.id AS qid, e.title AS etitle LIMIT 100"
        ):
            ask_edges.append({"from": "q_" + row["qid"], "to": "e_" + row["etitle"], "label": "ASKS_ABOUT"})

    return jsonify({
        "nodes": entities + questions,
        "edges": edges + ask_edges
    })


def louvain_community_detection(nodes, edges):
    """
    Pure Python Louvain community detection algorithm.
    Based on modularity optimization: iteratively move nodes to the community
    that maximizes modularity gain, then aggregate communities into super-nodes.
    
    Reference: Blondel, V.D., et al. "Fast unfolding of communities in large networks."
    Journal of Statistical Mechanics: Theory and Experiment, 2008.
    """
    import random
    random.seed(42)
    
    # Build adjacency list
    adj = {}
    for n in nodes:
        adj[n] = set()
    for u, v in edges:
        if u in adj:
            adj[u].add(v)
        if v in adj:
            adj[v].add(u)
    
    # Initialize: each node in its own community
    community = {n: i for i, n in enumerate(nodes)}
    
    # Calculate total edge weight (each edge counted once)
    m = len(edges)
    if m == 0:
        return community, 0.0
    
    # Calculate degree (sum of weights)
    degree = {n: len(adj[n]) for n in nodes}
    
    # Phase 1: Local moving
    improved = True
    max_iterations = 50
    iteration = 0
    while improved and iteration < max_iterations:
        improved = False
        iteration += 1
        for node in random.sample(list(nodes), len(nodes)):
            current_comm = community[node]
            neighbors = adj[node]
            if not neighbors:
                continue
            
            # Calculate modularity gain for moving to each neighbor's community
            best_comm = current_comm
            best_gain = 0.0
            
            # Sum of weights from node to nodes in community c
            def sigma_in(c):
                return sum(1 for nb in neighbors if community[nb] == c)
            
            # Sum of degrees of nodes in community c
            def sigma_tot(c):
                return sum(degree[n] for n in nodes if community[n] == c)
            
            for nb in neighbors:
                target_comm = community[nb]
                if target_comm == current_comm:
                    continue
                
                # Modularity gain: ΔQ = [k_i_in(C) - k_i * Σ_tot(C) / (2m)]
                ki_in = sigma_in(target_comm)
                ki = degree[node]
                st = sigma_tot(target_comm)
                
                gain = (ki_in - ki * st / (2 * m)) / (2 * m)
                
                if gain > best_gain:
                    best_gain = gain
                    best_comm = target_comm
            
            if best_comm != current_comm:
                community[node] = best_comm
                improved = True
    
    # Calculate final modularity
    q = 0.0
    for u, v in edges:
        if community[u] == community[v]:
            q += 1.0 / (2 * m) - degree[u] * degree[v] / (4 * m * m)
    
    return community, round(q, 4)


@app.route("/api/community")
def community_detection():
    """
    Louvain community detection on entity co-occurrence network.
    
    Algorithm: Louvain method (Blondel et al., 2008)
    - Phase 1: Iteratively move each node to the community that maximizes
      modularity gain ΔQ = [k_i_in(C) - k_i * Σ_tot(C) / (2m)]
    - Phase 2: Aggregate communities into super-nodes (simplified here)
    
    The modularity Q measures the density of links inside communities vs.
    random expectation: Q = Σ [e_ii - a_i^2], where e_ii is fraction of
    edges within community i, and a_i is fraction of edges incident to i.
    """
    d = get_driver()
    with d.session() as s:
        # Step 1: Extract all entity co-occurrence edges from Neo4j
        entity_nodes = set()
        entity_edges = []
        for row in s.run("""
            MATCH (e1:Entity)-[:RELATION]->(e2:Entity)
            RETURN e1.title AS src, e2.title AS tgt
            LIMIT 500
        """):
            entity_nodes.add(row["src"])
            entity_nodes.add(row["tgt"])
            entity_edges.append((row["src"], row["tgt"]))
        
        node_list = list(entity_nodes)
        
        # Step 2: Run Louvain algorithm
        community_map, modularity = louvain_community_detection(node_list, entity_edges)
        
        # Step 3: Build response with community assignments
        communities = []
        comm_stats = {}
        for node in node_list:
            comm_id = community_map[node]
            neighbors = []
            for u, v in entity_edges:
                if u == node:
                    neighbors.append(v)
                elif v == node:
                    neighbors.append(u)
            communities.append({
                "entity": node,
                "neighbors": neighbors[:5],  # Limit neighbors for response size
                "community": comm_id
            })
            comm_stats[comm_id] = comm_stats.get(comm_id, 0) + 1
        
        # Remap community IDs to consecutive integers
        unique_comms = sorted(set(community_map.values()))
        remap = {old: new for new, old in enumerate(unique_comms)}
        for c in communities:
            c["community"] = remap[c["community"]]
        comm_stats = {str(remap[int(k)]): v for k, v in comm_stats.items()}
    
    return jsonify({
        "communities": communities,
        "stats": comm_stats,
        "algorithm": "Louvain (Blondel et al., 2008)",
        "modularity": modularity,
        "num_communities": len(unique_comms),
        "num_nodes": len(node_list),
        "num_edges": len(entity_edges)
    })


if __name__ == "__main__":
    print("=" * 50)
    print("Flask Backend for Neo4j Multi-hop Query Explorer")
    print("=" * 50)
    print("Connecting to Neo4j at", NEO4J_URI)
    d = get_driver()
    with d.session() as s:
        cnt = s.run("MATCH (n) RETURN count(n) AS cnt").single()["cnt"]
        print(f"Database connected: {cnt} nodes")
    print("Starting Flask server on http://localhost:5000")
    print("Open http://localhost:5000 in browser")
    print("=" * 50)
    app.run(host="0.0.0.0", port=5000, debug=False)
