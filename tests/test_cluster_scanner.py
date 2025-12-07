from scanner.cluster_scanner import ClusterScanner

def test_scanner_runs_without_kube():
    scanner = ClusterScanner(in_cluster=False)
    data = scanner.scan()
    assert 'pod_count' in data
    assert 'node_count' in data
