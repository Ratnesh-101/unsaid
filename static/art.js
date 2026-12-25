'use strict';

// Drawings for the three fictional sample ads. Decorative only.
const ART = {
  'us-deferred': `<svg viewBox="0 0 760 330" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient id="sb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ea3d25"/><stop offset="1" stop-color="#c92a16"/></linearGradient>
      <linearGradient id="sc" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ff5b3e"/><stop offset=".55" stop-color="#ee4229"/><stop offset="1" stop-color="#cf2f19"/></linearGradient>
      <linearGradient id="sa" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#ff5b3e"/><stop offset="1" stop-color="#d9351d"/></linearGradient>
    </defs>
    <ellipse cx="380" cy="313" rx="350" ry="12" fill="#c35a75" opacity=".45"/>
    <path d="M112 278l-12 34M648 278l12 34M300 284v26M460 284v26" stroke="#5a2a18" stroke-width="11" stroke-linecap="round"/>
    <path d="M96 92q4-50 58-52h452q54 2 58 52l8 130H88z" fill="url(#sb)"/>
    <path d="M118 88q4-30 36-30h212q8 0 8 10v132H112z" fill="url(#sc)"/>
    <path d="M642 88q-4-30-36-30H394q-8 0-8 10v132h262z" fill="url(#sc)"/>
    <rect x="104" y="170" width="552" height="76" fill="#a5200d"/>
    <path d="M122 92q5-26 32-27h208M638 92q-5-26-32-27H398" stroke="#ff9a82" stroke-width="3" fill="none" opacity=".8"/>
    <rect x="88" y="236" width="584" height="50" rx="14" fill="#b3240f"/>
    <path d="M100 186q0-14 16-14h252q9 0 9 10v46q0 12-12 12H100z" fill="url(#sc)"/>
    <path d="M660 186q0-14-16-14H392q-9 0-9 10v46q0 12 12 12h265z" fill="url(#sc)"/>
    <path d="M112 180h252M396 180h252" stroke="#ff9a82" stroke-width="3" opacity=".8"/>
    <path d="M38 150q0-32 36-32t38 32v128q0 10-12 10H52q-12 0-12-10z" fill="url(#sa)"/>
    <path d="M722 150q0-32-36-32t-38 32v128q0 10 12 10h48q12 0 12-10z" fill="url(#sa)"/>
    <path d="M50 146q2-17 24-18M710 146q-2-17-24-18" stroke="#ff9a82" stroke-width="3" fill="none"/>
    <g transform="rotate(-9 190 140)"><rect x="140" y="88" width="104" height="96" rx="14" fill="#fff"/><path d="M158 88v96M178 88v96M198 88v96M218 88v96" stroke="#12403f" stroke-width="6"/></g>
    <g transform="rotate(10 580 140)"><rect x="534" y="94" width="96" height="90" rx="14" fill="#12403f"/><path d="M542 104q40 30 80 0M542 172q40-30 80 0" stroke="#2f7471" stroke-width="3" fill="none"/></g>
  </svg>`,
  'in-nocost': `<svg viewBox="0 0 760 330" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient id="pf" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#dfe7f5"/><stop offset=".5" stop-color="#8fa1c4"/><stop offset="1" stop-color="#eef3fb"/></linearGradient>
      <linearGradient id="ps" x1="0" y1="0" x2=".7" y2="1"><stop offset="0" stop-color="#0b1c5c"/><stop offset=".5" stop-color="#2b4be8"/><stop offset="1" stop-color="#0c1650"/></linearGradient>
      <linearGradient id="pb" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ff7d9c"/><stop offset="1" stop-color="#d42a62"/></linearGradient>
      <clipPath id="pc"><rect x="409" y="13" width="142" height="300" rx="18"/></clipPath>
    </defs>
    <path d="M-570 250q95-70 190 0t190 0 190 0 190 0 190 0 190 0 190 0 190 0 190 0" fill="none" stroke="#fff" stroke-width="3" opacity=".22"/>
    <path d="M-570 210q95-70 190 0t190 0 190 0 190 0 190 0 190 0 190 0 190 0 190 0" fill="none" stroke="#fff" stroke-width="3" opacity=".16"/>
    <path d="M-570 170q95-70 190 0t190 0 190 0 190 0 190 0 190 0 190 0 190 0 190 0" fill="none" stroke="#fff" stroke-width="3" opacity=".1"/>
    <ellipse cx="400" cy="320" rx="210" ry="8" fill="#04123f" opacity=".5"/>
    <rect x="236" y="6" width="156" height="314" rx="26" fill="url(#pf)"/>
    <rect x="240" y="10" width="148" height="306" rx="23" fill="url(#pb)"/>
    <path d="M240 210q74-60 148 0v83q0 23-23 23H263q-23 0-23-23z" fill="#fff" opacity=".12"/>
    <rect x="252" y="22" width="62" height="96" rx="20" fill="#a91c4b"/>
    <circle cx="283" cy="50" r="19" fill="#12131a"/><circle cx="283" cy="50" r="10" fill="#26325f"/><circle cx="278" cy="45" r="3.5" fill="#dfe7f5"/>
    <circle cx="283" cy="92" r="19" fill="#12131a"/><circle cx="283" cy="92" r="10" fill="#26325f"/><circle cx="278" cy="87" r="3.5" fill="#dfe7f5"/>
    <circle cx="334" cy="40" r="6" fill="#ffe3ea"/>
    <rect x="402" y="6" width="156" height="314" rx="26" fill="url(#pf)"/>
    <rect x="405" y="9" width="150" height="308" rx="23" fill="#090c18"/>
    <g clip-path="url(#pc)"><rect x="409" y="13" width="142" height="300" fill="url(#ps)"/>
      <path d="M390 220q45-60 90 0t90 0v110H390z" fill="#ff5b86"/><path d="M390 246q45-60 90 0t90 0v90H390z" fill="#ff8fab"/><path d="M390 274q45-60 90 0t90 0v60H390z" fill="#fff" opacity=".9"/>
      <path d="M409 13h64l-64 150z" fill="#fff" opacity=".09"/></g>
    <circle cx="480" cy="27" r="6" fill="#090c18"/>
    <text x="480" y="98" text-anchor="middle" font-size="46" font-weight="300" fill="#fff" font-family="Archivo, sans-serif">9:41</text>
  </svg>`,
  'disclosed-cheap': `<svg viewBox="0 0 760 330" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient id="dt" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#d79a5b"/><stop offset=".5" stop-color="#e8b479"/><stop offset="1" stop-color="#cf8f4e"/></linearGradient>
      <linearGradient id="dd" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d79a5b"/><stop offset="1" stop-color="#b97838"/></linearGradient>
    </defs>
    <ellipse cx="380" cy="320" rx="330" ry="9" fill="#052a1a" opacity=".5"/>
    <path d="M132 160l-22 158M620 160l22 158" stroke="#a5672b" stroke-width="15" stroke-linecap="round"/>
    <rect x="92" y="138" width="576" height="24" rx="5" fill="url(#dt)"/>
    <path d="M110 146h210M350 152h170M560 146h90M200 154h90" stroke="#b97838" stroke-width="1.6" opacity=".7"/>
    <rect x="442" y="162" width="172" height="112" rx="4" fill="#9a5c24"/>
    <rect x="449" y="168" width="158" height="46" rx="3" fill="url(#dd)"/><rect x="449" y="220" width="158" height="46" rx="3" fill="url(#dd)"/>
    <rect x="510" y="187" width="36" height="7" rx="3.5" fill="#f3f0e8"/><rect x="510" y="239" width="36" height="7" rx="3.5" fill="#f3f0e8"/>
    <path d="M172 136h66M205 136V84l52-46" stroke="#f3f0e8" stroke-width="7" fill="none" stroke-linecap="round" stroke-linejoin="round"/><path d="M232 20l62 44-52 22q-30-26-10-66z" fill="#f3f0e8"/>
    <rect x="350" y="122" width="96" height="16" rx="2" fill="#e65a3c"/><rect x="358" y="107" width="82" height="15" rx="2" fill="#f3f0e8"/><rect x="354" y="93" width="74" height="14" rx="2" fill="#2f6bd8"/>
    <path d="M548 138q-6-26 2-36h36q8 10 2 36z" fill="#f3f0e8"/><path d="M567 102q-4-40-30-54M567 102q0-50 8-74M567 102q8-34 34-44" stroke="#8fd3a4" stroke-width="7" fill="none" stroke-linecap="round"/>
    <path d="M262 196q0-12 12-12h92q12 0 12 12l-6 34H268z" fill="#e65a3c"/><rect x="256" y="230" width="128" height="17" rx="8" fill="#c9452a"/>
    <path d="M274 247l-14 71M366 247l14 71" stroke="#a5672b" stroke-width="11" stroke-linecap="round"/>
  </svg>`,
};
