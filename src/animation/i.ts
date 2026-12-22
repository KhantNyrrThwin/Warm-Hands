import type { Object3D } from 'three'
import { createSignAnimation, REST_LEFT, REST_RIGHT, type ArmPose, type SignPose } from './armPlayback'

export const I_DURATION = 3.8
// The rig's left-side bones are on the viewer's left, the avatar's right hand.
// The pmt takes hold one open hand across the chest, fingers inward and up.
const open: ArmPose['handShape'] = {
  curl: { thumb: .06, index: .03, middle: .03, ring: .04, pinky: .05 },
}
const raised: ArmPose = {
  wrist: [-.76, 3.18, .50], direction: [.70, .71, -.03],
  palm: [-.15, .08, .98], gather: 0, handShape: open,
  elbow: [-1.05, 2.92, .14],
}
const chest: ArmPose = {
  wrist: [-.40, 3.43, .43], direction: [.90, .42, -.14],
  palm: [-.21, .08, .97], gather: 0, handShape: open,
  elbow: [-.97, 2.86, .11],
}
const pose = (time: number, signingHand: ArmPose): SignPose => ({ time, left: signingHand, right: REST_RIGHT })
const poses: SignPose[] = [
  pose(0, REST_LEFT),
  pose(.18, REST_LEFT),
  pose(.75, raised),
  pose(1.25, chest),
  pose(2.35, chest),
  pose(2.85, { ...raised, wrist: [-.78, 3.16, .53] }),
  pose(I_DURATION, REST_LEFT),
]
export function createIAnimation(model: Object3D) {
  return createSignAnimation(model, poses, I_DURATION, { continuous: true })
}
