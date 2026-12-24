import styles from './MarksNotice.module.css'

/** The chart still draws when the logged events cannot be read; say so and offer another try. */
export function MarksNotice({ failed, retry }: { failed: boolean; retry: () => void }) {
  if (!failed) return null
  return (
    <p role="alert" className={styles.notice}>
      Logged events could not be loaded for this chart. <button type="button" onClick={retry}>Retry</button>
    </p>
  )
}
