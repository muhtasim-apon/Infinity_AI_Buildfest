import { LivingFieldContours } from './LivingEarth'
/** Stable reading background; no background video download. */
export function AppBackdrop() {
  return (
    <div className="earth-backdrop" aria-hidden="true">
      <LivingFieldContours />
    </div>
  )
}
