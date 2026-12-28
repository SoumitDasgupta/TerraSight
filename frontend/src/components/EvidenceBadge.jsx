import {
  CheckCircle2,
  Clock,
  Database,
  HelpCircle,
  Sparkles,
  User,
} from 'lucide-react'

const BADGE_META = {
  live: {
    label: 'Live',
    icon: CheckCircle2,
    className: 'ev-badge--live',
    title: 'Retrieved live from an external or local authoritative service',
  },
  cached: {
    label: 'Cached',
    icon: Clock,
    className: 'ev-badge--cached',
    title: 'Served from responsible local cache within provider TTL',
  },
  user_entered: {
    label: 'User-entered',
    icon: User,
    className: 'ev-badge--user',
    title: 'Provided directly by the user; verify independently',
  },
  demo: {
    label: 'Demo',
    icon: Sparkles,
    className: 'ev-badge--demo',
    title: 'Clearly labeled sample/demo data for exploration',
  },
  modeled: {
    label: 'Modeled',
    icon: Database,
    className: 'ev-badge--modeled',
    title: 'Computed screening estimate; not a parcel-level certification',
  },
  unavailable: {
    label: 'Unavailable',
    icon: HelpCircle,
    className: 'ev-badge--unavailable',
    title: 'Data unavailable; never scored as positive or low-risk',
  },
}

export default function EvidenceBadge({ status = 'unavailable', labelOverride = null, compact = false }) {
  const meta = BADGE_META[status] || BADGE_META.unavailable
  const Icon = meta.icon
  const text = labelOverride || meta.label
  return (
    <span
      className={`ev-badge ${meta.className} ${compact ? 'ev-badge--compact' : ''}`}
      title={meta.title}
    >
      <Icon size={compact ? 10 : 11} aria-hidden="true" />
      <span>{text}</span>
    </span>
  )
}
