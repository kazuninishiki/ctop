import requests, json

def walk_tree(node, results=None):
    if results is None:
        results = []
    if isinstance(node, dict):
        if 'Text' in node and 'Value' in node:
            results.append(node)
        for k, v in node.items():
            walk_tree(v, results)
    elif isinstance(node, list):
        for item in node:
            walk_tree(item, results)
    return results

r = requests.get('http://localhost:8085/data.json')
data = r.json()
all_nodes = walk_tree(data)
print(f'Total nodes: {len(all_nodes)}')
for n in all_nodes[:10]:
    print(n)
