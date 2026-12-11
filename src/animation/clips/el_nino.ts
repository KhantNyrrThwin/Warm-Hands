import type { Object3D } from 'three'
import type { SignPose } from '../armPlayback'
import { arm, createDemoClip, one, OPEN, rest, type BodyKey } from './shared'
import { FLAT } from './shapes'

/**
 * အယ်လ်နီညို / El Niño
 * The PMT recordings and book picture use the signer's right hand
 * (the viewer's left, which is the avatar's hand.L bone).
 */
export const EL_NINO_DURATION = 5.0

const UNDER_LIPS = arm([-.5, 4.48, .91], [.97, .22, .03], [.22, -.86, -.45], FLAT, [-1.27, 3.55, .24])

// Both hands open diagonally at the chest. The signing hand crosses in front.
const LOWER_TO_CHEST = arm([-.64, 4.05, .86], [.9, .4, .14], [.29, -.64, -.72], OPEN, [-1.3, 3.21, .19])
const SUPPORT_LIFT = arm([.81, 2.84, .24], [-.88, -.08, .46], [-.18, -.96, -.18], OPEN, [1.21, 2.82, .1])
const CHEST_START = arm([-.77, 3.68, .8], [.82, .49, .2], [.37, -.25, -.9], OPEN, [-1.3, 2.96, .17])
const SUPPORT_START = arm([.45, 3.22, .48], [-.57, .8, .18], [-.23, .07, -.97], OPEN, [1.21, 2.82, .1])
const CHEST_CROSS = arm([-.27, 3.7, .93], [.73, .66, .18], [.28, .02, -.96], OPEN, [-1.17, 2.9, .2])
const SUPPORT_CROSS = arm([.23, 3.52, .55], [-.58, .81, .14], [-.22, .08, -.97], OPEN, [1.15, 2.77, .12])

const LIFT_TO_FOREHEAD = arm([-.63, 4.35, .88], [.65, .75, .07], [.25, .01, -.97], FLAT, [-1.37, 3.49, .24])
const SUPPORT_LOWER = arm([.7, 2.98, .28], [-.88, .08, .45], [-.18, -.96, -.18], OPEN, [1.21, 2.82, .1])
const FOREHEAD = arm([-.93, 5.02, .76], [.57, .81, -.09], [.25, -.05, -.97], FLAT, [-1.55, 4.04, .28])
const WIPE_END = arm([-1.30, 4.63, .79], [.36, .91, .17], [.22, -.04, -.97], FLAT, [-1.66, 3.64, .22])
const LOWER_TO_REST = arm([-1.34, 3.62, .41], [.88, .08, .45], [.18, -.96, -.18], OPEN, [-1.39, 3.24, .13])

const elNino: SignPose[] = [
  rest(0), rest(.15),
  one(.6, UNDER_LIPS), one(1.32, UNDER_LIPS),
  one(1.59, LOWER_TO_CHEST, SUPPORT_LIFT),
  one(1.87, CHEST_START, SUPPORT_START),
  one(2.48, CHEST_CROSS, SUPPORT_CROSS),
  one(2.74, CHEST_CROSS, SUPPORT_CROSS),
  one(3.05, LIFT_TO_FOREHEAD, SUPPORT_LOWER),
  one(3.35, FOREHEAD), one(3.51, FOREHEAD),
  one(4.0, WIPE_END),
  one(4.2, WIPE_END),
  one(4.59, LOWER_TO_REST),
  rest(EL_NINO_DURATION),
]

const EL_NINO_BODY: BodyKey[] = [
  { time: 0 },
  { time: 2.74 },
  { time: 3.35, turn: .15, headTurn: .35, nod: .08, shrug: .28 },
  { time: 3.51, turn: .15, headTurn: .35, nod: .08, shrug: .28 },
  { time: 4.0, turn: .15, headTurn: .35, nod: .08 },
  { time: 4.2, turn: .15, headTurn: .35, nod: .08 },
  { time: EL_NINO_DURATION },
]

export function createElNinoAnimation(model: Object3D) {
  return createDemoClip(model, elNino, EL_NINO_DURATION, EL_NINO_BODY, 0, 'left')
}
