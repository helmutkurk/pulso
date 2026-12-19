import type { ReactNode } from 'react'
import { IconChip } from './IconChip'
import type { IconName } from './Icon'
import type { Domain } from '../lib/domain'
import styles from './Card.module.css'

interface Props {
  title?: string
  eyebrow?: string
  actions?: ReactNode
  children: ReactNode
  className?: string
  span?: 1 | 2 | 3 | 4
  icon?: IconName
  /** Colour accent of the card. */
  domain?: Domain
}

/** Surface container; `span` is the number of grid columns on desktop. */
export function Card({ title, eyebrow, actions, children, className, span = 1, icon, domain }: Props) {
  return (
    <section className={`${styles.card} ${className ?? ''}`} data-span={span} data-domain={domain}>
      {(title || eyebrow || actions) && (
        <header className={styles.header}>
          <div className={styles.heading}>
            {icon && <IconChip icon={icon} domain={domain} />}
            <div>
              {eyebrow && <p className={styles.eyebrow}>{eyebrow}</p>}
              {title && <h3 className={styles.title}>{title}</h3>}
            </div>
          </div>
          {actions}
        </header>
      )}
      {children}
    </section>
  )
}
