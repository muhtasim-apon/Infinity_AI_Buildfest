import { AtmosphericGradient, BotanicalGrowth, LivingFieldContours } from './LivingEarth'
/** Botanical cover replacing the decorative cartoon/WebGL scene. */
export function HeroBackground({ className }: { scarecrow?: boolean; className?: string }) {
  return (
    <AtmosphericGradient className={className}>
      <LivingFieldContours />
      <BotanicalGrowth />
    </AtmosphericGradient>
  )
}
