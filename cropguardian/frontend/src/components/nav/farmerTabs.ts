import { Bell, Camera, Clock, House, Menu, type LucideIcon } from 'lucide-react'

interface Tab {
  to: string
  end?: boolean
  icon: LucideIcon
  label: string
  /** The raised centre scan button. */
  primary?: boolean
}

/** হোম · ইতিহাস · (ছবি) · সতর্কতা · আরও: a floating pill bar; scan sits in the centre as a gold disc. */
export const FARMER_TABS: Tab[] = [
  { to: '/app', end: true, icon: House, label: 'nav.home' },
  { to: '/app/history', icon: Clock, label: 'nav.history' },
  { to: '/app/scan', icon: Camera, label: 'nav.scan', primary: true },
  { to: '/app/alerts', icon: Bell, label: 'nav.alerts' },
  { to: '/app/more', icon: Menu, label: 'nav.more' },
]
