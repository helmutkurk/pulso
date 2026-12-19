/** Autonomic load while still (science §11.3): shared wording and level mapping. */

export const STRESS_NOTE =
  'Pulso convention (PC): heart rate above last night\u2019s resting HR and HRV below your 7-night baseline, ' +
  'only in still, waking 5-minute windows. Not a commercial stress score and not a diagnosis.'

/** Level label of a 0-100 daily value, same quarters as the window levels. */
export function levelOfPoints(points: number): number {
  const score = points / 100
  return score < 0.25 ? 0 : score < 0.5 ? 1 : score < 0.75 ? 2 : 3
}
