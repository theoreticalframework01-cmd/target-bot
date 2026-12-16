type TargetLogoProps = {
  compact?: boolean
}

export function TargetLogo({ compact = false }: TargetLogoProps) {
  return (
    <div className={`target-logo ${compact ? 'target-logo--compact' : ''}`}>
      <img
        src="/icons/target-logo.png"
        alt="Target HR logotipi"
        className="target-logo__mark target-logo__mark--img"
      />
      {!compact && (
        <div className="target-logo__wordmark">
          <strong>Target HR</strong>
          <span>Web-Platform</span>
        </div>
      )}
    </div>
  )
}
