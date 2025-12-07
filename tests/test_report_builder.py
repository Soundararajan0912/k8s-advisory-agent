from analysis.report_builder import build_markdown

def test_markdown_empty():
    md = build_markdown({'cluster_report': {}}, {'namespaces': [], 'workload_count':0,'pod_count':0,'node_count':0}) if False else build_markdown({}, {'namespaces': [], 'workload_count':0,'pod_count':0,'node_count':0})
    assert '# Kubernetes Cluster Report' in md
    assert 'No data available' in md
