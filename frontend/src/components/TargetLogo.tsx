type TargetLogoProps = {
  compact?: boolean
}

export function TargetLogo({ compact = false }: TargetLogoProps) {
  return (
    <div className={`target-logo ${compact ? 'target-logo--compact' : ''}`}>
      <svg
        className="target-logo__mark"
        viewBox="0 0 54 54"
        role="img"
        aria-label="Target HR logotipi"
      >
        <circle cx="27" cy="27" r="23" fill="none" stroke="#ffffff" strokeWidth="2" />
        <circle cx="27" cy="27" r="15" fill="none" stroke="#ed2f35" strokeWidth="4" />
        <circle cx="27" cy="27" r="7" fill="#ed2f35" />
        <circle cx="27" cy="27" r="2.8" fill="#ffffff" />
        <path d="M27 2v11M27 41v11M2 27h11M41 27h11" stroke="#ed2f35" strokeWidth="3" />
        <path d="M27 8v8M27 38v8M8 27h8M38 27h8" stroke="#ffffff" strokeWidth="2" />
      </svg>
      {!compact && (
        <div className="target-logo__wordmark">
          <strong>Target HR</strong>
          <span>Web-Platform</span>
        </div>
      )}
    </div>
  )
}
