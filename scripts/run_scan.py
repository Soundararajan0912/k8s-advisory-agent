import json
from scanner.cluster_scanner import ClusterScanner
from analysis.report_builder import build_markdown, save_report
from llm.azure_client import AzureOpenAIClient
from llm.topic_guard import guard_prompt
from prompts.prompts import SYSTEM_MONITOR_PROMPT, USER_REPORT_INSTRUCTIONS
from guardrails import Guard
import os
import logging
from config.logging_config import configure_logging

from pathlib import Path

def main():
    configure_logging()
    log = logging.getLogger("scan_script")
    log.info("offline_scan_start")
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
    log.info("offline_scan_complete", extra={'report': path})
    print(f"Report saved to {path}")

if __name__ == '__main__':
    main()
