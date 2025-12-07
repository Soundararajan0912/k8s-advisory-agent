ALLOWED_TOPICS = [
    'kubernetes','k8s','cluster','deployment','pod','node','ingress','service','configmap','secret','rbac',
    'security','scaling','performance','cost','resource','quota','autoscale','hpa','opa','policy','cicd'
]

BLOCK_MESSAGE = 'Request blocked: topic outside allowed Kubernetes/DevOps scope.'

def is_allowed(prompt: str) -> bool:
    lower = prompt.lower()
    return any(t in lower for t in ALLOWED_TOPICS)

def guard_prompt(prompt: str) -> str:
    if not is_allowed(prompt):
        raise ValueError(BLOCK_MESSAGE)
    return prompt
