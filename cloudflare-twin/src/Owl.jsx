export default function Owl({ size = 80 }) {
  return (
    <svg className="owl" width={size} height={size} viewBox="0 0 96 96" role="img" aria-label="Night owl">
      <g className="owl-body">
        <g className="owl-head">
          <path className="tuft-l" d="M24 30 L18 12 L36 20 Z" fill="#13294B" />
          <path className="tuft-r" d="M72 30 L78 12 L60 20 Z" fill="#13294B" />
          <ellipse cx="48" cy="52" rx="30" ry="34" fill="#13294B" />
          <ellipse cx="48" cy="62" rx="19" ry="21" fill="#1D3A66" />
          <path className="wing-l" d="M20 46 Q8 62 20 78 Q27 64 27 50 Z" fill="#0C1D38" />
          <path className="wing-r" d="M76 46 Q88 62 76 78 Q69 64 69 50 Z" fill="#0C1D38" />
          <circle cx="36" cy="42" r="11" fill="#F4F7FC" />
          <circle cx="60" cy="42" r="11" fill="#F4F7FC" />
          <g className="look">
            <g className="eye"><circle cx="36" cy="42" r="6.5" fill="#F5A623" /><circle cx="36" cy="42" r="3" fill="#13294B" /><circle cx="38" cy="39.5" r="1.3" fill="#fff" /></g>
            <g className="eye"><circle cx="60" cy="42" r="6.5" fill="#F5A623" /><circle cx="60" cy="42" r="3" fill="#13294B" /><circle cx="62" cy="39.5" r="1.3" fill="#fff" /></g>
          </g>
          <path d="M43 52 L53 52 L48 59 Z" fill="#F5A623" />
          <path d="M36 84 h7 M53 84 h7" stroke="#F5A623" strokeWidth="3" strokeLinecap="round" />
        </g>
      </g>
    </svg>
  );
}
