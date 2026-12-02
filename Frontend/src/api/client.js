const API_BASE = (import.meta.env.VITE_API_URL || '/api').replace(/\/+$/, '')

async function requestJson(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  })

  const data = await res.json().catch(() => null)
  if (!res.ok) {
    const message = data?.error || `Request failed with status ${res.status}`
    throw new Error(message)
  }
  return data
}

export function checkHealth() {
  return requestJson('/health', { method: 'GET' })
}

export function classifyStep(answers) {
  return requestJson('/classify', {
    method: 'POST',
    body: JSON.stringify({ answers }),
  })
}

export function submitQuery(question, classificationAnswers = null, category = null) {
  const payload = { question }
  if (category) {
    payload.category = category
  } else if (classificationAnswers && Object.keys(classificationAnswers).length > 0) {
    payload.classification_answers = classificationAnswers
  }
  return requestJson('/query', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function formatSourceChipLabel(source) {
  if (!source) return 'Source'
  const base = source.act_type || source.source_document || 'Source'
  if (source.section_number) {
    return `${base} · Sec. ${source.section_number}`
  }
  return base
}

export { API_BASE }
