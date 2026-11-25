import React from 'react';

interface BadgeProps {
  variant?: 'deterministic' | 'ai' | 'high' | 'medium' | 'low' | 'info' | 'success' | 'demo' | 'inferred';
  children: React.ReactNode;
  className?: string;
}

export const Badge: React.FC<BadgeProps> = ({ variant = 'deterministic', children, className = '' }) => {
  const getStyles = () => {
    switch (variant) {
      case 'deterministic':
        return 'bg-bg-subtle text-text-secondary border-border-subtle';
      case 'ai':
        return 'bg-accent-ai-subtle text-accent-ai border-accent-ai/30';
      case 'high':
        return 'bg-status-error-bg text-status-error border-status-error/30';
      case 'medium':
        return 'bg-status-warning-bg text-status-warning border-status-warning/30';
      case 'low':
        return 'bg-bg-subtle text-status-info border-status-info/30';
      case 'info':
        return 'bg-status-info-bg text-status-info border-status-info/30';
      case 'success':
        return 'bg-status-success-bg text-status-success border-status-success/30';
      case 'demo':
        return 'bg-[#2E1E05] text-[#FBBF24] border-[#FBBF24]/30';
      case 'inferred':
        return 'bg-[#251E3E] text-[#C084FC] border-[#C084FC]/40 font-mono tracking-tight';
      default:
        return 'bg-bg-subtle text-text-secondary border-border-subtle';
    }
  };

  return (
    <span
      className={`inline-flex items-center px-1.5 py-0.5 rounded text-[11px] font-medium border uppercase tracking-wider ${getStyles()} ${className}`}
    >
      {children}
    </span>
  );
};
