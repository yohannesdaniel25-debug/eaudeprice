/**
 * Our own cartoon bottles. They hint at the real shape, and leave out names and logos.
 * Every drawing stands on y=156 inside a box of 88 by 160.
 */
const BLACK = "#23262e";
const GOLD = "#e3b95b";
const SILVER = "#cfd5de";

const BOTTLES = {
  plain: (
    <>
      <rect x="10" y="66" width="68" height="86" fill="var(--liquid)" stroke="none" />
      <rect x="6" y="42" width="76" height="114" rx="4" />
      <rect x="34" y="34" width="20" height="8" />
      <rect x="27" y="4" width="34" height="30" />
      <path d="M10 66H78" />
    </>
  ),
  duskRound: (
    <>
      <path d="M12 64Q12 48 30 48H58Q76 48 76 64V142Q76 156 62 156H26Q12 156 12 142Z" fill="#3b4a7a" />
      <path d="M12 104H76V142Q76 156 62 156H26Q12 156 12 142Z" fill="#6f83bd" stroke="none" />
      <path d="M12 64Q12 48 30 48H58Q76 48 76 64V142Q76 156 62 156H26Q12 156 12 142Z" />
      <rect x="29" y="42" width="30" height="6" fill={SILVER} />
      <rect x="26" y="12" width="36" height="30" rx="4" fill={BLACK} />
      <path d="M22 66V136" stroke="#fff" opacity=".5" />
    </>
  ),
  amphora: (
    <>
      <path
        d="M39 58C38 70 16 84 16 116C16 142 28 156 44 156C60 156 72 142 72 116C72 84 50 70 49 58Z"
        fill="#f3cf7a"
      />
      <path d="M26 104Q22 122 30 138" stroke="#fff" opacity=".7" />
      <rect x="37" y="26" width="14" height="32" rx="2" fill={GOLD} />
      <path d="M37 32H51M37 38H51M37 44H51M37 50H51" />
      <circle cx="44" cy="15" r="11" fill="#fff6dd" />
    </>
  ),
  bow: (
    <>
      <rect x="10" y="58" width="68" height="98" rx="6" fill="#f9c9d4" />
      <path d="M22 72L66 142M66 72L22 142" stroke="#fff" opacity=".7" />
      <rect x="30" y="12" width="28" height="34" rx="3" fill={SILVER} />
      <path d="M44 52C34 38 20 40 20 52C20 64 34 64 44 52C54 64 68 64 68 52C68 40 54 38 44 52Z" fill={SILVER} />
      <path d="M41 56L34 72M47 56L54 72" />
      <circle cx="44" cy="52" r="4" fill="#fff" />
    </>
  ),
  tallCylinder: (
    <>
      <rect x="16" y="46" width="56" height="110" rx="5" fill="#f6dcdc" />
      <rect x="16" y="66" width="56" height="90" rx="5" fill="#e58a93" stroke="none" />
      <rect x="16" y="46" width="56" height="110" rx="5" />
      <rect x="28" y="92" width="32" height="26" fill="#fff" />
      <path d="M34 102H54M37 109H51" />
      <rect x="22" y="10" width="44" height="36" rx="5" fill={BLACK} />
    </>
  ),
  midnightSquare: (
    <>
      <rect x="8" y="50" width="72" height="106" rx="4" fill="#1f2a4d" />
      <path d="M16 58H72V148H16Z" stroke="#7f93cf" />
      <rect x="32" y="44" width="24" height="6" fill={SILVER} />
      <rect x="25" y="8" width="38" height="36" rx="2" fill="#151b30" />
    </>
  ),
  blushSquare: (
    <>
      <rect x="10" y="52" width="68" height="104" rx="5" fill="#fbe3d6" />
      <rect x="16" y="76" width="56" height="74" rx="2" fill="#f3b8a0" stroke="none" />
      <rect x="28" y="98" width="32" height="24" fill="#fff" />
      <path d="M35 107H53M38 114H50" />
      <rect x="33" y="44" width="22" height="8" fill={GOLD} />
      <path d="M27 12L33 6H55L61 12V44H27Z" fill="#fff3ea" />
      <path d="M34 12V44M54 12V44" />
    </>
  ),
  amberStopper: (
    <>
      <path d="M10 62Q10 52 20 52H68Q78 52 78 62V146Q78 156 68 156H20Q10 156 10 146Z" fill="#fff1cf" />
      <path d="M16 72H72V144Q72 150 66 150H22Q16 150 16 144Z" fill="#f2c25c" stroke="none" />
      <rect x="24" y="86" width="40" height="38" fill="#fff" />
      <path d="M32 98H56M36 105H52M36 112H52" />
      <rect x="35" y="40" width="18" height="12" fill="#fff" />
      <path d="M30 14L38 8H50L58 14V32L50 40H38L30 32Z" fill="#fff8e6" />
      <path d="M38 8V40M50 8V40" />
    </>
  ),
  flacon: (
    <>
      <path d="M8 74C8 58 26 56 34 48H54C62 56 80 58 80 74V146Q80 156 70 156H18Q8 156 8 146Z" fill="#eef1f5" />
      <path d="M8 96H80V146Q80 156 70 156H18Q8 156 8 146Z" fill={BLACK} />
      <path d="M16 74Q16 66 28 62" stroke="#fff" />
      <circle cx="44" cy="124" r="13" fill={SILVER} />
      <rect x="32" y="40" width="24" height="8" fill={SILVER} />
      <rect x="28" y="8" width="32" height="32" rx="4" fill={SILVER} />
      <path d="M28 18H60" />
    </>
  ),
  blackGlitter: (
    <>
      <rect x="12" y="50" width="64" height="106" rx="8" fill={BLACK} />
      <circle cx="44" cy="104" r="18" fill="#f6a5b8" />
      <path
        d="M22 62h.1M36 68h.1M54 60h.1M66 72h.1M20 84h.1M68 94h.1M20 116h.1M66 122h.1M26 136h.1M42 142h.1M58 138h.1M70 146h.1M50 74h.1M18 148h.1"
        stroke="#e6e9f2"
        strokeWidth="2.6"
      />
      <rect x="28" y="12" width="32" height="38" rx="3" fill={BLACK} />
      <path d="M28 44H60" stroke="#f6a5b8" />
    </>
  ),
  yCut: (
    <>
      <rect x="14" y="46" width="60" height="110" rx="3" fill="#dfe8f7" />
      <path d="M14 46L44 92L74 46V156H14Z" fill="#8fb0e4" />
      <path d="M44 92V156" />
      <rect x="32" y="40" width="24" height="6" fill={SILVER} />
      <rect x="27" y="8" width="34" height="32" rx="2" fill={SILVER} />
    </>
  ),
  goldChain: (
    <>
      <rect x="14" y="50" width="60" height="106" rx="3" fill="#f6c98d" />
      <path d="M24 60V146" stroke="#fff" opacity=".7" />
      <path d="M14 82L74 122M14 92L74 132" stroke={GOLD} strokeWidth="4" />
      <path d="M14 82L74 122M14 92L74 132" />
      <path d="M30 14H66V50H22V22Z" fill={BLACK} />
      <path d="M22 45H66" stroke={GOLD} strokeWidth="3" />
    </>
  ),
  seaGlass: (
    <>
      <path d="M12 76Q12 50 44 50Q76 50 76 76V148Q76 156 68 156H20Q12 156 12 148Z" fill="#cfe9e2" />
      <path d="M12 118Q28 108 44 118T76 118V148Q76 156 68 156H20Q12 156 12 148Z" fill="#8ccdc0" />
      <rect x="32" y="42" width="24" height="8" fill={SILVER} />
      <rect x="28" y="12" width="32" height="30" rx="8" fill={SILVER} />
    </>
  ),
  pebbleCap: (
    <>
      <rect x="12" y="56" width="64" height="100" rx="8" fill="#fbdcd6" />
      <rect x="18" y="80" width="52" height="70" rx="5" fill="#f2a79f" stroke="none" />
      <rect x="35" y="46" width="18" height="10" fill={GOLD} />
      <path d="M20 36C18 18 36 8 52 12C68 15 72 32 64 42C54 50 24 50 20 36Z" fill={BLACK} />
    </>
  ),
  turquoise: (
    <>
      <rect x="10" y="52" width="68" height="104" rx="7" fill="#43c6c4" />
      <circle cx="44" cy="104" r="22" fill="#8ce3df" />
      <circle cx="44" cy="104" r="15" />
      <path d="M16 64H72M16 144H72" strokeDasharray="6 3" />
      <rect x="32" y="44" width="24" height="8" fill={GOLD} />
      <rect x="25" y="8" width="38" height="36" rx="4" fill="#2fa9a8" />
      <path d="M25 18H63" />
    </>
  ),
  gemCap: (
    <>
      <path d="M12 72L20 64H68L76 72V148L68 156H20L12 148Z" fill="#fbc3d8" />
      <path d="M22 76V144" stroke="#fff" />
      <rect x="35" y="54" width="18" height="10" fill={SILVER} />
      <path d="M14 26L26 8H62L74 26L58 54H30Z" fill="#fbe4ee" />
      <path d="M14 26H74M26 8L36 26L44 54L52 26L62 8M36 26L44 8L52 26" />
    </>
  ),
  brownDecanter: (
    <>
      <path d="M10 60H78V150Q78 156 72 156H16Q10 156 10 150Z" fill="#6b4330" />
      <path d="M20 60V156M68 60V156" />
      <rect x="26" y="92" width="36" height="26" fill={GOLD} />
      <path d="M33 102H55M37 109H51" />
      <rect x="30" y="50" width="28" height="10" fill="#6b4330" />
      <rect x="22" y="14" width="44" height="36" rx="3" fill="#4b2d20" />
    </>
  ),
  blackRibbed: (
    <>
      <path d="M12 60H76L72 150Q72 156 66 156H22Q16 156 16 150Z" fill={BLACK} />
      <path d="M22 60L25 156M33 60L34 156M44 60V156M55 60L54 156M66 60L63 156" stroke="#7d8494" />
      <rect x="26" y="92" width="36" height="26" fill={GOLD} />
      <path d="M33 102H55M37 109H51" />
      <rect x="32" y="50" width="24" height="10" fill={GOLD} />
      <rect x="24" y="16" width="40" height="34" rx="3" fill={BLACK} />
    </>
  ),
  crystalBlock: (
    <>
      <rect x="12" y="52" width="64" height="104" rx="3" fill="#fff1ec" />
      <rect x="19" y="62" width="50" height="86" fill="#f0a08b" stroke="none" />
      <rect x="30" y="92" width="28" height="28" fill="#c9343c" />
      <path d="M36 102H52M39 109H49" stroke={GOLD} />
      <rect x="34" y="44" width="20" height="8" fill={GOLD} />
      <rect x="27" y="12" width="34" height="32" fill={GOLD} />
    </>
  ),
  apothecary: (
    <>
      <path d="M14 66Q14 54 28 54H60Q74 54 74 66V150Q74 156 68 156H20Q14 156 14 150Z" fill="#fff7e2" />
      <path d="M14 78H74V150Q74 156 68 156H20Q14 156 14 150Z" fill="#f3dc9d" />
      <rect x="14" y="90" width="60" height="44" fill="#fff" />
      <path d="M22 100H66M22 108H52M22 116H60M22 124H44" />
      <rect x="28" y="20" width="32" height="34" rx="2" fill={BLACK} />
      <path d="M34 24V50M40 24V50M48 24V50M54 24V50" stroke="#7d8494" />
    </>
  ),
  sailor: (
    <>
      <path
        d="M36 46H52C56 54 78 54 78 72C78 92 66 98 66 112C66 128 72 140 70 156H18C16 140 22 128 22 112C22 98 10 92 10 72C10 54 32 54 36 46Z"
        fill="#7fb7e6"
      />
      <path d="M12 80Q44 90 76 80M18 92Q44 102 70 92M22 106Q44 114 66 106M21 120Q44 128 67 120M18 134Q44 142 70 134M18 147Q44 154 70 147" stroke="#23407c" strokeWidth="3" />
      <rect x="34" y="34" width="20" height="12" fill={SILVER} />
      <rect x="37" y="12" width="14" height="22" rx="2" fill={SILVER} />
    </>
  ),
  grenade: (
    <>
      <path d="M44 56C70 56 80 80 80 106C80 136 66 156 44 156C22 156 8 136 8 106C8 80 18 56 44 56Z" fill="#8d8f93" />
      <path d="M9 96H79M9 118H79M18 76H70M20 138H68M28 60Q20 106 30 154M60 60Q68 106 58 154M44 56V156" />
      <rect x="32" y="40" width="24" height="16" fill={BLACK} />
      <path d="M36 40V24H66L74 50" fill="none" strokeWidth="3" />
      <circle cx="22" cy="34" r="10" />
      <path d="M31 38L36 42" />
    </>
  ),
  leatherSide: (
    <>
      <rect x="10" y="50" width="68" height="106" rx="2" fill="#e9eff6" />
      <rect x="18" y="74" width="40" height="74" fill="#b8cce4" stroke="none" />
      <rect x="62" y="50" width="16" height="106" fill={BLACK} />
      <path d="M62 62L78 50M62 78L78 66M62 94L78 82M62 110L78 98M62 126L78 114M62 142L78 130M66 156L78 146" stroke="#7d8494" />
      <rect x="32" y="42" width="24" height="8" fill={SILVER} />
      <rect x="26" y="10" width="36" height="32" fill={BLACK} />
    </>
  ),
  smile: (
    <>
      <path d="M12 64Q12 56 20 56H68Q76 56 76 64V148Q76 156 68 156H20Q12 156 12 148Z" fill="#fff0ee" />
      <path d="M20 84Q44 116 68 84V140Q68 148 60 148H28Q20 148 20 140Z" fill="#f8b6b9" />
      <rect x="36" y="44" width="16" height="12" fill={SILVER} />
      <path d="M44 48C30 30 14 36 18 52M44 48C58 30 74 36 70 52" stroke="#9aa3b2" strokeWidth="4" />
      <rect x="33" y="10" width="22" height="34" rx="3" fill="#fff" />
    </>
  ),
  orangeBase: (
    <>
      <path d="M12 50H76V156H12Z" fill="#fff4e8" />
      <path d="M18 62H70V138H18Z" fill="#f8c793" stroke="none" />
      <rect x="12" y="138" width="64" height="18" fill="#ee7a2c" />
      <path d="M12 50L22 60V138M76 50L66 60V138" />
      <rect x="28" y="42" width="32" height="8" fill="#ee7a2c" />
      <rect x="24" y="12" width="40" height="30" rx="2" fill={SILVER} />
    </>
  ),
  frostedBlueCap: (
    <>
      <rect x="14" y="50" width="60" height="106" rx="6" fill="#f3f8fc" />
      <rect x="20" y="72" width="48" height="78" rx="4" fill="#d9ebf7" stroke="none" />
      <path d="M30 98H58M35 107H53" />
      <rect x="34" y="42" width="20" height="8" fill={SILVER} />
      <rect x="24" y="8" width="40" height="34" rx="4" fill="#8cc4ea" />
    </>
  ),
  flask: (
    <>
      <path d="M12 74Q12 56 32 54V46H56V54Q76 56 76 74V148Q76 156 68 156H20Q12 156 12 148Z" fill="#eef4ee" />
      <path d="M12 92H76V148Q76 156 68 156H20Q12 156 12 148Z" fill="#dbe9cf" />
      <path d="M32 112H56" />
      <rect x="29" y="22" width="30" height="24" rx="2" fill={SILVER} />
      <path d="M35 22V46M41 22V46M47 22V46M53 22V46" />
    </>
  ),
} as const;

export type BottleName = keyof typeof BOTTLES;

export function Bottle({ name = "plain", className }: { name?: BottleName; className?: string }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 88 160" className={className}>
      <g fill="none" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        {/* A light edge behind the drawing, so dark bottles stay visible in dark mode. */}
        <g stroke="var(--bottle-edge)" strokeWidth="4">
          {BOTTLES[name]}
        </g>
        <g stroke={name === "plain" ? "var(--ink)" : "#11151c"}>{BOTTLES[name]}</g>
      </g>
    </svg>
  );
}
