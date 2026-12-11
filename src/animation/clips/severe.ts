import type { Object3D } from 'three'
import type { SignPose } from '../armPlayback'
import type { HandShape } from '../handArticulation'
import { arm, createDemoClip, one, rest } from './shared'
import { V_HAND } from './shapes'

/**
 * အပြင်းအထန် / severe. The signing hand flicks up from the chest.
 * In the PMT takes the raised hand bends the middle finger toward the thumb
 * while keeping the index, ring and little fingers extended.
 */
export const SEVERE_DURATION = 2.6

const RAISED_HAND: HandShape = {
  curl: {
    thumb: [.6, .23, .06],
    index: [.18, .16, .09],
    middle: [.38, 1.48, .9],
    ring: [.2, .08, .09],
    pinky: [.14, .12, .14],
  },
  spread: { thumb: -.6, index: .16, ring: -.22, pinky: -.23 },
  thumbOpposition: .24,
}

/** Across the chest, fingers pointing to the other side, palm up. */
const CHEST = arm([-.35, 3.3, .72], [1, 0, .1], [0, 1, 0], V_HAND, [-1.2, 2.75, .3])
/** Middle of the arc. */
const ARC = arm([-.8, 3.85, .7], [.35, .93, .1], [-.3, .1, .95], V_HAND, [-1.4, 3.0, .2])
/** Raised beside the head, fingers up, palm out. */
const UP = arm([-1.1, 4.5, .45], [-.05, 1, 0], [0, 0, 1], RAISED_HAND, [-1.6, 3.4, .1])

const severe: SignPose[] = [
  rest(0), rest(.15),
  one(.6, CHEST),
  one(.95, CHEST),
  one(1.15, ARC),
  one(1.35, UP),
  one(1.85, UP),
  rest(SEVERE_DURATION),
]

export function createSevereAnimation(model: Object3D) {
  return createDemoClip(model, severe, SEVERE_DURATION, [], 0, 'left')
}
