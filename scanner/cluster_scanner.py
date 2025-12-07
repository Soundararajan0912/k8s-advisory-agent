from typing import Dict, Any, List
import json
import logging

try:
    from kubernetes import client, config
except ImportError:  # pragma: no cover
    client = None  # type: ignore
    config = None  # type: ignore

class ClusterScanner:
    def __init__(self, in_cluster: bool = True):
        self.in_cluster = in_cluster
        self._configured = False
        self.logger = logging.getLogger("cluster_scanner")

    def _load(self):
        if self._configured:
            return
        if config is None:
            return
        try:
            if self.in_cluster:
                config.load_incluster_config()
            else:
                config.load_kube_config()
            self._configured = True
        except Exception:  # pragma: no cover
            pass

    def scan(self) -> Dict[str, Any]:
        self._load()
        data: Dict[str, Any] = {
            'namespaces': [],
            'nodes': [],
            'pods': [],
            'deployments': [],
            'events': [],
            'warnings': [],
            'workload_count': 0,
            'pod_count': 0,
            'node_count': 0,
        }
        if client is None:
            data['data_gap'] = 'kubernetes client not installed'
            return data
        try:
            v1 = client.CoreV1Api()
            apps = client.AppsV1Api()
            ns_list = v1.list_namespace().items
            data['namespaces'] = [n.metadata.name for n in ns_list]
            nodes = v1.list_node().items
            data['nodes'] = [
                {
                    'name': nd.metadata.name,
                    'capacity': nd.status.capacity,
                    'conditions': [c.type for c in (nd.status.conditions or []) if c.status != 'True']
                } for nd in nodes
            ]
            pods = v1.list_pod_for_all_namespaces(limit=500).items
            data['pods'] = [
                {
                    'name': p.metadata.name,
                    'ns': p.metadata.namespace,
                    'phase': p.status.phase,
                    'restarts': sum(cs.restart_count for cs in (p.status.container_statuses or [])),
                } for p in pods
            ]
            data['pod_count'] = len(data['pods'])
            deps = apps.list_deployment_for_all_namespaces(limit=300).items
            data['deployments'] = [
                {
                    'name': d.metadata.name,
                    'ns': d.metadata.namespace,
                    'desired': d.spec.replicas,
                    'available': d.status.available_replicas,
                } for d in deps
            ]
            data['workload_count'] = len(data['deployments'])
            evs = v1.list_event_for_all_namespaces(limit=200).items
            for e in evs:
                rec = {
                    'ns': getattr(e.metadata, 'namespace', ''),
                    'type': getattr(e, 'type', ''),
                    'reason': getattr(e, 'reason', ''),
                    'note': getattr(e, 'message', '')[:160]
                }
                if rec['type'] == 'Warning':
                    data['warnings'].append(rec)
                else:
                    data['events'].append(rec)
            # Attempt metrics.k8s.io
            try:
                api_client = client.ApiClient()
                # Node metrics
                node_metrics_resp = api_client.call_api('/apis/metrics.k8s.io/v1beta1/nodes', 'GET', _preload_content=False)
                if node_metrics_resp[1] == 200:
                    import json as _json
                    nm = _json.loads(node_metrics_resp[0].data.decode('utf-8'))
                    data['node_metrics_present'] = True
                    data['node_metrics_sample'] = nm.get('items', [])[:5]
                # Pod metrics (sample)
                pod_metrics_resp = api_client.call_api('/apis/metrics.k8s.io/v1beta1/pods', 'GET', _preload_content=False)
                if pod_metrics_resp[1] == 200:
                    import json as _json
                    pm = _json.loads(pod_metrics_resp[0].data.decode('utf-8'))
                    data['pod_metrics_present'] = True
                    # Light sample to avoid huge payload
                    sample = []
                    for item in pm.get('items', [])[:20]:
                        sample.append({
                            'ns': item.get('metadata', {}).get('namespace'),
                            'pod': item.get('metadata', {}).get('name'),
                            'containers': [c.get('usage', {}) for c in item.get('containers', [])]
                        })
                    data['pod_metrics_sample'] = sample
            except Exception as mex:  # pragma: no cover
                data['metrics_error'] = str(mex)
        except Exception as ex:  # pragma: no cover
            data['data_gap'] = f'scan failure: {ex}'
        data['node_count'] = len(data['nodes'])
        return data

if __name__ == '__main__':
    s = ClusterScanner(in_cluster=False)
    print(json.dumps(s.scan(), indent=2))
