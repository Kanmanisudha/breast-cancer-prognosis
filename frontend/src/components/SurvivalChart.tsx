import { useState } from 'react'
import type { CurvePoint, HorizonPoint } from '../types'

interface SurvivalChartProps {
  curve: CurvePoint[]
  horizons: HorizonPoint[]
}

export function SurvivalChart({ curve, horizons }: SurvivalChartProps) {
  const [hovered, setHovered] = useState<CurvePoint | null>(null)

  const width = 680
  const height = 280
  const padLeft = 52
  const padRight = 22
  const padTop = 18
  const padBottom = 42
  const plotW = width - padLeft - padRight
  const plotH = height - padTop - padBottom

  const maxDays = Math.max(...curve.map((p) => p.days), 1826.25)
  const xFor = (days: number) => padLeft + (days / maxDays) * plotW
  const yFor = (prob: number) => padTop + (1 - prob) * plotH

  const linePath = curve
    .map((p, i) => `${i === 0 ? 'M' : 'L'} ${xFor(p.days).toFixed(1)} ${yFor(p.pfi_free_probability).toFixed(1)}`)
    .join(' ')

  const areaPath = `${linePath} L ${xFor(curve[curve.length - 1].days).toFixed(1)} ${yFor(0).toFixed(1)} L ${xFor(curve[0].days).toFixed(1)} ${yFor(0).toFixed(1)} Z`

  const yTicks = [0, 0.25, 0.5, 0.75, 1]
  const xYears = [0, 1, 2, 3, 4, 5]

  const handleMove = (event: React.MouseEvent<SVGSVGElement>) => {
    const rect = event.currentTarget.getBoundingClientRect()
    const svgX = ((event.clientX - rect.left) / rect.width) * width
    const clamped = Math.max(padLeft, Math.min(padLeft + plotW, svgX))
    const targetDays = ((clamped - padLeft) / plotW) * maxDays
    let closest = curve[0]
    let minDist = Infinity
    for (const point of curve) {
      const dist = Math.abs(point.days - targetDays)
      if (dist < minDist) {
        minDist = dist
        closest = point
      }
    }
    setHovered(closest)
  }

  return (
    <div className="chart-wrap">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        width="100%"
        role="img"
        aria-label="Progression-free interval probability curve over 5 years"
        onMouseMove={handleMove}
        onMouseLeave={() => setHovered(null)}
        style={{ display: 'block', overflow: 'visible', cursor: 'crosshair' }}
      >
        <defs>
          <linearGradient id="pfiAreaFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#0F766E" stopOpacity="0.16" />
            <stop offset="100%" stopColor="#0F766E" stopOpacity="0.01" />
          </linearGradient>
        </defs>

        {yTicks.map((tick) => {
          const y = yFor(tick)
          return (
            <g key={tick}>
              <line x1={padLeft} y1={y} x2={padLeft + plotW} y2={y} stroke="#E4ECE9" strokeWidth="1" />
              <text x={padLeft - 10} y={y + 4} textAnchor="end" fontSize="11.5" fill="#6C817C">
                {Math.round(tick * 100)}%
              </text>
            </g>
          )
        })}

        {xYears.map((yr) => {
          const d = yr * 365.25
          if (d > maxDays + 1) return null
          const x = xFor(d)
          return (
            <g key={yr}>
              <line x1={x} y1={padTop} x2={x} y2={padTop + plotH} stroke="#EFF4F2" strokeWidth="1" />
              <text x={x} y={padTop + plotH + 18} textAnchor="middle" fontSize="11.5" fill="#6C817C">
                {yr === 0 ? '0' : `${yr}y`}
              </text>
            </g>
          )
        })}

        <path d={areaPath} fill="url(#pfiAreaFill)" />
        <path d={linePath} fill="none" stroke="#0F766E" strokeWidth="2.75" strokeLinejoin="round" strokeLinecap="round" />

        {horizons.map((h) => {
          const cx = xFor(h.days)
          const cy = yFor(h.pfi_free_probability)
          return (
            <g key={h.years}>
              <line x1={cx} y1={padTop} x2={cx} y2={padTop + plotH} stroke="#0F766E" strokeDasharray="3 3" strokeOpacity="0.45" />
              <circle cx={cx} cy={cy} r="5" fill="#FFFFFF" stroke="#0F766E" strokeWidth="2.5" />
            </g>
          )
        })}

        {hovered && (
          <g>
            <line
              x1={xFor(hovered.days)}
              y1={padTop}
              x2={xFor(hovered.days)}
              y2={padTop + plotH}
              stroke="#142B27"
              strokeWidth="1"
              strokeOpacity="0.35"
            />
            <circle
              cx={xFor(hovered.days)}
              cy={yFor(hovered.pfi_free_probability)}
              r="5.5"
              fill="#0F766E"
              stroke="#FFFFFF"
              strokeWidth="2"
            />
          </g>
        )}

        <line x1={padLeft} y1={padTop + plotH} x2={padLeft + plotW} y2={padTop + plotH} stroke="#BFCFC9" strokeWidth="1" />
        <text x={padLeft + plotW / 2} y={height - 6} textAnchor="middle" fontSize="12" fill="#4A625D" fontWeight="500">
          Years since initial diagnosis
        </text>
      </svg>

      {hovered && (
        <div className="chart-tooltip tnum">
          <span style={{ fontWeight: 600 }}>
            {(hovered.days / 365.25).toFixed(2)} yrs ({Math.round(hovered.days)} days)
          </span>
          <span>PFI-free: {(hovered.pfi_free_probability * 100).toFixed(1)}%</span>
          <span style={{ opacity: 0.8 }}>Event risk: {((1 - hovered.pfi_free_probability) * 100).toFixed(1)}%</span>
        </div>
      )}
    </div>
  )
}
