import type { FactorContribution } from '../types'

interface ContributionChartProps {
  factors: FactorContribution[]
  totalLogHazard: number
}

export function ContributionChart({ factors, totalLogHazard }: ContributionChartProps) {
  const maxAbs = Math.max(...factors.map((f) => Math.abs(f.contribution)), 0.05)

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '11px' }}>
      {factors.map((factor) => {
        const isPositive = factor.contribution > 0
        const widthPct = (Math.abs(factor.contribution) / maxAbs) * 100
        return (
          <div
            key={factor.feature}
            style={{
              display: 'grid',
              gridTemplateColumns: 'minmax(130px, 165px) minmax(0, 1fr) 68px',
              alignItems: 'center',
              gap: '12px',
              fontSize: '13px',
            }}
          >
            <span
              style={{
                color: 'var(--ink)',
                fontWeight: 500,
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}
              title={factor.feature}
            >
              {factor.feature}
            </span>

            <div
              style={{
                position: 'relative',
                height: '18px',
                display: 'grid',
                gridTemplateColumns: '1fr 1fr',
                alignItems: 'center',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'flex-end', height: '100%', alignItems: 'center', paddingRight: '1px' }}>
                {!isPositive && (
                  <div
                    style={{
                      height: '12px',
                      width: `${widthPct}%`,
                      background: '#0F766E',
                      borderRadius: '4px 0 0 4px',
                      transition: 'width 0.35s ease',
                    }}
                  />
                )}
              </div>
              <div
                style={{
                  position: 'absolute',
                  left: '50%',
                  top: 0,
                  bottom: 0,
                  width: '1px',
                  background: '#BFCFC9',
                }}
              />
              <div style={{ display: 'flex', justifyContent: 'flex-start', height: '100%', alignItems: 'center', paddingLeft: '1px' }}>
                {isPositive && (
                  <div
                    style={{
                      height: '12px',
                      width: `${widthPct}%`,
                      background: '#B45339',
                      borderRadius: '0 4px 4px 0',
                      transition: 'width 0.35s ease',
                    }}
                  />
                )}
              </div>
            </div>

            <span
              className="mono tnum"
              style={{
                textAlign: 'right',
                fontSize: '12.5px',
                fontWeight: 500,
                color: isPositive ? 'var(--risk)' : 'var(--teal)',
              }}
            >
              {factor.contribution >= 0 ? '+' : ''}
              {factor.contribution.toFixed(3)}
            </span>
          </div>
        )
      })}

      <div
        style={{
          marginTop: '6px',
          paddingTop: '10px',
          borderTop: '1px solid var(--border)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          fontSize: '12px',
          color: 'var(--ink-secondary)',
          flexWrap: 'wrap',
          gap: '8px',
        }}
      >
        <div style={{ display: 'flex', gap: '14px', alignItems: 'center' }}>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
            <span style={{ width: '9px', height: '9px', borderRadius: '2px', background: '#0F766E' }} />
            Lower score vs. reference
          </span>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
            <span style={{ width: '9px', height: '9px', borderRadius: '2px', background: '#B45339' }} />
            Higher score vs. reference
          </span>
        </div>
        <span className="mono tnum" style={{ color: 'var(--ink)', fontWeight: 500 }}>
          Total log hazard: {totalLogHazard >= 0 ? '+' : ''}
          {totalLogHazard.toFixed(3)}
        </span>
      </div>
    </div>
  )
}
