import { Icon, type IconName } from './Icon'
import type { Domain } from '../lib/domain'

/** Icon on a soft tile in its domain colour; decorative, the text beside it carries the meaning. */
export function IconChip({ icon, domain = 'neutral', size = 18 }: { icon: IconName; domain?: Domain; size?: number }) {
  return (
    <span className="icon-chip" data-domain={domain}>
      <Icon name={icon} size={size} />
    </span>
  )
}
