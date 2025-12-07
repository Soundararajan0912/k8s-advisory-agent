{{- define "k8s-agent.name" -}}
{{ .Chart.Name }}
{{- end -}}

{{- define "k8s-agent.fullname" -}}
{{ .Release.Name }}-{{ .Chart.Name }}
{{- end -}}

{{- define "k8s-agent.chart" -}}
{{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}

{{- define "k8s-agent.serviceAccountName" -}}
{{- if .Values.serviceAccount.name }}
{{ .Values.serviceAccount.name }}
{{- else }}
{{ include "k8s-agent.fullname" . }}
{{- end }}
{{- end -}}
