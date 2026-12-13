import type { Object3D } from 'three'
import type { SignPose } from '../armPlayback'
import type { HandShape } from '../handArticulation'
import { arm, createDemoClip, one, OPEN, rest } from './shared'
import { THREE_HAND } from './shapes'

/**
 * ဟန်ဒြက် / hundred. The PMT takes hold the index and middle fingers together
 * under the chin, then turn outward and add the ring finger beside the shoulder.
 */
export const HUNDRED_DURATION = 3.0

const TWO_HAND: HandShape = {
  curl: {
    thumb: [.64, .38, .26],
    index: [.05, .06, .06],
    middle: [.05, .03, .03],
    ring: [.62, 1.65, .8],
    pinky: [.7, 1.65, .75],
  },
  spread: { thumb: -.3, index: -.15, middle: -.07 },
  thumbOpposition: 1,
}
const LIFT = arm([-.89, 3.32, .22], [.87, -.04, .49], [.1, -.98, .11], TWO_HAND, [-1.25, 3.08, .06])
const CHIN = arm([-.66, 4.07, .46], [.95, .25, .16], [.22, -.22, -.95], TWO_HAND, [-1.26, 3.19, .1])
const TURN = arm([-.94, 3.9, .55], [.44, .83, .34], [.9, -.37, -.2], TWO_HAND, [-1.25, 3.06, .04])
const THREE = arm([-1.28, 3.99, .76], [-.06, .98, .15], [.15, -.13, .98], THREE_HAND, [-1.33, 3.03, .02])
const LOWER = arm([-1.24, 3.28, .36], [.86, .06, .5], [.18, .14, .97], OPEN, [-1.3, 3.12, .04])

const hundred: SignPose[] = [
  rest(0), rest(.15),
  one(.36, LIFT),
  one(.56, CHIN), one(1.68, CHIN),
  one(1.88, TURN),
  one(2.12, THREE), one(2.5, THREE),
  one(2.74, LOWER),
  rest(HUNDRED_DURATION),
]

export function createHundredAnimation(model: Object3D) {
  return createDemoClip(model, hundred, HUNDRED_DURATION, [], 0, 'left')
}
