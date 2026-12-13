import type { ArmPose, SignPose } from '../armPlayback'
import type { Object3D } from 'three'
import { arm, createDemoClip, one, rest } from './shared'
import { G_HAND } from './shapes'

/**
 * ဂရမ် / gram. Beside the face, the index is above the thumb with a visible
 * gap. Both point toward the face. This pose also ends ကီလိုဂရမ်.
 */
export const GRAM_DURATION = 2.2

/** Palm out, fingers pointing toward the face: index on top, thumb underneath. */
export const GRAM_POSE: ArmPose = arm([-.92, 4.15, .6], [1, .22, 0], [0, 0, 1], G_HAND, [-1.55, 3.3, .2])

const gram: SignPose[] = [
  rest(0), rest(.15),
  one(.65, GRAM_POSE),
  one(1.5, GRAM_POSE),
  rest(GRAM_DURATION),
]

export function createGramAnimation(model: Object3D) {
  return createDemoClip(model, gram, GRAM_DURATION, [], 0, 'left')
}
