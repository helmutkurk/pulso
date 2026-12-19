import type { ReactNode } from 'react'
import styles from './Card.module.css'

interface Props {
  title?: string
  eyebrow?: string
  actions?: ReactNode
  children: ReactNode
  className?: string
  span?: 1 | 2 | 3 | 4
  as?: 'section' | 'div' | 'article'
}

/** Surface container; `span` is the number of grid columns on desktop. */
export function Card({ title, eyebrow, actions, children, className, span = 1, as: Tag = 'section' }: Props) {
  return (
    <Tag className={`${styles.card} ${className ?? ''}`} data-span={span}>
      {(title || eyebrow || actions) && (
        <header className={styles.header}>
          <div>
            {eyebrow && <p className={styles.eyebrow}>{eyebrow}</p>}
            {title && <h3 className={styles.title}>{title}</h3>}
          </div>
          {actions}
        </header>
      )}
      {children}
    </Tag>
  )
}
