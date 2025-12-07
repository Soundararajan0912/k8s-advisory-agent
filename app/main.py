from flask import Flask, jsonify
import json
from scanner.cluster_scanner import ClusterScanner
from analysis.report_builder import build_markdown, save_report
from llm.azure_client import AzureOpenAIClient
from llm.topic_guard import guard_prompt
from prompts.prompts import SYSTEM_MONITOR_PROMPT, USER_REPORT_INSTRUCTIONS
from guardrails import Guard
from pathlib import Path
import threading
import uuid
import os
import logging
from config.logging_config import configure_logging

configure_logging()
logger = logging.getLogger("app")
app = Flask(__name__)

latest_report_path = None
lock = threading.Lock()
jobs = {}

class ScanJob(threading.Thread):
    def __init__(self, job_id: str):
        super().__init__(daemon=True)
        self.job_id = job_id
        jobs[self.job_id] = {
            'status': 'pending',
            'report_file': None,
            'error': None
        }

    def run(self):
        try:
            jobs[self.job_id]['status'] = 'running'
            scanner = ClusterScanner()
            raw = scanner.scan()
            raw_text = json.dumps(raw, indent=2)
            system_prompt = SYSTEM_MONITOR_PROMPT
            user_instructions = USER_REPORT_INSTRUCTIONS
            guard = Guard.from_rail(Path('prompts') / 'report_schema.rail')
            client = AzureOpenAIClient()
            prompt = f"System:\n{system_prompt}\nInstructions:\n{user_instructions}\nRaw Data:\n{raw_text}"
            guard_prompt(prompt)
            result = guard.parse(
                llm_api=lambda msg, **kwargs: client.chat([
                    {'role': 'system', 'content': system_prompt},
                    {'role': 'user', 'content': msg}
                ], temperature=0.1, max_tokens=1800),
                raw_data=raw_text,
                system_prompt=system_prompt,
                user_instructions=user_instructions
            )
            md = build_markdown(result['cluster_report'], {
                'namespaces': raw.get('namespaces', []),
                'workload_count': raw.get('workload_count'),
                'pod_count': raw.get('pod_count'),
                'node_count': raw.get('node_count')
            })
            path = save_report(md)
            with lock:
                global latest_report_path
                latest_report_path = path
            jobs[self.job_id]['status'] = 'completed'
            jobs[self.job_id]['report_file'] = path
        except Exception as e:  # pragma: no cover
            jobs[self.job_id]['status'] = 'failed'
            jobs[self.job_id]['error'] = str(e)

@app.route('/scan/async', methods=['POST'])
def async_scan():
    job_id = uuid.uuid4().hex
    ScanJob(job_id).start()
    return jsonify(job_id=job_id, status='queued'), 202

@app.route('/scan/status/<job_id>')
def scan_status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify(error='job not found'), 404
    return jsonify(job_id=job_id, **job), 200

@app.route('/scan/result/<job_id>')
def scan_result(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify(error='job not found'), 404
    if job['status'] != 'completed':
        return jsonify(error='job not completed', status=job['status']), 409
    path = job['report_file']
    if not path or not os.path.isfile(path):
        return jsonify(error='report missing'), 500
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    return app.response_class(content, mimetype='text/markdown')

@app.route('/healthz')
def healthz():
    return jsonify(status='ok', message='Service healthy'), 200

@app.route('/')
def root():
    return jsonify(message='K8s Monitoring Agent'), 200

@app.route('/scan', methods=['POST'])
def scan():
    global latest_report_path
    logger.info("scan_request_start")
    scanner = ClusterScanner()
    raw = scanner.scan()
    raw_text = json.dumps(raw, indent=2)
    system_prompt = SYSTEM_MONITOR_PROMPT
    user_instructions = USER_REPORT_INSTRUCTIONS
    guard = Guard.from_rail(Path('prompts') / 'report_schema.rail')
    client = AzureOpenAIClient()
    prompt = f"System:\n{system_prompt}\nInstructions:\n{user_instructions}\nRaw Data:\n{raw_text}"
    guard_prompt(prompt)
    result = guard.parse(
        llm_api=lambda msg, **kwargs: client.chat([
            {'role': 'system', 'content': system_prompt},
            {'role': 'user', 'content': msg}
        ], temperature=0.1, max_tokens=1800),
        raw_data=raw_text,
        system_prompt=system_prompt,
        user_instructions=user_instructions
    )
    md = build_markdown(result['cluster_report'], {
        'namespaces': raw.get('namespaces', []),
        'workload_count': raw.get('workload_count'),
        'pod_count': raw.get('pod_count'),
        'node_count': raw.get('node_count')
    })
    path = save_report(md)
    logger.info("scan_request_complete", extra={'report': path})
    with lock:
        latest_report_path = path
    return jsonify(status='ok', report_file=os.path.basename(path)), 200

@app.route('/report/latest')
def latest_report():
    if not latest_report_path or not os.path.isfile(latest_report_path):
        return jsonify(error='No report available'), 404
    with open(latest_report_path, 'r', encoding='utf-8') as f:
        content = f.read()
    return app.response_class(content, mimetype='text/markdown')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)
