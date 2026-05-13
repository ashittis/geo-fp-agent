interface Props {
  probability: number
}

function describeArc(cx: number, cy: number, r: number, startAngle: number, endAngle: number) {
  const toRad = (d: number) => (d * Math.PI) / 180
  const x1 = cx + r * Math.cos(toRad(startAngle))
  const y1 = cy + r * Math.sin(toRad(startAngle))
  const x2 = cx + r * Math.cos(toRad(endAngle))
  const y2 = cy + r * Math.sin(toRad(endAngle))
  const large = endAngle - startAngle > 180 ? 1 : 0
  return `M ${x1} ${y1} A ${r} ${r} 0 ${large} 1 ${x2} ${y2}`
}

export function ProbabilityGauge({ probability }: Props) {
  const cx = 150
  const cy = 130
  const r = 100
  const p = Math.max(0, Math.min(1, probability))

  // Arc spans 180° (from 180° to 360°/0° in SVG coords, but we remap:
  // probability=0 → left (180°), probability=1 → right (0°)
  // In standard SVG: left = 180°, right = 0°
  // We draw arcs from 180° going clockwise to 360°
  const START = 180
  const END = 360

  const suppEnd = START + 0.30 * 180
  const revEnd = START + 0.60 * 180

  // Needle angle: 0.0 → 180°(left), 1.0 → 360°(right)
  const needleAngle = START + p * 180
  const needleRad = (needleAngle * Math.PI) / 180
  const needleLen = 80
  const nx = cx + needleLen * Math.cos(needleRad)
  const ny = cy + needleLen * Math.sin(needleRad)

  const STROKE = 22

  return (
    <div className="flex flex-col items-center">
      <svg viewBox="0 0 300 165" className="w-full max-w-[300px]">
        {/* Background arc */}
        <path
          d={describeArc(cx, cy, r, START, END)}
          fill="none"
          stroke="#E5E5E5"
          strokeWidth={STROKE}
          strokeLinecap="butt"
        />
        {/* Suppress zone (green) */}
        <path
          d={describeArc(cx, cy, r, START, suppEnd)}
          fill="none"
          stroke="#30D158"
          strokeWidth={STROKE}
          strokeLinecap="butt"
          opacity={0.9}
        />
        {/* Review zone (amber) */}
        <path
          d={describeArc(cx, cy, r, suppEnd, revEnd)}
          fill="none"
          stroke="#FF9F0A"
          strokeWidth={STROKE}
          strokeLinecap="butt"
          opacity={0.9}
        />
        {/* Escalate zone (red) */}
        <path
          d={describeArc(cx, cy, r, revEnd, END)}
          fill="none"
          stroke="#FF3B30"
          strokeWidth={STROKE}
          strokeLinecap="butt"
          opacity={0.9}
        />

        {/* Zone labels */}
        <text x={cx - 94} y={cy + 28} fontSize="10" fill="#30D158" fontWeight="600">SUPPRESS</text>
        <text x={cx - 16} y={cy - 88} fontSize="10" fill="#FF9F0A" fontWeight="600">REVIEW</text>
        <text x={cx + 52} y={cy + 28} fontSize="10" fill="#FF3B30" fontWeight="600">ESCALATE</text>

        {/* Tick marks */}
        {[0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0].map((t) => {
          const a = ((START + t * 180) * Math.PI) / 180
          const inner = r - STROKE / 2 - 4
          const outer = r + STROKE / 2 + 4
          return (
            <line
              key={t}
              x1={cx + inner * Math.cos(a)}
              y1={cy + inner * Math.sin(a)}
              x2={cx + outer * Math.cos(a)}
              y2={cy + outer * Math.sin(a)}
              stroke="white"
              strokeWidth={1.5}
            />
          )
        })}

        {/* Needle */}
        <line
          x1={cx}
          y1={cy}
          x2={nx}
          y2={ny}
          stroke="#1A1A1A"
          strokeWidth={2.5}
          strokeLinecap="round"
        />
        <circle cx={cx} cy={cy} r={6} fill="#1A1A1A" />

        {/* Center probability value */}
        <text
          x={cx}
          y={cy + 36}
          fontSize="26"
          fontWeight="700"
          textAnchor="middle"
          fill="#1A1A1A"
          fontFamily="DM Sans, sans-serif"
        >
          {p.toFixed(4)}
        </text>
        <text
          x={cx}
          y={cy + 52}
          fontSize="10"
          textAnchor="middle"
          fill="#86868B"
          fontFamily="DM Sans, sans-serif"
        >
          GEO Match Probability
        </text>
      </svg>
    </div>
  )
}
