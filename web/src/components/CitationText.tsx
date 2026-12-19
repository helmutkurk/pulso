import type { MetricInfo } from '../api/types'

export function CitationText({ citation }: { citation: MetricInfo['citations'][number] }) {
  return <>{citation.authors} ({citation.year}). {citation.title}.{citation.doi && <> DOI: <code>{citation.doi}</code></>}</>
}
