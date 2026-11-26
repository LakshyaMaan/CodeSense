import React from 'react';

interface MetricGaugeProps {
  score: number;
  label?: string;
  size?: 'sm' | 'md' | 'lg';
  isDegraded?: boolean;
  isAvailable?: boolean;
}

export const MetricGauge: React.FC<MetricGaugeProps> = ({
  score,
  label = 'Quality Score',
  size = 'md',
  isDegraded = false,
  isAvailable = true,
}) => {
  const clampedScore = isAvailable ? Math.max(0, Math.min(100, Math.round(score * 10) / 10)) : 0;
  
  const getColor = () => {
    if (!isAvailable) return '#EF4444'; // Red
    if (isDegraded) return '#F59E0B'; // Amber
    if (clampedScore >= 85) return '#10B981'; // Emerald
    if (clampedScore >= 65) return '#F59E0B'; // Amber
    return '#EF4444'; // Red
  };

  const color = getColor();
  const radius = size === 'lg' ? 44 : size === 'md' ? 32 : 22;
  const stroke = size === 'lg' ? 6 : size === 'md' ? 4 : 3;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (clampedScore / 100) * circumference;
  const dim = (radius + stroke) * 2;

  return (
    <div className="flex items-center space-x-3">
      <div className="relative inline-flex items-center justify-center">
        <svg width={dim} height={dim} className="transform -rotate-90">
          {/* Background Track */}
          <circle
            cx={dim / 2}
            cy={dim / 2}
            r={radius}
            stroke="#1E2638"
            strokeWidth={stroke}
            fill="transparent"
          />
          {/* Active Arc */}
          <circle
            cx={dim / 2}
            cy={dim / 2}
            r={radius}
            stroke={color}
            strokeWidth={stroke}
            strokeDasharray={circumference}
            strokeDashoffset={strokeDashoffset}
            strokeLinecap="round"
            fill="transparent"
            className="transition-all duration-500 ease-out"
          />
        </svg>
        <span
          className={`absolute font-mono font-semibold text-text-primary ${
            size === 'lg' ? 'text-lg' : size === 'md' ? 'text-sm' : 'text-xs'
          }`}
        >
          {isAvailable ? clampedScore : 'N/A'}
        </span>
      </div>

      {label && (
        <div className="flex flex-col">
          <span className="text-xs font-medium text-text-primary leading-tight">{label}</span>
          <span className="text-[11px] text-text-muted mt-0.5">
            {!isAvailable ? 'Unavailable (Syntax Error)' : isDegraded ? 'Degraded State' : clampedScore >= 85 ? 'Optimal Health' : 'Needs Review'}
          </span>
        </div>
      )}
    </div>
  );
};
