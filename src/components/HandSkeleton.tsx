import type { HandOverlayFrame } from '../api/signLanguage'

// MediaPipe hand landmark indices, ordered from wrist through fingertips.
const handConnections = [
  [0, 1], [1, 2], [2, 3], [3, 4],
  [0, 5], [5, 6], [6, 7], [7, 8],
  [5, 9], [9, 10], [10, 11], [11, 12],
  [9, 13], [13, 14], [14, 15], [15, 16],
  [13, 17], [0, 17], [17, 18], [18, 19], [19, 20],
]

export default function HandSkeleton({ frame }: { frame: HandOverlayFrame }) {
  return (
    <svg
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 h-full w-full scale-x-[-1]"
      viewBox={`0 0 ${frame.width} ${frame.height}`}
      preserveAspectRatio="xMidYMid slice"
    >
      {(['left', 'right'] as const).map((side) => {
        const joints = frame[side]
        if (joints.length !== 21) return null
        const color = side === 'left' ? '#52F5FF' : '#D2FF58'
        const bones = handConnections.map(([from, to]) =>
          `M ${joints[from].join(' ')} L ${joints[to].join(' ')}`).join(' ')
        return (
          <g key={side} strokeLinecap="round">
            <path d={bones} fill="none" stroke="#111827" strokeWidth="6" vectorEffect="non-scaling-stroke" />
            <path d={bones} fill="none" stroke={color} strokeWidth="3" vectorEffect="non-scaling-stroke" />
            {joints.map(([x, y], index) => (
              <circle key={index} cx={x} cy={y} r={index === 0 || index % 4 === 0 ? 2.8 : 2.1}
                fill={color} stroke="#111827" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
            ))}
          </g>
        )
      })}
    </svg>
  )
}

