"""Add the PR 8 finding to the pinned review, using the graph and guide's own identifiers."""
import json
from pathlib import Path
import sys

review = Path(sys.argv[1])
head = '0efa917c240d0efec9f3f3299252d671ea408466'
metadata = json.loads((review / 'metadata.json').read_text())
assert metadata['pr_number'] == '8' and metadata['head_sha'] == head
assert metadata['base_artifact_id'] == '16306024005'

path = review / 'closed/architecture.json'
architecture = json.loads(path.read_text())
assert (architecture['repo'], architecture['pr'], architecture['headSha'], architecture['schema']) == ('CodeBoarding/eShop', 8, head, 2)
graph = json.loads((review / 'analysis.json').read_text())
guide = json.loads((review / 'review_guide.json').read_text())
assert guide['headSha'] == head
catalog = 'src/Catalog.API/Apis/CatalogApi.cs'
basket = 'src/Basket.API/Grpc/BasketService.cs'
client = 'src/Basket.API/Services/CatalogClient.cs'
edges = [['3.2', '7.4'], ['7.3', '3.2']]
pairs = {(row['src_id'], row['dst_id']) for row in graph['components_relations']}
assert all(tuple(edge) in pairs for edge in edges)

def call_ends(call_id, file, line):
    call = guide['calls'][call_id]
    ends = [guide['functions'][call[end]] for end in ('caller', 'callee')]
    assert ends[0]['file'] == file and call['line'] == line
    assert any(step['handoff_call'] == call_id for journey in guide['journeys'] for step in journey['steps'])
    return [f"{fn['file']}|{fn['name']}" for fn in ends]

preview = call_ends('K2746', catalog, 263)
validate = call_ends('K2255', basket, 69)
hunks = [f'{catalog}#3', f'{basket}#2', f'{client}#1']
assert set(hunks) <= {hunk for journey in guide['journeys'] for hunk in journey['changes']}

finding = {
    'id': 'curated-pr8-basket-catalog-coupling',
    'source': 'model',
    'kind': 'Two-way service dependency',
    'riskKind': 'Slows future work',
    'severity': 'medium',
    'title': 'Catalog and Basket now depend on each other',
    'impact': 'Changing Basket’s preview model can force a Catalog rebuild. In the other direction, a Catalog outage prevents customers from saving a non-empty basket.',
    'fact': 'Catalog calls BasketPreview.Create in-process through a project reference to Basket.API. Basket calls the Catalog HTTP API to validate product IDs before saving.',
    'fix': 'Move the preview calculation and its inputs into a library both services can reference, or let Basket own the preview endpoint.',
    'questions': ['new_coupling', 'availability_coupling'],
    'shown': True,
    'related': [],
    'lines': [{'file': file, 'side': 'RIGHT', 'line': line} for file, line in [(catalog, 263), (basket, 69), (client, 10)]],
    'anchors': {
        'code': {'file': catalog, 'line': 263},
        'map': {'components': ['3.2', '7.4', '7.3'], 'expand': ['3', '7'], 'edges': edges},
        'flow': {'call': preview, 'calls': ['>'.join(preview), '>'.join(validate)], 'boxes': ['3.2', '7.3']},
        'hunks': hunks,
    },
}
findings = architecture['data']['findings']
assert not any(row['id'] == finding['id'] for row in findings)
findings.append(finding)
architecture['reason'] += ' The Basket and Catalog dependency warning was curated for this review.'
architecture['curation'] = {'finding': finding['id'], 'originalArtifactId': '16307073511'}
path.write_text(json.dumps(architecture, indent=2, ensure_ascii=False) + '\n')
