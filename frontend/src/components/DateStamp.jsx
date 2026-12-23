const MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];

/** The librarian's rubber date stamp: uneven ink, never quite straight. */
function DateStamp({ stamp }) {
  const { date, id } = stamp;
  const text = `${String(date.getDate()).padStart(2, "0")} ${MONTHS[date.getMonth()]} ${date.getFullYear()}`;
  const tilt = [-4, 2.5, -1.5, 3.5][id % 4];

  return (
    <svg className="stamp" viewBox="0 0 150 44" style={{ "--tilt": `${tilt}deg` }}>
      <filter id={`ink-${id}`} x="-5%" y="-10%" width="110%" height="120%">
        <feTurbulence type="fractalNoise" baseFrequency="0.55" numOctaves="2" seed={id + 3} result="grain" />
        <feDisplacementMap in="SourceGraphic" in2="grain" scale="1.6" result="edge" />
        <feColorMatrix in="grain" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -7 4.9" result="gaps" />
        <feComposite in="edge" in2="gaps" operator="in" />
      </filter>
      <g filter={`url(#ink-${id})`}>
        <path d="M6 7H144M6 38H144" stroke="currentColor" strokeWidth="2" />
        <text x="75" y="30" textAnchor="middle">{text}</text>
      </g>
    </svg>
  );
}

export default DateStamp;
