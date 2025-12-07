from datetime import datetime
from typing import Dict, Any, List
import os

SECTIONS = [
    ('Application Errors', 'app_errors', ['component','issue','severity','recommendation']),
    ('Infrastructure Issues', 'infra_issues', ['component','issue','severity','recommendation']),
    ('Foreseeable Risks', 'foresee_issues', ['risk','impact','likelihood','mitigation']),
    ('Security Recommendations', 'security_recommendations', ['area','finding','recommendation']),
    ('Scaling Recommendations', 'scaling_recommendations', ['workload','current','suggestion','rationale']),
    ('Cost Optimizations', 'cost_optimizations', ['resource','issue','suggestion','savings_estimate']),
    ('Fix Plan', 'fix_plan', ['priority','action','owner','eta']),
]

def _markdown_table(title: str, items: List[Dict[str, Any]], headers: List[str]) -> str:
    if not items:
        return f"### {title}\nNo data available.\n\n"
    header_line = ' | '.join(h.title().replace('_',' ') for h in headers)
    sep_line = ' | '.join(['---'] * len(headers))
    rows = []
    for it in items:
        row = ' | '.join(str(it.get(h, '')) for h in headers)
        rows.append(row)
    table = f"### {title}\n{header_line}\n{sep_line}\n" + '\n'.join(rows) + '\n\n'
    return table

def build_markdown(report: Dict[str, Any], scan_meta: Dict[str, Any]) -> str:
    ts = datetime.utcnow().isoformat() + 'Z'
    lines = [f"# Kubernetes Cluster Report", '', f"Generated: {ts}", '']
    lines.append("## Summary")
    lines.append(f"Namespaces Scanned: {', '.join(scan_meta.get('namespaces', [])) or 'Unknown'}")
    lines.append(f"Workloads: {scan_meta.get('workload_count','?')}  Pods: {scan_meta.get('pod_count','?')}  Nodes: {scan_meta.get('node_count','?')}")
    lines.append("")
    for title, key, headers in SECTIONS:
        lines.append(_markdown_table(title, report.get(key, []), headers))
    data_gaps = report.get('data_gaps', '')
    if data_gaps:
        lines.append("## Data Gaps\n" + data_gaps + '\n')
    return '\n'.join(lines)

def save_report(markdown: str, reports_dir: str = 'reports') -> str:
    os.makedirs(reports_dir, exist_ok=True)
    fname = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ_report.md')
    path = os.path.join(reports_dir, fname)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(markdown)
    return path
