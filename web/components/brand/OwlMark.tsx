export interface OwlMarkProps {
  size?: number;
  /** Decorative by default; label a standalone mark. */
  title?: string;
  className?: string;
}

/** The original justowling compact mark, kept legible at 24 and 32 pixels. */
export function OwlMark({ size = 24, title, className }: OwlMarkProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 240 240"
      className={className}
      role={title ? "img" : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
      focusable="false"
      style={{ display: "block", flex: "none" }}
    >
      {title ? <title>{title}</title> : null}
      <path fill="currentColor" d="M 28 38 L 73 57 C 102 42 142 43 169 55 L 212 33 L 202 94 C 218 135 200 177 166 195 L 121 219 L 76 197 C 39 179 21 139 37 98 Z" />
      <path fill="var(--owl-cut)" d="M 45 112 C 62 86 95 85 113 108 C 111 139 94 156 74 149 C 58 144 49 132 45 112 Z M 130 107 C 151 84 184 85 196 108 C 192 133 179 149 161 150 C 142 150 132 131 130 107 Z M 111 151 L 132 151 L 122 178 Z" />
      <ellipse fill="currentColor" cx="83" cy="118" rx="12" ry="19" />
      <ellipse fill="currentColor" cx="159" cy="117" rx="12" ry="19" />
    </svg>
  );
}
